from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from app.core.config import Settings
from app.db.pool import DatabasePool
from app.deps.auth import get_current_user
from app.deps.db import get_app_settings, get_db
from app.schemas.auth import LoginRequest, TokenResponse, UserProfile
from app.services.auth_service import AuthService

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Sign in as Admin or Student to obtain a JWT Bearer token",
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
    summary="Inspect the authenticated user's profile and RBAC role",
)
async def get_me(current_user: dict[str, Any] = Depends(get_current_user)) -> UserProfile:
    return UserProfile(**current_user)
