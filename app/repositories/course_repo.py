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
                SELECT c.course_id,
                       c.course_name,
                       c.course_code,
                       c.course_duration,
                       c.duration_unit,
                       COALESCE(c.description, '') AS description,
                       COUNT(s.student_id)::INT    AS enrolled_students,
                       c.created_at,
                       c.updated_at
                  FROM courses c
                  LEFT JOIN students s ON s.course_id = c.course_id
                 WHERE c.course_name ILIKE $1 OR c.course_code ILIKE $1
                 GROUP BY c.course_id
                 ORDER BY c.course_id ASC
                """,
                pattern,
            )
        else:
            rows = await conn.fetch(
                """
                SELECT c.course_id,
                       c.course_name,
                       c.course_code,
                       c.course_duration,
                       c.duration_unit,
                       COALESCE(c.description, '') AS description,
                       COUNT(s.student_id)::INT    AS enrolled_students,
                       c.created_at,
                       c.updated_at
                  FROM courses c
                  LEFT JOIN students s ON s.course_id = c.course_id
                 GROUP BY c.course_id
                 ORDER BY c.course_id ASC
                """
            )
        return [dict(r) for r in rows]

    @staticmethod
    async def get_by_id(conn: asyncpg.Connection, course_id: int) -> dict[str, Any] | None:
        row = await conn.fetchrow(
            """
            SELECT c.course_id,
                   c.course_name,
                   c.course_code,
                   c.course_duration,
                   c.duration_unit,
                   COALESCE(c.description, '') AS description,
                   COUNT(s.student_id)::INT    AS enrolled_students,
                   c.created_at,
                   c.updated_at
              FROM courses c
              LEFT JOIN students s ON s.course_id = c.course_id
             WHERE c.course_id = $1
             GROUP BY c.course_id
            """,
            course_id,
        )
        return dict(row) if row else None

    @staticmethod
    async def exists(conn: asyncpg.Connection, course_id: int) -> bool:
        return bool(
            await conn.fetchval(
                "SELECT EXISTS(SELECT 1 FROM courses WHERE course_id = $1)",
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
            INSERT INTO courses (course_name, course_code, course_duration, duration_unit, description)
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
            UPDATE courses
               SET course_name     = COALESCE($2, course_name),
                   course_code     = COALESCE($3, course_code),
                   course_duration = COALESCE($4, course_duration),
                   duration_unit   = COALESCE($5, duration_unit),
                   description     = COALESCE($6, description),
                   updated_at      = CURRENT_TIMESTAMP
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
            "DELETE FROM courses WHERE course_id = $1 RETURNING course_id",
            course_id,
        )
        return deleted_id is not None
