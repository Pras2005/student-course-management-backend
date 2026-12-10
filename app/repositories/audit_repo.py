from __future__ import annotations

from typing import Any

import asyncpg


class AuditRepository:
    @staticmethod
    async def list_recent(conn: asyncpg.Connection, *, limit: int = 50) -> list[dict[str, Any]]:
        rows = await conn.fetch(
            """
            SELECT audit_id,
                   student_id,
                   student_email,
                   action,
                   old_course_id,
                   new_course_id,
                   performed_by,
                   COALESCE(details, '') AS details,
                   created_at
              FROM audit.student_course_audit
             ORDER BY audit_id DESC
             LIMIT $1
            """,
            limit,
        )
        return [dict(r) for r in rows]
