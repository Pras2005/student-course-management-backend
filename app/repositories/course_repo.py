from __future__ import annotations

from typing import Any

import asyncpg


class CourseRepository:
    @staticmethod
    async def list_courses(
        conn: asyncpg.Connection,
        *,
        search: str | None = None,
    ) -> list[dict[str, Any]]:
        if search:
            pattern = f"%{search.strip()}%"
            rows = await conn.fetch(
                """
                SELECT course_id, course_name, course_code, course_duration,
                       duration_unit, description, enrolled_students, created_at, updated_at
                  FROM academic.v_course_summary
                 WHERE course_name ILIKE $1 OR course_code ILIKE $1
                 ORDER BY course_id ASC
                """,
                pattern,
            )
        else:
            rows = await conn.fetch(
                """
                SELECT course_id, course_name, course_code, course_duration,
                       duration_unit, description, enrolled_students, created_at, updated_at
                  FROM academic.v_course_summary
                 ORDER BY course_id ASC
                """
            )
        return [dict(r) for r in rows]

    @staticmethod
    async def get_by_id(conn: asyncpg.Connection, course_id: int) -> dict[str, Any] | None:
        row = await conn.fetchrow(
            """
            SELECT course_id, course_name, course_code, course_duration,
                   duration_unit, description, enrolled_students, created_at, updated_at
              FROM academic.v_course_summary
             WHERE course_id = $1
            """,
            course_id,
        )
        return dict(row) if row else None

    @staticmethod
    async def exists(conn: asyncpg.Connection, course_id: int) -> bool:
        return bool(
            await conn.fetchval(
                "SELECT EXISTS(SELECT 1 FROM academic.courses WHERE course_id = $1)",
                course_id,
            )
        )

    @staticmethod
    async def create(
        conn: asyncpg.Connection,
        *,
        course_name: str,
        course_code: str,
        course_duration: int,
        duration_unit: str,
        description: str,
    ) -> int:
        return await conn.fetchval(
            """
            INSERT INTO academic.courses (course_name, course_code, course_duration, duration_unit, description)
            VALUES ($1, $2, $3, $4, $5)
            RETURNING course_id
            """,
            course_name,
            course_code,
            course_duration,
            duration_unit,
            description,
        )

    @staticmethod
    async def update(
        conn: asyncpg.Connection,
        course_id: int,
        *,
        course_name: str | None = None,
        course_code: str | None = None,
        course_duration: int | None = None,
        duration_unit: str | None = None,
        description: str | None = None,
    ) -> bool:
        updated_id = await conn.fetchval(
            """
            UPDATE academic.courses
               SET course_name     = COALESCE($2, course_name),
                   course_code     = COALESCE($3, course_code),
                   course_duration = COALESCE($4, course_duration),
                   duration_unit   = COALESCE($5, duration_unit),
                   description     = COALESCE($6, description)
             WHERE course_id = $1
            RETURNING course_id
            """,
            course_id,
            course_name,
            course_code,
            course_duration,
            duration_unit,
            description,
        )
        return updated_id is not None

    @staticmethod
    async def delete(conn: asyncpg.Connection, course_id: int) -> bool:
        deleted_id = await conn.fetchval(
            "DELETE FROM academic.courses WHERE course_id = $1 RETURNING course_id",
            course_id,
        )
        return deleted_id is not None
