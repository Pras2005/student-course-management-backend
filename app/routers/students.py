from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query, status

from app.db.pool import DatabasePool
from app.deps.auth import get_current_user, require_admin
from app.deps.db import get_db
from app.schemas.auth import CurrentUser
from app.schemas.student import (
    StudentCreate,
    StudentDeleteResult,
    StudentOut,
    StudentUpdate,
)
from app.services.student_service import StudentService

router = APIRouter(prefix="/api/students", tags=["Students"])


@router.post(
    "",
    response_model=StudentOut,
    status_code=status.HTTP_201_CREATED,
    summary="Register a student with course assignment via academic.sp_register_student (Admin only)",
)
async def register_student(
    payload: StudentCreate,
    admin: CurrentUser = Depends(require_admin),
    db: DatabasePool = Depends(get_db),
) -> StudentOut:
    row = await StudentService.register_student(db, payload, actor=admin.email)
    return StudentOut(**row)


@router.get(
    "",
    response_model=list[StudentOut],
    summary="Retrieve students with associated course details (Admin: all; Student: self)",
)
async def list_students(
    course_id: int | None = Query(default=None, gt=0, description="Filter by enrolled course ID"),
    student_status: Literal["active", "inactive", "graduated"] | None = Query(
        default=None,
        alias="status",
        description="Filter by enrollment status",
    ),
    search: str | None = Query(default=None, description="Search by student name, email, or course code"),
    current_user: CurrentUser = Depends(get_current_user),
    db: DatabasePool = Depends(get_db),
) -> list[StudentOut]:
    rows = await StudentService.list_students(
        db,
        current_user,
        course_id=course_id,
        status=student_status,
        search=search,
    )
    return [StudentOut(**r) for r in rows]


@router.get(
    "/me",
    response_model=StudentOut,
    summary="Retrieve the logged-in student's own profile and enrolled course details",
)
async def get_my_student_profile(
    current_user: CurrentUser = Depends(get_current_user),
    db: DatabasePool = Depends(get_db),
) -> StudentOut:
    row = await StudentService.get_my_profile(db, current_user)
    return StudentOut(**row)


@router.get(
    "/{student_id}",
    response_model=StudentOut,
    summary="Retrieve a specific student with course info (Admin: any; Student: self only)",
)
async def get_student(
    student_id: int,
    current_user: CurrentUser = Depends(get_current_user),
    db: DatabasePool = Depends(get_db),
) -> StudentOut:
    row = await StudentService.get_student(db, student_id, current_user)
    return StudentOut(**row)


@router.put(
    "/{student_id}",
    response_model=StudentOut,
    summary="Update student details & reassign course via academic.sp_update_student (Admin only)",
)
async def update_student(
    student_id: int,
    payload: StudentUpdate,
    admin: CurrentUser = Depends(require_admin),
    db: DatabasePool = Depends(get_db),
) -> StudentOut:
    row = await StudentService.update_student(db, student_id, payload, actor=admin.email)
    return StudentOut(**row)


@router.delete(
    "/{student_id}",
    response_model=StudentDeleteResult,
    summary="Delete a student with restrict or cascade policy via academic.sp_delete_student (Admin only)",
)
async def delete_student(
    student_id: int,
    mode: Literal["restrict", "cascade"] = Query(
        default="restrict",
        description=(
            "'restrict' blocks deletion if the student is assigned to a course; "
            "'cascade' audits detachment, deletes the student, and removes their linked auth.users login."
        ),
    ),
    admin: CurrentUser = Depends(require_admin),
    db: DatabasePool = Depends(get_db),
) -> StudentDeleteResult:
    return await StudentService.delete_student(
        db,
        student_id,
        mode=mode,
        actor=admin.email,
    )
