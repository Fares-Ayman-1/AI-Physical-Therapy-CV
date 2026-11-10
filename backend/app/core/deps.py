"""Request dependencies: the logged-in user, role guards, pagination and the unknown-query-parameter check."""
import uuid
from typing import Annotated

import jwt
from fastapi import Depends, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import decode_access_token
from app.models import User

DB = Annotated[Session, Depends(get_db)]
_bearer = HTTPBearer(auto_error=False, description="The access token from POST /auth/login or /auth/refresh.")


def get_current_user(db: DB, creds: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> User:
    if creds is None:
        raise AppError(401, "not_authenticated", "Please sign in.")
    try:
        payload = decode_access_token(creds.credentials)
    except jwt.PyJWTError:
        raise AppError(401, "invalid_token", "Your session has expired. Please sign in again.") from None
    user = db.get(User, uuid.UUID(payload["sub"]))
    if user is None or not user.is_active:
        raise AppError(401, "invalid_token", "Your session has expired. Please sign in again.")
    return user


def require_role(role: str):
    def guard(user: User = Depends(get_current_user)) -> User:
        if user.role != role:
            raise AppError(403, "forbidden", "This is not available for your account.")
        return user
    return guard


CurrentUser = Annotated[User, Depends(get_current_user)]
Patient = Annotated[User, Depends(require_role("patient"))]
Therapist = Annotated[User, Depends(require_role("therapist"))]


class PageParams:
    def __init__(self, limit: int = Query(20, ge=1, le=100, description="Rows per page (at most 100)."),
                 offset: int = Query(0, ge=0, description="Rows to skip.")):
        self.limit = limit
        self.offset = offset


Paging = Annotated[PageParams, Depends()]


def _declared_query_names(dependant) -> set[str]:
    names = {p.alias for p in dependant.query_params}
    for sub in dependant.dependencies:
        names |= _declared_query_names(sub)
    return names


def forbid_unknown_query(request: Request) -> None:
    """Unknown query parameters are an error (422), so a typo in the client never fails silently."""
    route = request.scope.get("route")
    if route is None or not hasattr(route, "dependant"):
        return
    unknown = set(request.query_params) - _declared_query_names(route.dependant)
    if unknown:
        raise AppError(422, "unknown_query_parameter", "Unknown query parameter.",
                       [{"field": name, "message": "Not accepted by this endpoint."} for name in sorted(unknown)])
