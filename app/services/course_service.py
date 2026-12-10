from __future__ import annotations

from typing import Any

from app.core.exceptions import NotFoundError
from app.db.pool import DatabasePool
from app.repositories.course_repo import CourseRepository
from app.repositories.student_repo import StudentRepository
from app.schemas.course import CourseCreate, CourseUpdate


class CourseService:
    @staticmethod
    async def list_courses(db: DatabasePool, *, search: str | None = None) -> list[dict[str, Any]]:
        async with db.connection() as conn:
            return await CourseRepository.list_courses(conn, search=search)

    @staticmethod
    async def get_course(db: DatabasePool, course_id: int) -> dict[str, Any]:
        async with db.connection() as conn:
            course = await CourseRepository.get_by_id(conn, course_id)
        if course is None:
            raise NotFoundError(f"Course ID {course_id} does not exist.", code="COURSE_NOT_FOUND")
        return course

    @staticmethod
    async def create_course(db: DatabasePool, payload: CourseCreate) -> dict[str, Any]:
        async with db.transaction() as conn:
            course_id = await CourseRepository.create(
                conn,
                course_name=payload.course_name,
                course_code=payload.course_code,
                course_duration=payload.course_duration,
                duration_unit=payload.duration_unit,
                description=payload.description,
            )
            course = await CourseRepository.get_by_id(conn, course_id)
        return course  # type: ignore[return-value]

    @staticmethod
    async def update_course(
        db: DatabasePool,
        course_id: int,
        payload: CourseUpdate,
    ) -> dict[str, Any]:
        async with db.transaction() as conn:
            updated = await CourseRepository.update(
                conn,
                course_id,
                course_name=payload.course_name,
                course_code=payload.course_code,
                course_duration=payload.course_duration,
                duration_unit=payload.duration_unit,
                description=payload.description,
            )
            if not updated:
                raise NotFoundError(f"Course ID {course_id} does not exist.", code="COURSE_NOT_FOUND")
            course = await CourseRepository.get_by_id(conn, course_id)
        return course  # type: ignore[return-value]

    @staticmethod
    async def delete_course(db: DatabasePool, course_id: int) -> None:
        async with db.transaction() as conn:
            deleted = await CourseRepository.delete(conn, course_id)
            if not deleted:
                raise NotFoundError(f"Course ID {course_id} does not exist.", code="COURSE_NOT_FOUND")

    @staticmethod
    async def list_enrolled_students(db: DatabasePool, course_id: int) -> list[dict[str, Any]]:
        async with db.connection() as conn:
            if not await CourseRepository.exists(conn, course_id):
                raise NotFoundError(f"Course ID {course_id} does not exist.", code="COURSE_NOT_FOUND")
            return await StudentRepository.list_by_course(conn, course_id)
