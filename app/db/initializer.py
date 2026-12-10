from __future__ import annotations

from app.core.config import PROJECT_ROOT
from app.db.pool import DatabasePool


async def initialize_database(db: DatabasePool) -> None:
    """Apply PostgreSQL schema DDL and PL/pgSQL stored procedures idempotently."""
    schema_sql = (PROJECT_ROOT / "sql" / "01_schema.sql").read_text(encoding="utf-8")
    proc_sql = (PROJECT_ROOT / "sql" / "02_stored_procedures.sql").read_text(encoding="utf-8")

    async with db.transaction() as conn:
        await conn.execute(schema_sql)
        await conn.execute(proc_sql)
