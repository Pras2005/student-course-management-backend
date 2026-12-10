from __future__ import annotations

from typing import Any

from app.core.exceptions import ForbiddenError, NotFoundError
from app.core.roles import Role
from app.core.security import hash_password
from app.db.pool import DatabasePool
from app.repositories.auth_repo import AuthRepository
from app.repositories.student_repo import StudentRepository
from app.schemas.auth import CurrentUser
from app.schemas.student import StudentCreate, StudentDeleteResult, StudentUpdate


class StudentService:
    @staticmethod
    async def register_student(
        db: DatabasePool,
        payload: StudentCreate,
        *,
        actor: str,
    ) -> dict[str, Any]:
        """Register student (and optional auth.users login) inside one atomic transaction.

        If course validation inside academic.sp_register_student fails, PostgreSQL
        automatically rolls back both the student insert and any created auth.users row.
        """
        async with db.transaction() as conn:
            user_id: int | None = None
            if payload.portal_password:
                user_id = await AuthRepository.create_user(
                    conn,
                    email=str(payload.email),
                    password_hash=hash_password(payload.portal_password),
                    role=Role.STUDENT.value,
                )

            student_id = await StudentRepository.register_via_sp(
                conn,
                first_name=payload.first_name,
                last_name=payload.last_name,
                email=str(payload.email),
                phone=payload.phone,
                course_id=payload.course_id,
                enrollment_date=payload.enrollment_date,
                status=payload.status,
                user_id=user_id,
                actor=actor,
            )
            student = await StudentRepository.get_by_id(conn, student_id)
        return student  # type: ignore[return-value]

    @staticmethod
    async def list_students(
        db: DatabasePool,
        current_user: CurrentUser,
        *,
        course_id: int | None = None,
        status: str | None = None,
        search: str | None = None,
    ) -> list[dict[str, Any]]:
        async with db.connection() as conn:
            if current_user.role == Role.STUDENT.value:
                own = await StudentRepository.get_by_user_id(conn, current_user.user_id)
                return [own] if own else []
            return await StudentRepository.list_students(
                conn,
                course_id=course_id,
                status=status,
                search=search,
            )

    @staticmethod
    async def get_my_profile(db: DatabasePool, current_user: CurrentUser) -> dict[str, Any]:
        async with db.connection() as conn:
            if current_user.student_id is not None:
                student = await StudentRepository.get_by_id(conn, current_user.student_id)
            else:
                student = await StudentRepository.get_by_user_id(conn, current_user.user_id)
        if student is None:
            raise NotFoundError(
                "No student profile is linked to this account.",
                code="STUDENT_NOT_FOUND",
            )
        return student

    @staticmethod
    async def get_student(
        db: DatabasePool,
        student_id: int,
        current_user: CurrentUser,
    ) -> dict[str, Any]:
        if current_user.role == Role.STUDENT.value:
            if current_user.student_id != student_id:
                raise ForbiddenError("Students can only view their own profile and course details.")

        async with db.connection() as conn:
            student = await StudentRepository.get_by_id(conn, student_id)
        if student is None:
            raise NotFoundError(f"Student ID {student_id} does not exist.", code="STUDENT_NOT_FOUND")
        return student

    @staticmethod
    async def update_student(
        db: DatabasePool,
        student_id: int,
        payload: StudentUpdate,
        *,
        actor: str,
    ) -> dict[str, Any]:
        update_course = payload.unassign_course or (payload.course_id is not None)
        target_course_id = None if payload.unassign_course else payload.course_id

        async with db.transaction() as conn:
            await StudentRepository.update_via_sp(
                conn,
                student_id=student_id,
                first_name=payload.first_name,
                last_name=payload.last_name,
                email=str(payload.email) if payload.email is not None else None,
                phone=payload.phone,
                status=payload.status,
                course_id=target_course_id,
                update_course=update_course,
                actor=actor,
            )
            student = await StudentRepository.get_by_id(conn, student_id)
        return student  # type: ignore[return-value]

    @staticmethod
    async def delete_student(
        db: DatabasePool,
        student_id: int,
        *,
        mode: str,
        actor: str,
    ) -> StudentDeleteResult:
        async with db.transaction() as conn:
            result = await StudentRepository.delete_via_sp(
                conn,
                student_id=student_id,
                mode=mode,
                actor=actor,
            )

        removed_user = result["removed_user_id"] is not None
        detached_course_id = result["detached_course_id"]
        if mode == "cascade" and detached_course_id is not None:
            msg = (
                f"Deleted student #{student_id} with cascade policy "
                f"(detached from course #{detached_course_id})."
            )
        else:
            msg = f"Deleted student #{student_id} (policy: {mode})."

        return StudentDeleteResult(
            deleted_student_id=result["deleted_student_id"],
            mode=mode,  # type: ignore[arg-type]
            detached_course_id=detached_course_id,
            removed_user_account=removed_user,
            message=msg,
        )
