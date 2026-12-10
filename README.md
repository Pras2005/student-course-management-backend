# Student & Course Management System — Backend Task

An asynchronous REST API and relational SQL backend for managing students and their associated courses, built with **FastAPI**, **PostgreSQL (`asyncpg`)**, **PL/pgSQL stored procedures**, **ACID transactions**, **JWT Role-Based Access Control (Admin & Student)**, and a lightweight **Academic Registry frontend**.

---

## Highlights & Requirements Coverage

| Requirement | Implementation |
| --- | --- |
| **Course Table** (`course_id`, `course_name`, `course_code` UNIQUE, `course_duration` CHECK > 0) | Defined in [`sql/01_schema.sql`](sql/01_schema.sql) with `duration_unit` (`weeks` / `months`) and indexes |
| **Enhanced Student Table** with `course_id` FK | `students.course_id REFERENCES courses(course_id) ON DELETE RESTRICT` + `user_id` FK for Student-role login |
| **PL/pgSQL Stored Procedures** | `sp_register_student`, `sp_update_student`, `sp_delete_student` in [`sql/02_stored_procedures.sql`](sql/02_stored_procedures.sql) |
| **Transaction Management** | Explicit `asyncpg` transactions (`async with db.transaction():`) ensuring full rollback on validation or constraint errors |
| **Add Student with Course Validation** | `POST /api/students` validates course existence inside `sp_register_student` and optionally provisions a Student login atomically |
| **Retrieve Students with Course Details** | `GET /api/students` (`LEFT JOIN courses`) with search, status, and `course_id` filters |
| **Retrieve Students Enrolled in a Course** | `GET /api/courses/{course_id}/students` |
| **Update Student & Reassign Course** | `PUT /api/students/{student_id}` using row-level locking (`FOR UPDATE`) inside `sp_update_student` |
| **Delete Student Policies (`restrict` / `cascade`)** | `DELETE /api/students/{student_id}?mode=restrict\|cascade` via `sp_delete_student` |
| **Role-Based Access Control** | JWT Bearer tokens with **Admin** (full CRUD) and **Student** (read-only access strictly to own profile & enrolled course) |
| **Bonus Frontend & API Docs** | Interactive Swagger UI (`/docs`), Postman Collection (`docs/postman_collection.json`), and Academic Registry UI (`/`) |

---

## Architecture & File Separation

```text
.
├── app/
│   ├── main.py                 # FastAPI app factory, lifespan pool management, static UI mount
│   ├── core/
│   │   ├── config.py           # Pydantic-settings environment configuration
│   │   ├── exceptions.py       # Domain exceptions + asyncpg Postgres error mapper
│   │   ├── roles.py            # Role enum (admin, student)
│   │   └── security.py         # PBKDF2-HMAC-SHA256 hashing & HS256 JWT helpers
│   ├── db/
│   │   ├── pool.py             # Asyncpg connection pool & atomic transaction context manager
│   │   ├── initializer.py      # Idempotent SQL schema & stored procedure loader
│   │   └── seed.py             # Demo courses, admin, and student seed data
│   ├── deps/
│   │   ├── auth.py             # Bearer JWT verification & RBAC dependencies (require_admin)
│   │   └── db.py               # FastAPI DB pool & settings dependency injectors
│   ├── schemas/                # Separated Pydantic v2 request/response contracts
│   │   ├── auth.py
│   │   ├── course.py
│   │   ├── student.py
│   │   └── audit.py
│   ├── repositories/           # Pure asyncpg parameterized SQL & stored-procedure calls
│   │   ├── auth_repo.py
│   │   ├── course_repo.py
│   │   ├── student_repo.py
│   │   └── audit_repo.py
│   ├── services/               # Business rules & ACID transaction orchestration
│   │   ├── auth_service.py
│   │   ├── course_service.py
│   │   └── student_service.py
│   └── routers/                # Thin HTTP route handlers grouped by resource
│       ├── health.py
│       ├── auth.py
│       ├── courses.py
│       ├── students.py
│       └── audit.py
├── sql/
│   ├── 01_schema.sql           # Normalized tables, constraints, and indexes
│   ├── 02_stored_procedures.sql# PL/pgSQL stored procedures
│   └── 03_seed.sql             # Standalone course catalog seed
├── frontend/                   # Bonus Academic Registry UI (HTML/CSS/JS)
├── tests/                      # End-to-end async pytest suite against live PostgreSQL
├── docs/
│   ├── postman_collection.json # Importable Postman v2.1 collection
│   └── screenshots/            # Swagger UI & Frontend verification captures
├── docker-compose.yml
├── Dockerfile
├── pyproject.toml
└── requirements.txt
```

---

## Database Design & Stored Procedures

### Entity Relationship Diagram

```mermaid
erDiagram
    COURSES ||--o{ STUDENTS : "enrolls (ON DELETE RESTRICT)"
    USERS ||--o| STUDENTS : "authenticates (ON DELETE SET NULL)"

    COURSES {
        serial course_id PK
        varchar course_name
        varchar course_code UK
        integer course_duration
        varchar duration_unit
        text description
        timestamptz created_at
        timestamptz updated_at
    }

    USERS {
        serial user_id PK
        varchar email UK
        varchar password_hash
        varchar role
        timestamptz created_at
    }

    STUDENTS {
        serial student_id PK
        integer user_id FK
        varchar first_name
        varchar last_name
        varchar email UK
        varchar phone
        date enrollment_date
        varchar status
        integer course_id FK
        timestamptz created_at
        timestamptz updated_at
    }

    STUDENT_COURSE_AUDIT {
        serial audit_id PK
        integer student_id
        varchar student_email
        varchar action
        integer old_course_id
        integer new_course_id
        varchar performed_by
        text details
        timestamptz created_at
    }
```

### PL/pgSQL Stored Procedures ([`sql/02_stored_procedures.sql`](sql/02_stored_procedures.sql))

1. **`sp_register_student(...)`**
   - Verifies that `p_course_id` exists in `courses` (raises `COURSE_NOT_FOUND` -> HTTP `404` if missing).
   - Inserts the normalized student record and writes a `REGISTER` entry to `student_course_audit`.
   - Executed inside an `asyncpg` transaction alongside optional `users` creation: if course validation fails, the entire transaction rolls back cleanly with zero orphaned rows.
2. **`sp_update_student(...)`**
   - Acquires a row-level lock (`SELECT ... FOR UPDATE`) on the target student to prevent lost updates.
   - Validates any reassigned `course_id`, updates fields, and logs `COURSE_REASSIGN` or `UPDATE` in `student_course_audit`.
3. **`sp_delete_student(p_student_id, p_mode, p_actor)`**
   - **`mode = 'restrict'`**: Blocks deletion (`RESTRICTED_DELETION` -> HTTP `409 Conflict`) if the student is currently associated with a course (`course_id IS NOT NULL`). Succeeds once the student is unassigned.
   - **`mode = 'cascade'`**: Logs the detached `course_id` in `student_course_audit`, removes the student record, and cleans up the linked `student`-role account in `users` atomically.

Manual SQL execution (optional — the app also loads these automatically when `AUTO_INIT_SCHEMA=true`):

```bash
psql "$DATABASE_URL" -f sql/01_schema.sql
psql "$DATABASE_URL" -f sql/02_stored_procedures.sql
psql "$DATABASE_URL" -f sql/03_seed.sql
```

---

## Setup & Running the Application

### Option 1: Docker Compose (Recommended — Starts PostgreSQL 16 + FastAPI)

```bash
docker compose up --build
```

- **Registry Frontend:** http://localhost:8000/
- **Swagger UI:** http://localhost:8000/docs
- **Health Check:** http://localhost:8000/health

### Option 2: Local Python + PostgreSQL

1. Create a PostgreSQL database:
   ```bash
   createdb student_course_db
   ```
2. Configure environment variables:
   ```bash
   cp .env.example .env
   # Edit DATABASE_URL in .env to match your local PostgreSQL credentials
   ```
3. Install dependencies and start the ASGI server:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   uvicorn app.main:app --reload --port 8000
   ```

---

## Demo Credentials (RBAC)

When `SEED_DEMO_DATA=true`, the backend idempotently seeds 4 courses, 1 Admin account, and 5 Student accounts:

| Role | Email | Password | Permissions |
| --- | --- | --- | --- |
| **Admin** | `admin@sciqus.edu` | `Admin@123` | Full CRUD on courses & students, course rosters, restrict/cascade delete, audit logs |
| **Student** | `aarav.sharma@sciqus.edu` | `Student@123` | Read-only access to own student record & enrolled course (`GET /api/students/me`); `403 Forbidden` on other students or admin operations |

---

## API Reference

| Method | Endpoint | Access | Description |
| --- | --- | --- | --- |
| `GET` | `/health` | Public | API & PostgreSQL (`asyncpg`) health status |
| `POST` | `/api/auth/login` | Public | Exchange email/password for JWT Bearer token |
| `GET` | `/api/auth/me` | Authenticated | Current user profile & role |
| `GET` | `/api/courses` | Authenticated | List all courses with `enrolled_students` counts |
| `POST` | `/api/courses` | Admin | Create a new course |
| `GET` | `/api/courses/{course_id}` | Authenticated | Retrieve single course details |
| `PUT` | `/api/courses/{course_id}` | Admin | Update course fields |
| `DELETE` | `/api/courses/{course_id}` | Admin | Delete course (blocked by FK if students are enrolled) |
| `GET` | `/api/courses/{course_id}/students` | Admin | Retrieve all students enrolled in a specific course |
| `POST` | `/api/students` | Admin | Register student with validated course (`sp_register_student`) |
| `GET` | `/api/students` | Admin / Student | List students with course details (Student sees only self) |
| `GET` | `/api/students/me` | Authenticated | Logged-in student's own profile & course details |
| `GET` | `/api/students/{student_id}` | Admin / Self | Retrieve single student (Student receives `403` for other IDs) |
| `PUT` | `/api/students/{student_id}` | Admin | Update student & reassign/unassign course (`sp_update_student`) |
| `DELETE` | `/api/students/{student_id}?mode=restrict\|cascade` | Admin | Delete student with restrict or cascade policy (`sp_delete_student`) |
| `GET` | `/api/audit-logs` | Admin | View transactional audit history |

---

## Running Automated Tests

The async test suite verifies RBAC, course constraints, PL/pgSQL stored procedures, ACID rollback on failed course validation, and both `restrict` and `cascade` deletion policies directly against PostgreSQL:

```bash
TEST_DATABASE_URL="postgresql://user:pass@localhost:5432/student_course_test" pytest -v
```

```text
tests/test_api.py::test_health_endpoint PASSED                                  [ 20%]
tests/test_api.py::test_auth_and_rbac_enforcement PASSED                        [ 40%]
tests/test_api.py::test_course_crud_and_constraints PASSED                      [ 60%]
tests/test_api.py::test_student_registration_and_transaction_rollback PASSED    [ 80%]
tests/test_api.py::test_student_update_reassignment_and_delete_policies PASSED  [100%]
============================== 5 passed in 1.30s ===============================
```

---

## Output Demonstration

### Interactive Swagger UI (`/docs`)
![Swagger UI](docs/screenshots/swagger_ui.png)

### Academic Registry — Administrator Workspace
![Admin Workspace](docs/screenshots/frontend_admin.png)

### Academic Registry — Student Role (Read-Only Scoped View)
![Student Read-Only View](docs/screenshots/frontend_student.png)

> A ready-to-import Postman collection is included at [`docs/postman_collection.json`](docs/postman_collection.json).
