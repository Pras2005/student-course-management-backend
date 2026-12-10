from __future__ import annotations

from datetime import date

from app.core.roles import Role
from app.core.security import hash_password
from app.db.pool import DatabasePool

DEMO_COURSES = [
    (
        "Backend Engineering with SQL & APIs",
        "CS-301",
        6,
        "months",
        "Relational modeling, query optimization, REST APIs, and transactional systems.",
    ),
    (
        "Distributed Systems & Cloud Architecture",
        "CS-402",
        16,
        "weeks",
        "Fault-tolerant services, replication, observability, and container orchestration.",
    ),
    (
        "Applied Data Engineering",
        "DS-210",
        4,
        "months",
        "ETL pipelines, analytical warehousing, indexing strategies, and data governance.",
    ),
    (
        "Full-Stack Web Systems",
        "WD-205",
        24,
        "weeks",
        "End-to-end web architecture from PostgreSQL schemas to accessible interfaces.",
    ),
]

DEMO_STUDENTS = [
    ("Aarav", "Sharma", "aarav.sharma@sciqus.edu", "+91-98201-44101", "CS-301", date(2026, 8, 18), "active"),
    ("Meera", "Nair", "meera.nair@sciqus.edu", "+91-98201-44102", "CS-301", date(2026, 8, 22), "active"),
    ("Rohan", "Kulkarni", "rohan.kulkarni@sciqus.edu", "+91-98201-44103", "CS-402", date(2026, 9, 4), "active"),
    ("Ananya", "Deshmukh", "ananya.deshmukh@sciqus.edu", "+91-98201-44104", "DS-210", date(2026, 9, 10), "active"),
    ("Kabir", "Mehta", "kabir.mehta@sciqus.edu", "+91-98201-44105", "WD-205", date(2026, 7, 15), "graduated"),
]


async def seed_demo_data(db: DatabasePool) -> None:
    """Idempotently seed default admin, sample courses, and student accounts."""
    async with db.transaction() as conn:
        # 1. Admin account
        await conn.execute(
            """
            INSERT INTO users (email, password_hash, role)
            VALUES ($1, $2, $3)
            ON CONFLICT (email) DO NOTHING
            """,
            "admin@sciqus.edu",
            hash_password("Admin@123"),
            Role.ADMIN.value,
        )

        # 2. Sample courses
        for name, code, duration, unit, description in DEMO_COURSES:
            await conn.execute(
                """
                INSERT INTO courses (course_name, course_code, course_duration, duration_unit, description)
                VALUES ($1, $2, $3, $4, $5)
                ON CONFLICT (course_code) DO NOTHING
                """,
                name,
                code,
                duration,
                unit,
                description,
            )

        # Only seed sample students if the students table is empty
        existing_students = await conn.fetchval("SELECT COUNT(*) FROM students")
        if existing_students and existing_students > 0:
            return

        course_rows = await conn.fetch("SELECT course_id, course_code FROM courses")
        course_map = {row["course_code"]: row["course_id"] for row in course_rows}

        for first_name, last_name, email, phone, course_code, enrolled_on, status_val in DEMO_STUDENTS:
            user_id = await conn.fetchval(
                """
                INSERT INTO users (email, password_hash, role)
                VALUES ($1, $2, $3)
                ON CONFLICT (email) DO UPDATE SET email = EXCLUDED.email
                RETURNING user_id
                """,
                email,
                hash_password("Student@123"),
                Role.STUDENT.value,
            )

            course_id = course_map.get(course_code)
            await conn.fetchval(
                """
                SELECT sp_register_student($1, $2, $3, $4, $5, $6, $7, $8, $9)
                """,
                first_name,
                last_name,
                email,
                phone,
                course_id,
                enrolled_on,
                status_val,
                user_id,
                "seed@sciqus.edu",
            )
