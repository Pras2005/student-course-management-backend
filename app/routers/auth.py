from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.config import Settings
from app.db.pool import DatabasePool
from app.deps.auth import get_current_user
from app.deps.db import get_app_settings, get_db
from app.schemas.auth import CurrentUser, LoginRequest, TokenResponse, UserProfile
from app.services.auth_service import AuthService

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Sign in as Admin or Student to obtain a stateless JWT Bearer token",
)
async def login(
    payload: LoginRequest,
    db: DatabasePool = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> TokenResponse:
    return await AuthService.authenticate(db, settings, payload)


@router.get(
    "/me",
    response_model=UserProfile,
    summary="Inspect the authenticated user's profile and RBAC role directly from JWT claims",
)
async def get_me(current_user: CurrentUser = Depends(get_current_user)) -> UserProfile:
    return UserProfile(
        user_id=current_user.user_id,
        email=current_user.email,
        role=current_user.role,
        student_id=current_user.student_id,
    )
