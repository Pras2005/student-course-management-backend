from __future__ import annotations

import asyncpg
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse


class AppError(Exception):
    """Base application error translated into structured JSON HTTP responses."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        code: str = "APP_ERROR",
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


class NotFoundError(AppError):
    def __init__(self, message: str, code: str = "NOT_FOUND") -> None:
        super().__init__(message, status_code=status.HTTP_404_NOT_FOUND, code=code)


class ConflictError(AppError):
    def __init__(self, message: str, code: str = "CONFLICT") -> None:
        super().__init__(message, status_code=status.HTTP_409_CONFLICT, code=code)


class BadRequestError(AppError):
    def __init__(self, message: str, code: str = "BAD_REQUEST") -> None:
        super().__init__(message, status_code=status.HTTP_400_BAD_REQUEST, code=code)


class UnauthorizedError(AppError):
    def __init__(self, message: str, code: str = "UNAUTHORIZED") -> None:
        super().__init__(message, status_code=status.HTTP_401_UNAUTHORIZED, code=code)


class ForbiddenError(AppError):
    def __init__(self, message: str, code: str = "FORBIDDEN") -> None:
        super().__init__(message, status_code=status.HTTP_403_FORBIDDEN, code=code)


def map_postgres_error(exc: asyncpg.PostgresError) -> AppError:
    """Translate PostgreSQL & PL/pgSQL stored-procedure exceptions into AppError."""
    raw = str(exc)

    if "COURSE_NOT_FOUND:" in raw:
        return NotFoundError(raw.split("COURSE_NOT_FOUND:", 1)[1].strip(), code="COURSE_NOT_FOUND")
    if "STUDENT_NOT_FOUND:" in raw:
        return NotFoundError(raw.split("STUDENT_NOT_FOUND:", 1)[1].strip(), code="STUDENT_NOT_FOUND")
    if "RESTRICTED_DELETION:" in raw:
        return ConflictError(raw.split("RESTRICTED_DELETION:", 1)[1].strip(), code="RESTRICTED_DELETION")
    if "INVALID_DELETE_MODE:" in raw:
        return BadRequestError(raw.split("INVALID_DELETE_MODE:", 1)[1].strip(), code="INVALID_DELETE_MODE")

    if isinstance(exc, asyncpg.UniqueViolationError):
        constraint = getattr(exc, "constraint_name", "") or ""
        if "course_code" in constraint:
            return ConflictError("A course with this course code already exists.", code="DUPLICATE_COURSE_CODE")
        if "email" in constraint:
            return ConflictError("A record with this email address already exists.", code="DUPLICATE_EMAIL")
        return ConflictError("Unique constraint violated.", code="UNIQUE_VIOLATION")

    if isinstance(exc, (asyncpg.ForeignKeyViolationError, asyncpg.RestrictViolationError)):
        return ConflictError(
            "Operation blocked by foreign key constraint. Associated records still exist.",
            code="FOREIGN_KEY_VIOLATION",
        )

    if isinstance(exc, asyncpg.CheckViolationError):
        return BadRequestError("Input violated a database check constraint.", code="CHECK_VIOLATION")

    return AppError(f"Database operation failed: {raw}", status_code=500, code="DATABASE_ERROR")


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.message, "code": exc.code},
        )

    @app.exception_handler(asyncpg.PostgresError)
    async def handle_pg_error(_request: Request, exc: asyncpg.PostgresError) -> JSONResponse:
        mapped = map_postgres_error(exc)
        return JSONResponse(
            status_code=mapped.status_code,
            content={"detail": mapped.message, "code": mapped.code},
        )
