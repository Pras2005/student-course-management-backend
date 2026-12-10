from __future__ import annotations

from typing import Any

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import Settings
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.roles import Role
from app.core.security import decode_access_token
from app.db.pool import DatabasePool
from app.deps.db import get_app_settings, get_db
from app.repositories.auth_repo import AuthRepository

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: DatabasePool = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> dict[str, Any]:
    if credentials is None or not credentials.credentials:
        raise UnauthorizedError("Authentication required. Provide a valid Bearer token.")

    payload = decode_access_token(credentials.credentials, settings)
    user_id = int(payload["sub"])

    async with db.connection() as conn:
        user = await AuthRepository.get_user_by_id(conn, user_id)

    if user is None:
        raise UnauthorizedError("User account no longer exists.")

    return user


async def require_admin(
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    if current_user["role"] != Role.ADMIN.value:
        raise ForbiddenError("Admin role is required to perform this operation.")
    return current_user
