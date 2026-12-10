from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=4, max_length=128)


class UserProfile(BaseModel):
    user_id: int
    email: EmailStr
    role: Literal["admin", "student"]
    student_id: int | None = None


class CurrentUser(UserProfile):
    """Stateless authenticated principal hydrated directly from verified JWT claims."""

    sub: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserProfile
