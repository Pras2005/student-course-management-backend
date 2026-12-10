-- ============================================================================
-- Student & Course Management System - Multi-Schema PostgreSQL DDL
-- ============================================================================
-- Logical domain isolation using dedicated PostgreSQL schemas:
--   * auth     : Identity credentials & RBAC roles
--   * academic : Courses, students, relational views, and update triggers
--   * audit    : Append-only transactional audit trail
-- ============================================================================

CREATE SCHEMA IF NOT EXISTS auth;
CREATE SCHEMA IF NOT EXISTS academic;
CREATE SCHEMA IF NOT EXISTS audit;

-- ----------------------------------------------------------------------------
-- Shared trigger function for automatic updated_at timestamps
-- ----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION academic.fn_set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at := CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$;

-- ----------------------------------------------------------------------------
-- 1. auth.users (Authentication & Role-Based Access Control)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS auth.users (
    user_id         SERIAL PRIMARY KEY,
    email           VARCHAR(255) NOT NULL UNIQUE,
    password_hash   VARCHAR(255) NOT NULL,
    role            VARCHAR(16)  NOT NULL CHECK (role IN ('admin', 'student')),
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- ----------------------------------------------------------------------------
-- 2. academic.courses (Course Catalog)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS academic.courses (
    course_id       SERIAL PRIMARY KEY,
    course_name     VARCHAR(150) NOT NULL,
    course_code     VARCHAR(32)  NOT NULL UNIQUE,
    course_duration INTEGER      NOT NULL CHECK (course_duration > 0),
    duration_unit   VARCHAR(16)  NOT NULL DEFAULT 'months'
                    CHECK (duration_unit IN ('weeks', 'months')),
    description     TEXT         DEFAULT '',
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMPTZ  NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TRIGGER IF EXISTS trg_courses_updated_at ON academic.courses;
CREATE TRIGGER trg_courses_updated_at
    BEFORE UPDATE ON academic.courses
    FOR EACH ROW
    EXECUTE FUNCTION academic.fn_set_updated_at();

-- ----------------------------------------------------------------------------
-- 3. academic.students (Enhanced with course_id FK & auth.users link)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS academic.students (
    student_id      SERIAL PRIMARY KEY,
    user_id         INTEGER      UNIQUE REFERENCES auth.users(user_id) ON DELETE SET NULL,
    first_name      VARCHAR(100) NOT NULL,
    last_name       VARCHAR(100) NOT NULL,
    email           VARCHAR(255) NOT NULL UNIQUE,
    phone           VARCHAR(24)  DEFAULT '',
    enrollment_date DATE         NOT NULL DEFAULT CURRENT_DATE,
    status          VARCHAR(20)  NOT NULL DEFAULT 'active'
                    CHECK (status IN ('active', 'inactive', 'graduated')),
    course_id       INTEGER      REFERENCES academic.courses(course_id) ON DELETE RESTRICT,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMPTZ  NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TRIGGER IF EXISTS trg_students_updated_at ON academic.students;
CREATE TRIGGER trg_students_updated_at
    BEFORE UPDATE ON academic.students
    FOR EACH ROW
    EXECUTE FUNCTION academic.fn_set_updated_at();

-- ----------------------------------------------------------------------------
-- 4. audit.student_course_audit (Transactional Audit Trail)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS audit.student_course_audit (
    audit_id        SERIAL PRIMARY KEY,
    student_id      INTEGER,
    student_email   VARCHAR(255) NOT NULL,
    action          VARCHAR(32)  NOT NULL
                    CHECK (action IN ('REGISTER', 'UPDATE', 'COURSE_REASSIGN', 'DELETE_CASCADE')),
    old_course_id   INTEGER,
    new_course_id   INTEGER,
    performed_by    VARCHAR(255) NOT NULL DEFAULT 'system',
    details         TEXT         DEFAULT '',
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- ----------------------------------------------------------------------------
-- 5. Indexes for Optimized SQL Queries
-- ----------------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_students_course_id ON academic.students(course_id);
CREATE INDEX IF NOT EXISTS idx_students_status    ON academic.students(status);
CREATE INDEX IF NOT EXISTS idx_students_user_id   ON academic.students(user_id);
CREATE INDEX IF NOT EXISTS idx_courses_code       ON academic.courses(course_code);
CREATE INDEX IF NOT EXISTS idx_audit_student_id   ON audit.student_course_audit(student_id);
CREATE INDEX IF NOT EXISTS idx_users_lower_email  ON auth.users(LOWER(email));

-- ----------------------------------------------------------------------------
-- 6. Reporting Views (Clean Read Projections)
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW academic.v_student_enrollments AS
SELECT s.student_id,
       s.user_id,
       s.first_name,
       s.last_name,
       s.email,
       COALESCE(s.phone, '')        AS phone,
       s.enrollment_date,
       s.status,
       s.course_id,
       s.created_at,
       s.updated_at,
       c.course_name,
       c.course_code,
       c.course_duration,
       c.duration_unit,
       COALESCE(c.description, '')  AS course_description
  FROM academic.students s
  LEFT JOIN academic.courses c ON c.course_id = s.course_id;

CREATE OR REPLACE VIEW academic.v_course_summary AS
SELECT c.course_id,
       c.course_name,
       c.course_code,
       c.course_duration,
       c.duration_unit,
       COALESCE(c.description, '')  AS description,
       COUNT(s.student_id)::INT     AS enrolled_students,
       c.created_at,
       c.updated_at
  FROM academic.courses c
  LEFT JOIN academic.students s ON s.course_id = c.course_id
 GROUP BY c.course_id;
