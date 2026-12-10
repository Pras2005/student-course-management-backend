from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response, status

from app.db.pool import DatabasePool
from app.deps.auth import get_current_user, require_admin
from app.deps.db import get_db
from app.schemas.auth import CurrentUser
from app.schemas.course import CourseCreate, CourseOut, CourseUpdate
from app.schemas.student import StudentOut
from app.services.course_service import CourseService

router = APIRouter(prefix="/api/courses", tags=["Courses"])


@router.get(
    "",
    response_model=list[CourseOut],
    summary="List all courses with enrolled student counts (via academic.v_course_summary)",
)
async def list_courses(
    search: str | None = Query(default=None, description="Filter by course name or code"),
    _current_user: CurrentUser = Depends(get_current_user),
    db: DatabasePool = Depends(get_db),
) -> list[CourseOut]:
    rows = await CourseService.list_courses(db, search=search)
    return [CourseOut(**r) for r in rows]


@router.get(
    "/{course_id}",
    response_model=CourseOut,
    summary="Retrieve a single course by ID",
)
async def get_course(
    course_id: int,
    _current_user: CurrentUser = Depends(get_current_user),
    db: DatabasePool = Depends(get_db),
) -> CourseOut:
    row = await CourseService.get_course(db, course_id)
    return CourseOut(**row)


@router.post(
    "",
    response_model=CourseOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new course (Admin only)",
)
async def create_course(
    payload: CourseCreate,
    _admin: CurrentUser = Depends(require_admin),
    db: DatabasePool = Depends(get_db),
) -> CourseOut:
    row = await CourseService.create_course(db, payload)
    return CourseOut(**row)


@router.put(
    "/{course_id}",
    response_model=CourseOut,
    summary="Update course details (Admin only)",
)
async def update_course(
    course_id: int,
    payload: CourseUpdate,
    _admin: CurrentUser = Depends(require_admin),
    db: DatabasePool = Depends(get_db),
) -> CourseOut:
    row = await CourseService.update_course(db, course_id, payload)
    return CourseOut(**row)


@router.delete(
    "/{course_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a course (Admin only; blocked if students are enrolled)",
)
async def delete_course(
    course_id: int,
    _admin: CurrentUser = Depends(require_admin),
    db: DatabasePool = Depends(get_db),
) -> Response:
    await CourseService.delete_course(db, course_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/{course_id}/students",
    response_model=list[StudentOut],
    summary="Retrieve all students enrolled in a specific course (Admin only)",
)
async def list_course_students(
    course_id: int,
    _admin: CurrentUser = Depends(require_admin),
    db: DatabasePool = Depends(get_db),
) -> list[StudentOut]:
    rows = await CourseService.list_enrolled_students(db, course_id)
    return [StudentOut(**r) for r in rows]
