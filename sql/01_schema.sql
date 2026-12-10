-- ============================================================================
-- Student & Course Management System - Database Schema (PostgreSQL)
-- ============================================================================
-- Defines normalized tables, primary/foreign keys, check constraints,
-- audit logging, and query-optimizing indexes.
-- ============================================================================

-- 1. Courses Table
CREATE TABLE IF NOT EXISTS courses (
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

-- 2. Users Table (Authentication & Role-Based Access Control)
CREATE TABLE IF NOT EXISTS users (
    user_id         SERIAL PRIMARY KEY,
    email           VARCHAR(255) NOT NULL UNIQUE,
    password_hash   VARCHAR(255) NOT NULL,
    role            VARCHAR(16)  NOT NULL CHECK (role IN ('admin', 'student')),
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 3. Students Table (Enhanced with Foreign Key to Courses)
CREATE TABLE IF NOT EXISTS students (
    student_id      SERIAL PRIMARY KEY,
    user_id         INTEGER      UNIQUE REFERENCES users(user_id) ON DELETE SET NULL,
    first_name      VARCHAR(100) NOT NULL,
    last_name       VARCHAR(100) NOT NULL,
    email           VARCHAR(255) NOT NULL UNIQUE,
    phone           VARCHAR(24)  DEFAULT '',
    enrollment_date DATE         NOT NULL DEFAULT CURRENT_DATE,
    status          VARCHAR(20)  NOT NULL DEFAULT 'active'
                    CHECK (status IN ('active', 'inactive', 'graduated')),
    course_id       INTEGER      REFERENCES courses(course_id) ON DELETE RESTRICT,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMPTZ  NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 4. Transactional Audit Log (Tracks registrations, course reassignments, deletions)
CREATE TABLE IF NOT EXISTS student_course_audit (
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

-- 5. Indexes for Optimized SQL Queries
CREATE INDEX IF NOT EXISTS idx_students_course_id ON students(course_id);
CREATE INDEX IF NOT EXISTS idx_students_status    ON students(status);
CREATE INDEX IF NOT EXISTS idx_students_user_id   ON students(user_id);
CREATE INDEX IF NOT EXISTS idx_courses_code       ON courses(course_code);
CREATE INDEX IF NOT EXISTS idx_audit_student_id   ON student_course_audit(student_id);
