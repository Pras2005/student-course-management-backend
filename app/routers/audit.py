from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query

from app.db.pool import DatabasePool
from app.deps.auth import require_admin
from app.deps.db import get_db
from app.repositories.audit_repo import AuditRepository
from app.schemas.audit import AuditLogOut

router = APIRouter(prefix="/api/audit-logs", tags=["Audit Trail"])


@router.get(
    "",
    response_model=list[AuditLogOut],
    summary="View transactional audit log of registrations, reassignments, and deletions (Admin only)",
)
async def list_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    _admin: dict[str, Any] = Depends(require_admin),
    db: DatabasePool = Depends(get_db),
) -> list[AuditLogOut]:
    async with db.connection() as conn:
        rows = await AuditRepository.list_recent(conn, limit=limit)
    return [AuditLogOut(**r) for r in rows]
