from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db

router = APIRouter(tags=["system"])


@router.get("/health", summary="Is the API up, can it reach the database, and which version is live?")
def health(db: Session = Depends(get_db)):
    version = settings.release[:12]
    try:
        db.execute(text("select 1"))
    except SQLAlchemyError:
        return JSONResponse({"status": "degraded", "database": "unreachable", "version": version}, status_code=503)
    return {"status": "ok", "database": "ok", "version": version}
