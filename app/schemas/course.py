from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class CourseCreate(BaseModel):
    course_name: str = Field(..., min_length=2, max_length=150)
    course_code: str = Field(..., min_length=2, max_length=32)
    course_duration: int = Field(..., gt=0, le=120)
    duration_unit: Literal["weeks", "months"] = "months"
    description: str = Field(default="", max_length=1000)

    @field_validator("course_name", "description")
    @classmethod
    def trim_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("course_code")
    @classmethod
    def normalize_code(cls, value: str) -> str:
        return value.strip().upper()


class CourseUpdate(BaseModel):
    course_name: str | None = Field(default=None, min_length=2, max_length=150)
    course_code: str | None = Field(default=None, min_length=2, max_length=32)
    course_duration: int | None = Field(default=None, gt=0, le=120)
    duration_unit: Literal["weeks", "months"] | None = None
    description: str | None = Field(default=None, max_length=1000)

    @field_validator("course_name", "description")
    @classmethod
    def trim_optional(cls, value: str | None) -> str | None:
        return value.strip() if value is not None else None

    @field_validator("course_code")
    @classmethod
    def normalize_code(cls, value: str | None) -> str | None:
        return value.strip().upper() if value is not None else None


class CourseSummary(BaseModel):
    course_id: int
    course_name: str
    course_code: str
    course_duration: int
    duration_unit: str
    description: str = ""


class CourseOut(CourseSummary):
    enrolled_students: int = 0
    created_at: datetime
    updated_at: datetime
