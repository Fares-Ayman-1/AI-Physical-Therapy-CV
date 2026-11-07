"""The FastAPI application: the API under /api/v1 and, in production, the built frontend on the same domain."""
from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from slowapi.middleware import SlowAPIMiddleware

from app.core import errors, scheduler
from app.core.config import settings
from app.core.deps import forbid_unknown_query
from app.core.ratelimit import limiter
from app.routers import auth, exercises, health, me, monitoring, patients, plans, sessions

API = "/api/v1"
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(self), microphone=(), geolocation=()",
}


@asynccontextmanager
async def lifespan(_: FastAPI):
    jobs = scheduler.start() if settings.enable_scheduler else None
    yield
    if jobs:
        jobs.shutdown(wait=False)


def create_app() -> FastAPI:
    app = FastAPI(
        title="AI Physical Therapy API",
        version="0.1.0",
        description="REST API of the AI Physical Therapy web app. Errors always come as "
                    '`{"error": {"code", "message", "details"}}`; lists as `{"data", "pagination"}`. '
                    "Send the access token as `Authorization: Bearer <token>`.",
        docs_url=f"{API}/docs",
        redoc_url=None,
        openapi_url=f"{API}/openapi.json",
        lifespan=lifespan,
    )
    errors.install(app)
    app.state.limiter = limiter
    app.add_middleware(SlowAPIMiddleware)

    @app.middleware("http")
    async def security_headers(request, call_next):
        response = await call_next(request)
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        if not settings.is_development:
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        if request.url.path.startswith(API):
            response.headers.setdefault("Cache-Control", "no-store")  # health data must not sit in caches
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
    def spa(path: str):
        if path.startswith("api/"):
            raise HTTPException(status_code=404, detail="No such API endpoint.")
        file = (dist / path).resolve()
        if path and file.is_file() and dist.resolve() in file.parents:
            return FileResponse(file)
        arabic = path == "ar" or path.startswith("ar/")
        return HTMLResponse(html_ar if arabic else html_en, headers=page_headers)


app = create_app()
