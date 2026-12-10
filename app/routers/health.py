from __future__ import annotations

from fastapi import APIRouter, Depends

from app.db.pool import DatabasePool
from app.deps.db import get_db

router = APIRouter(tags=["Health"])


@router.get("/health", summary="Check API and PostgreSQL connection health")
async def health_check(db: DatabasePool = Depends(get_db)) -> dict[str, str | bool]:
    healthy = await db.ping()
    return {
        "status": "ok" if healthy else "degraded",
        "database": "postgresql (asyncpg)",
        "database_connected": healthy,
    }
