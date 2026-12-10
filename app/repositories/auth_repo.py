from __future__ import annotations

from typing import Any

import asyncpg


class AuthRepository:
    @staticmethod
    async def get_user_by_email(conn: asyncpg.Connection, email: str) -> dict[str, Any] | None:
        row = await conn.fetchrow(
            """
            SELECT u.user_id, u.email, u.password_hash, u.role, s.student_id
              FROM users u
              LEFT JOIN students s ON s.user_id = u.user_id
             WHERE LOWER(u.email) = LOWER($1)
            """,
            email.strip(),
        )
        return dict(row) if row else None

    @staticmethod
    async def get_user_by_id(conn: asyncpg.Connection, user_id: int) -> dict[str, Any] | None:
        row = await conn.fetchrow(
            """
            SELECT u.user_id, u.email, u.role, s.student_id
              FROM users u
              LEFT JOIN students s ON s.user_id = u.user_id
             WHERE u.user_id = $1
            """,
            user_id,
        )
        return dict(row) if row else None

    @staticmethod
    async def create_user(
        conn: asyncpg.Connection,
        *,
        email: str,
        password_hash: str,
        role: str,
    ) -> int:
        return await conn.fetchval(
            """
            INSERT INTO users (email, password_hash, role)
            VALUES (LOWER($1), $2, $3)
            RETURNING user_id
            """,
            email.strip(),
            password_hash,
            role,
        )
