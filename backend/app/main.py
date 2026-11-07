"""The FastAPI application: the API under /api/v1 and, in production, the built frontend on the same domain."""
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.core import errors
from app.core.config import settings
from app.routers import health

API = "/api/v1"


def create_app() -> FastAPI:
    app = FastAPI(
        title="AI Physical Therapy API",
        version="0.1.0",
        docs_url=f"{API}/docs",
        redoc_url=None,
        openapi_url=f"{API}/openapi.json",
    )
    errors.install(app)
    app.include_router(health.router, prefix=API)
    _serve_frontend(app)
    return app


def _serve_frontend(app: FastAPI) -> None:
    """Serve frontend/dist when it has been built: files as they are, every other page path gets index.html."""
    dist = settings.frontend_dist
    index = dist / "index.html"
    if not index.exists():
        return
    if (dist / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path.startswith("api/"):
            raise HTTPException(status_code=404, detail="No such API endpoint.")
        file = (dist / path).resolve()
        if path and file.is_file() and dist.resolve() in file.parents:
            return FileResponse(file)
        return FileResponse(index)


app = create_app()
