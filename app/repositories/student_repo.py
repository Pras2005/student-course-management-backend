from __future__ import annotations

from datetime import date
from typing import Any

import asyncpg

STUDENT_VIEW_SELECT = """
SELECT student_id,
       user_id,
       first_name,
       last_name,
       email,
       phone,
       enrollment_date,
       status,
       course_id,
       created_at,
       updated_at,
       course_name,
       course_code,
       course_duration,
       duration_unit,
       course_description
  FROM academic.v_student_enrollments
"""


def _format_student_row(row: asyncpg.Record) -> dict[str, Any]:
    course = None
    if row["course_id"] is not None:
        course = {
            "course_id": row["course_id"],
            "course_name": row["course_name"],
            "course_code": row["course_code"],
            "course_duration": row["course_duration"],
            "duration_unit": row["duration_unit"],
            "description": row["course_description"],
        }
    return {
        "student_id": row["student_id"],
        "user_id": row["user_id"],
        "first_name": row["first_name"],
        "last_name": row["last_name"],
        "full_name": f"{row['first_name']} {row['last_name']}".strip(),
        "email": row["email"],
        "phone": row["phone"],
        "enrollment_date": row["enrollment_date"],
        "status": row["status"],
        "course_id": row["course_id"],
        "course": course,
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


class StudentRepository:
    @staticmethod
    async def list_students(
        conn: asyncpg.Connection,
        *,
        course_id: int | None = None,
        status: str | None = None,
        search: str | None = None,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []

        if course_id is not None:
            params.append(course_id)
            clauses.append(f"course_id = ${len(params)}")
        if status is not None:
            params.append(status)
            clauses.append(f"status = ${len(params)}")
        if search:
            params.append(f"%{search.strip()}%")
            idx = len(params)
            clauses.append(
                f"(first_name ILIKE ${idx} OR last_name ILIKE ${idx} "
                f"OR (first_name || ' ' || last_name) ILIKE ${idx} "
                f"OR email ILIKE ${idx} OR course_code ILIKE ${idx})"
            )

        where_sql = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"{STUDENT_VIEW_SELECT}{where_sql} ORDER BY student_id DESC"
        rows = await conn.fetch(sql, *params)
        return [_format_student_row(r) for r in rows]

    @staticmethod
    async def get_by_id(conn: asyncpg.Connection, student_id: int) -> dict[str, Any] | None:
        row = await conn.fetchrow(f"{STUDENT_VIEW_SELECT} WHERE student_id = $1", student_id)
        return _format_student_row(row) if row else None

    @staticmethod
    async def get_by_user_id(conn: asyncpg.Connection, user_id: int) -> dict[str, Any] | None:
        row = await conn.fetchrow(f"{STUDENT_VIEW_SELECT} WHERE user_id = $1", user_id)
        return _format_student_row(row) if row else None

    @staticmethod
    async def list_by_course(conn: asyncpg.Connection, course_id: int) -> list[dict[str, Any]]:
        rows = await conn.fetch(
            f"{STUDENT_VIEW_SELECT} WHERE course_id = $1 ORDER BY student_id ASC",
            course_id,
        )
        return [_format_student_row(r) for r in rows]

    @staticmethod
    async def register_via_sp(
        conn: asyncpg.Connection,
        *,
        first_name: str,
        last_name: str,
        email: str,
        phone: str,
        course_id: int | None,
        enrollment_date: date | None,
        status: str,
        user_id: int | None,
        actor: str,
    ) -> int:
        """Invoke academic.sp_register_student inside the active transaction."""
        return await conn.fetchval(
            """
            SELECT academic.sp_register_student($1, $2, $3, $4, $5, $6, $7, $8, $9)
            """,
            first_name,
            last_name,
            email,
            phone,
            course_id,
            enrollment_date,
            status,
            user_id,
            actor,
        )

    @staticmethod
    async def update_via_sp(
        conn: asyncpg.Connection,
        *,
        student_id: int,
        first_name: str | None,
        last_name: str | None,
        email: str | None,
        phone: str | None,
        status: str | None,
        course_id: int | None,
        update_course: bool,
        actor: str,
    ) -> bool:
        """Invoke academic.sp_update_student inside the active transaction."""
        return bool(
            await conn.fetchval(
                """
                SELECT academic.sp_update_student($1, $2, $3, $4, $5, $6, $7, $8, $9)
                """,
                student_id,
                first_name,
                last_name,
                email,
                phone,
                status,
                course_id,
                update_course,
                actor,
            )
        )

    @staticmethod
    async def delete_via_sp(
        conn: asyncpg.Connection,
        *,
        student_id: int,
        mode: str,
        actor: str,
    ) -> dict[str, Any]:
        """Invoke academic.sp_delete_student (restrict or cascade policy)."""
        row = await conn.fetchrow(
            """
            SELECT deleted_student_id, detached_course_id, removed_user_id
              FROM academic.sp_delete_student($1, $2, $3)
            """,
            student_id,
            mode,
            actor,
        )
        return dict(row)
