"""One error format for the whole API:  {"error": {"code": ..., "message": ..., "details": ...}}"""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded
from sqlalchemy.exc import DBAPIError, IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("app.errors")

CODES = {400: "bad_request", 401: "unauthorized", 403: "forbidden", 404: "not_found", 405: "method_not_allowed",
         409: "conflict", 413: "payload_too_large", 422: "validation_error", 429: "rate_limited", 503: "unavailable"}


def error_body(code: str, message: str, details=None) -> dict:
    return {"error": {"code": code, "message": message, "details": details}}


class AppError(Exception):
    """A domain error raised by services; mapped to an HTTP status in one place."""

    def __init__(self, status: int, code: str, message: str, details=None):
        super().__init__(message)
        self.status, self.code, self.message, self.details = status, code, message, details


def not_found(what: str = "This item") -> AppError:
    """Used for missing rows AND for rows that belong to someone else, so nothing leaks about their existence."""
    return AppError(404, "not_found", f"{what} was not found.")


def install(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error(_: Request, exc: AppError):
        return JSONResponse(error_body(exc.code, exc.message, exc.details), status_code=exc.status)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(_: Request, exc: StarletteHTTPException):
        code = CODES.get(exc.status_code, "error")
        message = exc.detail if isinstance(exc.detail, str) else code.replace("_", " ")
        return JSONResponse(error_body(code, message), status_code=exc.status_code, headers=exc.headers)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError):
        details = [{"field": ".".join(str(p) for p in e["loc"][1:]), "message": e["msg"]} for e in exc.errors()]
        return JSONResponse(error_body("validation_error", "Some fields are not valid.", details), status_code=422)

    @app.exception_handler(RateLimitExceeded)
    async def rate_limited(_: Request, exc: RateLimitExceeded):
        retry = str(int(exc.limit.limit.get_expiry()))
        return JSONResponse(error_body("rate_limited", "Too many requests. Please wait and try again."),
                            status_code=429, headers={"Retry-After": retry})

    @app.exception_handler(IntegrityError)
    async def conflict(_: Request, exc: IntegrityError):
        # A unique key taken twice: two requests changed the same thing at once (the checks in the services passed
        # for both, the database kept one). Other integrity errors are bugs in the validation: a 500 as usual.
        # The database session is rolled back when the request ends.
        if getattr(exc.orig, "sqlstate", None) != "23505":
            return _internal(exc)
        log.warning("unique key race on %s", _constraint(exc))
        return JSONResponse(error_body("conflict", "This was changed at the same time by another request. "
                                                   "Please reload and try again."), status_code=409)

    @app.exception_handler(Exception)
    async def unexpected(_: Request, exc: Exception):  # never leak stack traces or SQL to the client
        return _internal(exc)


def _constraint(exc: DBAPIError) -> str:
    return getattr(getattr(exc.orig, "diag", None), "constraint_name", None) or "?"


def _internal(exc: Exception) -> JSONResponse:
    if isinstance(exc, DBAPIError):
        # The database's own message repeats the row's values (names, e-mails): log only what kind of error it was.
        log.error("database error %s (sqlstate %s, constraint %s)", type(exc.orig).__name__,
                  getattr(exc.orig, "sqlstate", "?"), _constraint(exc))
    else:
        log.exception("unhandled error", exc_info=exc)
    return JSONResponse(error_body("internal_error", "Something went wrong. Please try again."), status_code=500)
