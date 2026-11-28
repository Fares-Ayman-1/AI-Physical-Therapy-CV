"""The FastAPI application: the API under /api/v1 and, in production, the built frontend on the same domain."""
import mimetypes
from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from slowapi.middleware import SlowAPIMiddleware

from app.core import errors, scheduler
from app.core.config import settings
from app.core.deps import forbid_unknown_query
from app.core.observability import setup_logging, setup_sentry
from app.core.ratelimit import limiter
from app.routers import auth, exercises, health, me, monitoring, patients, plans, sessions

API = "/api/v1"
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(self), microphone=(), geolocation=()",
}


def content_security_policy() -> str:
    """For the pages (not the API): our own files, Google Fonts, the WebAssembly runtime of the pose model, and
    the origin of the model file itself (settings.csp_connect_extra) until it is served from our domain.
    MediaPipe also tries to send usage reports to odml.pa.googleapis.com; that stays blocked on purpose (the
    browser console shows it as a refused connection)."""
    connect = " ".join(["'self'", *settings.csp_connect_extra.split()])
    return "; ".join([
        "default-src 'self'",
        "script-src 'self' 'wasm-unsafe-eval'",
        "style-src 'self' https://fonts.googleapis.com",
        "font-src 'self' https://fonts.gstatic.com",
        "img-src 'self' data: blob:",
        f"connect-src {connect}",
        "media-src 'self' blob:",
        "worker-src 'self' blob:",
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self'",
        "frame-ancestors 'none'",
    ])


class BodyLimit:
    """Refuses request bodies over settings.max_body_bytes (413), whether or not Content-Length is sent."""

    def __init__(self, app, max_bytes: int):
        self.app, self.max = app, max_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        too_large = JSONResponse(errors.error_body("payload_too_large", "The request is too large."), status_code=413)
        length = dict(scope["headers"]).get(b"content-length", b"")
        if length.isdigit() and int(length) > self.max:
            return await too_large(scope, receive, send)
        # No Content-Length (a chunked upload): count while the app reads. Past the limit the app is told the
        # client went away, its answer is dropped, and the 413 is sent instead.
        received, over, started = 0, False, False

        async def limited():
            nonlocal received, over
            if over:
                return {"type": "http.disconnect"}
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.max:
                    over = True
                    return {"type": "http.disconnect"}
            return message

        async def guarded_send(message):
            nonlocal started
            if over:
                return
            started = started or message["type"] == "http.response.start"
            await send(message)

        try:
            await self.app(scope, limited, guarded_send)
        except Exception:
            if not over:
                raise
        if over and not started:
            await too_large(scope, receive, send)


@asynccontextmanager
async def lifespan(_: FastAPI):
    jobs = scheduler.start() if settings.enable_scheduler else None
    yield
    if jobs:
        jobs.shutdown(wait=False)


def create_app() -> FastAPI:
    setup_logging()
    setup_sentry()
    docs = settings.is_local  # the API description is public only in development and tests (exported to openapi.json)
    app = FastAPI(
        title="AI Physical Therapy API",
        version="0.1.0",
        description="REST API of the AI Physical Therapy web app. Errors always come as "
                    '`{"error": {"code", "message", "details"}}`; lists as `{"data", "pagination"}`. '
                    "Send the access token as `Authorization: Bearer <token>`.",
        docs_url=f"{API}/docs" if docs else None,
        redoc_url=None,
        openapi_url=f"{API}/openapi.json" if docs else None,
        lifespan=lifespan,
    )
    errors.install(app)
    app.state.limiter = limiter
    app.add_middleware(SlowAPIMiddleware)
    app.add_middleware(BodyLimit, max_bytes=settings.max_body_bytes)
    csp = content_security_policy()

    @app.middleware("http")
    async def security_headers(request, call_next):
        response = await call_next(request)
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        if not settings.is_local:
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        if request.url.path.startswith(API):
            response.headers.setdefault("Cache-Control", "no-store")  # health data must not sit in caches
        else:
            response.headers.setdefault("Content-Security-Policy", csp)
            if request.url.path.startswith(("/assets/", "/mediapipe/", "/models/", "/ort/")):
                # file names carry a content hash (or a model version): safe to keep for a year
                response.headers.setdefault("Cache-Control", "public, max-age=31536000, immutable")
        return response

    api = APIRouter(prefix=API, dependencies=[Depends(forbid_unknown_query)])
    for router in (health.router, auth.router, me.router, exercises.router, sessions.router, patients.router,
                   plans.router, monitoring.router):
        api.include_router(router)
    app.include_router(api)
    _serve_frontend(app)
    return app


LANGS = ("en", "ar")
HTML_TAG = '<html lang="en" dir="ltr">'


def pick_language(cookie: str | None, accept_language: str | None) -> str:
    """Language for a visitor who opens "/": the saved choice, then the browser's languages in order, then English."""
    if cookie in LANGS:
        return cookie
    choices = []
    for i, part in enumerate((accept_language or "").split(",")):
        tag, _, params = part.strip().partition(";")
        try:
            q = float(params.strip()[2:]) if params.strip().startswith("q=") else 1.0
        except ValueError:
            q = 0.0
        choices.append((-q, i, tag.strip().lower().split("-")[0]))
    return next((lang for _, _, lang in sorted(choices) if lang in LANGS), "en")


# Types the operating system may not know (Windows reads them from the registry): a module script sent as
# text/plain is refused by the browser (nosniff), and WebAssembly compiles while downloading only as application/wasm.
MEDIA_TYPES = {".mjs": "text/javascript", ".js": "text/javascript", ".wasm": "application/wasm"}


def _serve_frontend(app: FastAPI) -> None:
    """Serve frontend/dist when it has been built. Files are sent as they are; every page path gets index.html,
    with lang="ar" dir="rtl" already set for /ar pages so Arabic never flashes left to right."""
    dist = settings.frontend_dist
    index = dist / "index.html"
    if not index.exists():
        return
    if (dist / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")
    html_en = index.read_text(encoding="utf-8")
    html_ar = html_en.replace(HTML_TAG, '<html lang="ar" dir="rtl">', 1)
    page_headers = {"Cache-Control": "no-cache"}

    @app.get("/", include_in_schema=False)
    def root(request: Request):
        lang = pick_language(request.cookies.get("lang"), request.headers.get("accept-language"))
        return RedirectResponse(f"/{lang}", status_code=302,
                                headers={"Vary": "Cookie, Accept-Language", "Cache-Control": "no-store"})

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str, request: Request):
        if path.startswith("api/"):
            raise HTTPException(status_code=404, detail="No such API endpoint.")
        file = (dist / path).resolve()
        if path and file.is_file() and dist.resolve() in file.parents:
            kind = MEDIA_TYPES.get(file.suffix) or mimetypes.guess_type(file.name)[0]
            packed = file.with_name(file.name + ".gz")      # the build's gzip copy (onnxruntime-web's 11 MB .wasm)
            if packed.is_file() and "gzip" in request.headers.get("accept-encoding", ""):
                return FileResponse(packed, media_type=kind,
                                    headers={"Content-Encoding": "gzip", "Vary": "Accept-Encoding"})
            vary = {"Vary": "Accept-Encoding"} if packed.is_file() else None
            return FileResponse(file, media_type=kind, headers=vary)
        arabic = path == "ar" or path.startswith("ar/")
        return HTMLResponse(html_ar if arabic else html_en, headers=page_headers)


app = create_app()
