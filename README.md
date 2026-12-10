# Student & Course Management System — Backend Task

An asynchronous REST API and multi-schema PostgreSQL backend for managing students and their associated courses, built with **FastAPI**, **PostgreSQL (`asyncpg`)**, **dedicated SQL schemas (`auth`, `academic`, `audit`)**, **PL/pgSQL stored procedures, views & triggers**, **ACID transactions**, **stateless JWT Role-Based Access Control**, and an **Academic Registry frontend**.

---

## Highlights & Architectural Design

| Area | Implementation |
| --- | --- |
| **PostgreSQL Schema Isolation** | Domain-separated schemas in [`sql/01_schema.sql`](sql/01_schema.sql): `auth` (`users`), `academic` (`courses`, `students`, views, triggers, stored procedures), and `audit` (`student_course_audit`) |
| **Stateless JWT RBAC (Zero DB Lookups)** | Signed JWT embeds `sub` (user ID), `role` (`admin` / `student`), `email`, and `student_id`. `get_current_user` and `require_roles` authorize every request directly from verified token claims with **zero per-request database queries** |
| **Reporting Views & Triggers** | `academic.v_student_enrollments`, `academic.v_course_summary`, and `academic.fn_set_updated_at()` triggers keep read projections clean and timestamps consistent |
| **PL/pgSQL Stored Procedures** | `academic.sp_register_student`, `academic.sp_update_student` (`FOR UPDATE` row locking), and `academic.sp_delete_student` in [`sql/02_stored_procedures.sql`](sql/02_stored_procedures.sql) |
| **ACID Transaction Management** | Explicit `asyncpg` transactions (`async with db.transaction():`) guarantee full rollback across schemas (`auth.users`, `academic.students`, `audit.student_course_audit`) on any validation or constraint error |
| **Delete Policies (`restrict` & `cascade`)** | `DELETE /api/students/{student_id}?mode=restrict\|cascade` blocks deletion (`409`) when enrolled under `restrict`, or audits detachment and cleans up the student + linked `auth.users` account atomically under `cascade` |
| **Layered File Separation** | Clean separation across `core/`, `db/`, `deps/`, `schemas/`, `repositories/`, `services/`, and `routers/` |
| **Bonus Frontend & API Docs** | Interactive Swagger UI (`/docs`), Postman Collection (`docs/postman_collection.json`), and Academic Registry UI (`/`) |

---

## Project Structure

```text
.
├── app/
│   ├── main.py                 # FastAPI app factory, lifespan asyncpg pool, UI mount
│   ├── core/
│   │   ├── config.py           # Pydantic-settings environment configuration
│   │   ├── exceptions.py       # Domain exceptions + asyncpg Postgres error mapper
│   │   ├── roles.py            # Role enum (admin, student)
│   │   └── security.py         # PBKDF2-HMAC-SHA256 hashing & stateless HS256 JWT claims
│   ├── db/
│   │   ├── pool.py             # Asyncpg connection pool & atomic transaction context manager
│   │   ├── initializer.py      # Idempotent multi-schema DDL & stored procedure loader
│   │   └── seed.py             # Demo courses, admin, and student seed data
│   ├── deps/
│   │   ├── auth.py             # Stateless JWT get_current_user & require_roles/require_admin
│   │   └── db.py               # FastAPI DB pool & settings dependency injectors
│   ├── schemas/                # Separated Pydantic v2 request/response contracts
│   │   ├── auth.py
│   │   ├── course.py
│   │   ├── student.py
│   │   └── audit.py
│   ├── repositories/           # Parameterized asyncpg SQL, views & stored-procedure calls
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
│   ├── 01_schema.sql           # Multi-schema DDL (auth, academic, audit), views, triggers, indexes
│   ├── 02_stored_procedures.sql# Schema-qualified PL/pgSQL stored procedures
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

## Multi-Schema Database Design & Stored Procedures

### Schema Layout

- **`auth` schema** — `auth.users` stores salted PBKDF2 password hashes and RBAC roles (`admin`, `student`), isolated from academic records.
- **`academic` schema** — `academic.courses`, `academic.students` (FK to `academic.courses` with `ON DELETE RESTRICT`, optional FK to `auth.users` with `ON DELETE SET NULL`), read views (`academic.v_student_enrollments`, `academic.v_course_summary`), `updated_at` triggers, and PL/pgSQL stored procedures.
- **`audit` schema** — `audit.student_course_audit` records `REGISTER`, `UPDATE`, `COURSE_REASSIGN`, and `DELETE_CASCADE` events inside the same database transaction as the mutation.

### Entity Relationship Diagram

```mermaid
erDiagram
    ACADEMIC_COURSES ||--o{ ACADEMIC_STUDENTS : "enrolls (ON DELETE RESTRICT)"
    AUTH_USERS ||--o| ACADEMIC_STUDENTS : "authenticates (ON DELETE SET NULL)"

    ACADEMIC_COURSES {
        serial course_id PK
        varchar course_name
        varchar course_code UK
        integer course_duration
        varchar duration_unit
        text description
        timestamptz created_at
        timestamptz updated_at
    }

    AUTH_USERS {
        serial user_id PK
        varchar email UK
        varchar password_hash
        varchar role
        timestamptz created_at
    }

    ACADEMIC_STUDENTS {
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

    AUDIT_STUDENT_COURSE_AUDIT {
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

### Stateless JWT RBAC

At login (`POST /api/auth/login`), `auth.users` is queried once to verify credentials and mint a signed HS256 JWT:

```json
{
  "sub": "2",
  "role": "student",
  "email": "aarav.sharma@sciqus.edu",
  "student_id": 1,
  "iat": 1765400000,
  "exp": 1765428800
}
```

Every subsequent authenticated request validates the signature and expiry and constructs `CurrentUser` directly from `sub`, `role`, `email`, and `student_id` in memory — avoiding constant per-request database lookups against `auth.users`.

### PL/pgSQL Stored Procedures ([`sql/02_stored_procedures.sql`](sql/02_stored_procedures.sql))

1. **`academic.sp_register_student(...)`** — Validates `p_course_id` in `academic.courses`, inserts into `academic.students`, and writes a `REGISTER` entry to `audit.student_course_audit`. Paired with optional `auth.users` creation in one `asyncpg` transaction so failed course validation rolls back cleanly.
2. **`academic.sp_update_student(...)`** — Locks the target row with `SELECT ... FOR UPDATE`, validates any new `course_id`, updates fields, and logs `COURSE_REASSIGN` or `UPDATE` in `audit.student_course_audit`.
3. **`academic.sp_delete_student(p_student_id, p_mode, p_actor)`**:
   - `mode = 'restrict'`: raises `RESTRICTED_DELETION` (HTTP `409 Conflict`) if the student is currently associated with a course (`course_id IS NOT NULL`).
   - `mode = 'cascade'`: logs detachment in `audit.student_course_audit`, deletes the student from `academic.students`, and removes any linked student login from `auth.users` atomically.

Manual SQL execution (optional — auto-loaded on startup when `AUTO_INIT_SCHEMA=true`):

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

```bash
createdb student_course_db
cp .env.example .env
# Update DATABASE_URL in .env for your PostgreSQL credentials
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

---

## Demo Credentials (RBAC)

| Role | Email | Password | Permissions |
| --- | --- | --- | --- |
| **Admin** | `admin@sciqus.edu` | `Admin@123` | Full CRUD on courses & students, course rosters, restrict/cascade delete, audit logs |
| **Student** | `aarav.sharma@sciqus.edu` | `Student@123` | Stateless read-only access to own student record & enrolled course (`GET /api/students/me`); `403 Forbidden` on other students or admin operations |

---

## API Reference

| Method | Endpoint | Access | Description |
| --- | --- | --- | --- |
| `GET` | `/health` | Public | API, schema layout (`auth`, `academic`, `audit`), and `asyncpg` health |
| `POST` | `/api/auth/login` | Public | Authenticate and mint stateless JWT (`sub`, `role`, `email`, `student_id`) |
| `GET` | `/api/auth/me` | Authenticated | Return current user profile directly from verified JWT claims |
| `GET` | `/api/courses` | Authenticated | List courses with `enrolled_students` via `academic.v_course_summary` |
| `POST` | `/api/courses` | Admin | Create a new course in `academic.courses` |
| `GET` | `/api/courses/{course_id}` | Authenticated | Retrieve single course details |
| `PUT` | `/api/courses/{course_id}` | Admin | Update course fields (trigger refreshes `updated_at`) |
| `DELETE` | `/api/courses/{course_id}` | Admin | Delete course (blocked by FK if students are enrolled) |
| `GET` | `/api/courses/{course_id}/students` | Admin | Retrieve all students enrolled in a specific course |
| `POST` | `/api/students` | Admin | Register student with validated course via `academic.sp_register_student` |
| `GET` | `/api/students` | Admin / Student | List students via `academic.v_student_enrollments` (Student sees self only) |
| `GET` | `/api/students/me` | Authenticated | Logged-in student's own profile & course details |
| `GET` | `/api/students/{student_id}` | Admin / Self | Retrieve single student (Student receives `403` for other IDs via JWT `student_id`) |
| `PUT` | `/api/students/{student_id}` | Admin | Update student & reassign/unassign course via `academic.sp_update_student` |
| `DELETE` | `/api/students/{student_id}?mode=restrict\|cascade` | Admin | Delete student with `restrict` or `cascade` policy via `academic.sp_delete_student` |
| `GET` | `/api/audit-logs` | Admin | View transactional history in `audit.student_course_audit` |

---

## Running Automated Tests

```bash
TEST_DATABASE_URL="postgresql://user:pass@localhost:5432/student_course_test" pytest -v
```

```text
tests/test_api.py::test_health_and_postgres_schemas PASSED                      [ 20%]
tests/test_api.py::test_stateless_jwt_claims_and_rbac_without_db_lookup PASSED  [ 40%]
tests/test_api.py::test_course_crud_and_constraints PASSED                      [ 60%]
tests/test_api.py::test_student_registration_and_transaction_rollback PASSED    [ 80%]
tests/test_api.py::test_student_update_reassignment_and_delete_policies PASSED  [100%]
============================== 5 passed in 1.51s ===============================
```

---

## Output Demonstration

### Interactive Swagger UI (`/docs`)
![Swagger UI](docs/screenshots/swagger_ui.png)

### Academic Registry — Administrator Workspace
![Admin Workspace](docs/screenshots/frontend_admin.png)

### Student Deletion Policies (`restrict` vs `cascade`)
![Delete Policies](docs/screenshots/frontend_delete_policy.png)

### Academic Registry — Student Role (Read-Only Scoped View & Stateless JWT Claims)
![Student Read-Only View](docs/screenshots/frontend_student.png)

---

## Performance & Concurrency Load Testing

Reproducible async benchmark (`python scripts/benchmark.py`) executed against a live 4-worker Uvicorn (`uvloop`) + PostgreSQL 16 (`asyncpg`) deployment (**2,160 total HTTP requests**, **0.00% error rate**, **0 deadlocks**):

| Scenario | Endpoint | Concurrency | Throughput | p50 | p95 | Errors |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Stateless JWT RBAC (Zero DB)** | `GET /api/auth/me` | 40 | **532.3 RPS** | 49.61 ms | 218.65 ms | 0 |
| **Student Scoped Profile Read** | `GET /api/students/me` | 40 | **498.6 RPS** | 58.30 ms | 209.10 ms | 0 |
| **Course Catalog Aggregation** | `GET /api/courses` | 40 | **483.1 RPS** | 55.09 ms | 232.15 ms | 0 |
| **Joined Student Enrollments** | `GET /api/students` | 40 | **468.4 RPS** | 57.90 ms | 205.37 ms | 0 |
| **ACID Stored-Proc Write Cycle (3 TX)** | `POST -> PUT -> DELETE` | 20 | **369.6 write RPS** | 134.22 ms | 291.55 ms | 0 |

PostgreSQL `EXPLAIN ANALYZE` execution times: `auth.users` email lookup **0.018 ms**, `academic.v_student_enrollments` course filter **0.081 ms**, `academic.v_course_summary` aggregation **0.187 ms**.

> **Complete Combined Submission PDF (Backend + AI Task 1 + AI Task 2 + Executed Notebooks):** [`docs/Sciqus_Complete_Tasks_Submission.pdf`](docs/Sciqus_Complete_Tasks_Submission.pdf)
>
> - Backend-only Output Demonstration PDF: [`docs/Backend_Task_Output_Demonstration.pdf`](docs/Backend_Task_Output_Demonstration.pdf)
> - AI Task 1 & AI Task 2 Notebooks & PDFs: [`ai_tasks/task1/`](ai_tasks/task1/) and [`ai_tasks/task2/`](ai_tasks/task2/) (also mirrored in [`Pras2005/sciqus-ai-ml-tasks`](https://github.com/Pras2005/sciqus-ai-ml-tasks))
> - Raw Load Benchmark Metrics: [`docs/benchmark_results.json`](docs/benchmark_results.json)
> - Importable Postman Collection: [`docs/postman_collection.json`](docs/postman_collection.json)

---

## Included AI / ML Tasks ([`ai_tasks/`](ai_tasks/))

- **AI Task 1 — Machine Failure Prediction ([`ai_tasks/task1/`](ai_tasks/task1/)):** Simple, explainable scikit-learn pipeline (`Dummy` → `LogisticRegression` → `DecisionTree` → `RandomForest`) with target-leakage removal (`Failure Type` dropped), two physics features (`Temp_diff`, `Power`), 5-fold stratified CV, and threshold tuning. Includes [`AI_Task_1_Predictive_Maintenance.ipynb`](ai_tasks/task1/AI_Task_1_Predictive_Maintenance.ipynb), [`AI_Task_1_Report.pdf`](ai_tasks/task1/AI_Task_1_Report.pdf), and [`AI_Task_1_Notebook.pdf`](ai_tasks/task1/AI_Task_1_Notebook.pdf).
- **AI Task 2 — ML Evaluation Review & Fix ([`ai_tasks/task2/`](ai_tasks/task2/)):** Diagnostic audit exposing direct target leakage (`feature_4 = y`), 98/2 class imbalance, and pure-noise remaining features, with stratified CV and imbalance-aware metrics. Includes [`AI_Task_2_Evaluation_Improved.ipynb`](ai_tasks/task2/AI_Task_2_Evaluation_Improved.ipynb), [`AI_Task_2_Evaluation_Report.pdf`](ai_tasks/task2/AI_Task_2_Evaluation_Report.pdf), and [`AI_Task_2_Notebook.pdf`](ai_tasks/task2/AI_Task_2_Notebook.pdf).
