from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.course import CourseSummary


class StudentCreate(BaseModel):
    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: str = Field(..., min_length=1, max_length=100)
    email: EmailStr
    phone: str = Field(default="", max_length=24)
    course_id: int | None = Field(default=None, gt=0)
    enrollment_date: date | None = None
    status: Literal["active", "inactive", "graduated"] = "active"
    portal_password: str | None = Field(
        default=None,
        min_length=6,
        max_length=128,
        description="Optional password to provision a Student-role portal login atomically.",
    )

    @field_validator("first_name", "last_name", "phone")
    @classmethod
    def trim_fields(cls, value: str) -> str:
        return value.strip()


class StudentUpdate(BaseModel):
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=24)
    status: Literal["active", "inactive", "graduated"] | None = None
    course_id: int | None = Field(default=None, gt=0)
    unassign_course: bool = Field(
        default=False,
        description="Set true to remove the student's current course assignment (course_id = NULL).",
    )

    @field_validator("first_name", "last_name", "phone")
    @classmethod
    def trim_optional(cls, value: str | None) -> str | None:
        return value.strip() if value is not None else None


class StudentOut(BaseModel):
    student_id: int
    user_id: int | None = None
    first_name: str
    last_name: str
    full_name: str
    email: EmailStr
    phone: str = ""
    enrollment_date: date
    status: str
    course_id: int | None = None
    course: CourseSummary | None = None
    created_at: datetime
    updated_at: datetime


class StudentDeleteResult(BaseModel):
    deleted_student_id: int
    mode: Literal["restrict", "cascade"]
    detached_course_id: int | None = None
    removed_user_account: bool = False
    message: str
