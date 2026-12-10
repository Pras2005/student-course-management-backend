from __future__ import annotations

from fastapi import APIRouter, Depends

from app.db.pool import DatabasePool
from app.deps.db import get_db

router = APIRouter(tags=["Health"])


@router.get("/health", summary="Check API, PostgreSQL schemas, and asyncpg connection health")
async def health_check(db: DatabasePool = Depends(get_db)) -> dict[str, object]:
    healthy = await db.ping()
    return {
        "status": "ok" if healthy else "degraded",
        "database": "postgresql (asyncpg)",
        "schemas": ["auth", "academic", "audit"],
        "rbac": "stateless-jwt",
        "database_connected": healthy,
    }
