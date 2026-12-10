from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class AuditLogOut(BaseModel):
    audit_id: int
    student_id: int | None
    student_email: str
    action: str
    old_course_id: int | None
    new_course_id: int | None
    performed_by: str
    details: str
    created_at: datetime
