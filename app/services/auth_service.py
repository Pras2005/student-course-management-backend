from __future__ import annotations

from app.core.config import Settings
from app.core.exceptions import UnauthorizedError
from app.core.security import create_access_token, verify_password
from app.db.pool import DatabasePool
from app.repositories.auth_repo import AuthRepository
from app.schemas.auth import LoginRequest, TokenResponse, UserProfile


class AuthService:
    @staticmethod
    async def authenticate(
        db: DatabasePool,
        settings: Settings,
        payload: LoginRequest,
    ) -> TokenResponse:
        async with db.connection() as conn:
            user = await AuthRepository.get_user_by_email(conn, payload.email)

        if user is None or not verify_password(payload.password, user["password_hash"]):
            raise UnauthorizedError("Invalid email or password.")

        token, expires_in = create_access_token(
            user_id=user["user_id"],
            email=user["email"],
            role=user["role"],
            student_id=user["student_id"],
            settings=settings,
        )
        return TokenResponse(
            access_token=token,
            expires_in=expires_in,
            user=UserProfile(
                user_id=user["user_id"],
                email=user["email"],
                role=user["role"],
                student_id=user["student_id"],
            ),
        )
