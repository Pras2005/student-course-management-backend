from __future__ import annotations

from datetime import date
from typing import Any

import asyncpg

STUDENT_JOIN_SELECT = """
SELECT s.student_id,
       s.user_id,
       s.first_name,
       s.last_name,
       s.email,
       COALESCE(s.phone, '') AS phone,
       s.enrollment_date,
       s.status,
       s.course_id,
       s.created_at,
       s.updated_at,
       c.course_name,
       c.course_code,
       c.course_duration,
       c.duration_unit,
       COALESCE(c.description, '') AS course_description
  FROM students s
  LEFT JOIN courses c ON c.course_id = s.course_id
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
            clauses.append(f"s.course_id = ${len(params)}")
        if status is not None:
            params.append(status)
            clauses.append(f"s.status = ${len(params)}")
        if search:
            params.append(f"%{search.strip()}%")
            idx = len(params)
            clauses.append(
                f"(s.first_name ILIKE ${idx} OR s.last_name ILIKE ${idx} "
                f"OR (s.first_name || ' ' || s.last_name) ILIKE ${idx} "
                f"OR s.email ILIKE ${idx} OR c.course_code ILIKE ${idx})"
            )

        where_sql = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"{STUDENT_JOIN_SELECT}{where_sql} ORDER BY s.student_id DESC"
        rows = await conn.fetch(sql, *params)
        return [_format_student_row(r) for r in rows]

    @staticmethod
    async def get_by_id(conn: asyncpg.Connection, student_id: int) -> dict[str, Any] | None:
        row = await conn.fetchrow(f"{STUDENT_JOIN_SELECT} WHERE s.student_id = $1", student_id)
        return _format_student_row(row) if row else None

    @staticmethod
    async def get_by_user_id(conn: asyncpg.Connection, user_id: int) -> dict[str, Any] | None:
        row = await conn.fetchrow(f"{STUDENT_JOIN_SELECT} WHERE s.user_id = $1", user_id)
        return _format_student_row(row) if row else None

    @staticmethod
    async def list_by_course(conn: asyncpg.Connection, course_id: int) -> list[dict[str, Any]]:
        rows = await conn.fetch(
            f"{STUDENT_JOIN_SELECT} WHERE s.course_id = $1 ORDER BY s.student_id ASC",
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
        """Invoke PL/pgSQL stored procedure sp_register_student inside active transaction."""
        return await conn.fetchval(
            """
            SELECT sp_register_student($1, $2, $3, $4, $5, $6, $7, $8, $9)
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
        """Invoke PL/pgSQL stored procedure sp_update_student inside active transaction."""
        return bool(
            await conn.fetchval(
                """
                SELECT sp_update_student($1, $2, $3, $4, $5, $6, $7, $8, $9)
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
        """Invoke PL/pgSQL stored procedure sp_delete_student (restrict or cascade)."""
        row = await conn.fetchrow(
            """
            SELECT deleted_student_id, detached_course_id, removed_user_id
              FROM sp_delete_student($1, $2, $3)
            """,
            student_id,
            mode,
            actor,
        )
        return dict(row)
