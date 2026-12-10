from __future__ import annotations

from collections.abc import Callable

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import Settings
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.roles import Role
from app.core.security import decode_access_token
from app.deps.db import get_app_settings
from app.schemas.auth import CurrentUser

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    settings: Settings = Depends(get_app_settings),
) -> CurrentUser:
    """Stateless JWT authentication: resolves sub, role, email, and student_id
    directly from the verified token without querying PostgreSQL per request.
    """
    if credentials is None or not credentials.credentials:
        raise UnauthorizedError("Authentication required. Provide a valid Bearer token.")

    claims = decode_access_token(credentials.credentials, settings)
    return CurrentUser(
        sub=str(claims["sub"]),
        user_id=int(claims["sub"]),
        email=claims["email"],
        role=claims["role"],
        student_id=claims.get("student_id"),
    )


def require_roles(*allowed_roles: Role) -> Callable[..., CurrentUser]:
    allowed = {role.value for role in allowed_roles}

    async def _guard(current_user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if current_user.role not in allowed:
            raise ForbiddenError(
                f"Insufficient permissions. Required role: {', '.join(sorted(allowed))}."
            )
        return current_user

    return _guard


require_admin = require_roles(Role.ADMIN)
