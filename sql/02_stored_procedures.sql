-- ============================================================================
-- Student & Course Management System - PL/pgSQL Stored Procedures & Functions
-- ============================================================================
-- Implements atomic operations for:
--   1. sp_register_student : Register a new student with validated course FK
--   2. sp_update_student   : Update student details & reassign course safely
--   3. sp_delete_student   : Delete student with 'restrict' or 'cascade' policy
-- ============================================================================

-- 1. Register a new student with course validation & audit trail
CREATE OR REPLACE FUNCTION sp_register_student(
    p_first_name      VARCHAR,
    p_last_name       VARCHAR,
    p_email           VARCHAR,
    p_phone           VARCHAR,
    p_course_id       INTEGER,
    p_enrollment_date DATE    DEFAULT CURRENT_DATE,
    p_status          VARCHAR DEFAULT 'active',
    p_user_id         INTEGER DEFAULT NULL,
    p_actor           VARCHAR DEFAULT 'system'
)
RETURNS INTEGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_course_exists BOOLEAN;
    v_student_id    INTEGER;
BEGIN
    -- Validate that the target course exists before saving
    IF p_course_id IS NOT NULL THEN
        SELECT EXISTS (
            SELECT 1 FROM courses WHERE course_id = p_course_id
        ) INTO v_course_exists;

        IF NOT v_course_exists THEN
            RAISE EXCEPTION 'COURSE_NOT_FOUND: Course ID % does not exist', p_course_id
                USING ERRCODE = 'P0002';
        END IF;
    END IF;

    INSERT INTO students (
        user_id, first_name, last_name, email, phone,
        enrollment_date, status, course_id, created_at, updated_at
    )
    VALUES (
        p_user_id, TRIM(p_first_name), TRIM(p_last_name), LOWER(TRIM(p_email)),
        COALESCE(TRIM(p_phone), ''), COALESCE(p_enrollment_date, CURRENT_DATE),
        COALESCE(p_status, 'active'), p_course_id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
    )
    RETURNING student_id INTO v_student_id;

    INSERT INTO student_course_audit (
        student_id, student_email, action, old_course_id, new_course_id, performed_by, details
    )
    VALUES (
        v_student_id, LOWER(TRIM(p_email)), 'REGISTER', NULL, p_course_id, p_actor,
        format('Registered student with course_id=%s', COALESCE(p_course_id::TEXT, 'NULL'))
    );

    RETURN v_student_id;
END;
$$;


-- 2. Update student details including course reassignment
CREATE OR REPLACE FUNCTION sp_update_student(
    p_student_id      INTEGER,
    p_first_name      VARCHAR DEFAULT NULL,
    p_last_name       VARCHAR DEFAULT NULL,
    p_email           VARCHAR DEFAULT NULL,
    p_phone           VARCHAR DEFAULT NULL,
    p_status          VARCHAR DEFAULT NULL,
    p_course_id       INTEGER DEFAULT NULL,
    p_update_course   BOOLEAN DEFAULT FALSE,
    p_actor           VARCHAR DEFAULT 'system'
)
RETURNS BOOLEAN
LANGUAGE plpgsql
AS $$
DECLARE
    v_old_course_id   INTEGER;
    v_current_email   VARCHAR;
    v_course_exists   BOOLEAN;
    v_target_course   INTEGER;
    v_action          VARCHAR(32);
BEGIN
    -- Lock row for safe concurrent update
    SELECT course_id, email
      INTO v_old_course_id, v_current_email
      FROM students
     WHERE student_id = p_student_id
       FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'STUDENT_NOT_FOUND: Student ID % does not exist', p_student_id
            USING ERRCODE = 'P0002';
    END IF;

    IF p_update_course THEN
        v_target_course := p_course_id;
        IF v_target_course IS NOT NULL THEN
            SELECT EXISTS (
                SELECT 1 FROM courses WHERE course_id = v_target_course
            ) INTO v_course_exists;

            IF NOT v_course_exists THEN
                RAISE EXCEPTION 'COURSE_NOT_FOUND: Course ID % does not exist', v_target_course
                    USING ERRCODE = 'P0002';
            END IF;
        END IF;
    ELSE
        v_target_course := v_old_course_id;
    END IF;

    UPDATE students
       SET first_name = COALESCE(NULLIF(TRIM(p_first_name), ''), first_name),
           last_name  = COALESCE(NULLIF(TRIM(p_last_name), ''), last_name),
           email      = COALESCE(NULLIF(LOWER(TRIM(p_email)), ''), email),
           phone      = COALESCE(p_phone, phone),
           status     = COALESCE(p_status, status),
           course_id  = v_target_course,
           updated_at = CURRENT_TIMESTAMP
     WHERE student_id = p_student_id;

    v_action := CASE
        WHEN v_old_course_id IS DISTINCT FROM v_target_course THEN 'COURSE_REASSIGN'
        ELSE 'UPDATE'
    END;

    INSERT INTO student_course_audit (
        student_id, student_email, action, old_course_id, new_course_id, performed_by, details
    )
    VALUES (
        p_student_id,
        COALESCE(NULLIF(LOWER(TRIM(p_email)), ''), v_current_email),
        v_action,
        v_old_course_id,
        v_target_course,
        p_actor,
        format('Updated student details (course %s -> %s)',
               COALESCE(v_old_course_id::TEXT, 'NULL'),
               COALESCE(v_target_course::TEXT, 'NULL'))
    );

    RETURN TRUE;
END;
$$;


-- 3. Delete student while handling course implications (restrict vs cascade)
CREATE OR REPLACE FUNCTION sp_delete_student(
    p_student_id    INTEGER,
    p_mode          VARCHAR DEFAULT 'restrict',
    p_actor         VARCHAR DEFAULT 'system'
)
RETURNS TABLE(deleted_student_id INTEGER, detached_course_id INTEGER, removed_user_id INTEGER)
LANGUAGE plpgsql
AS $$
DECLARE
    v_course_id     INTEGER;
    v_user_id       INTEGER;
    v_email         VARCHAR;
BEGIN
    SELECT course_id, user_id, email
      INTO v_course_id, v_user_id, v_email
      FROM students
     WHERE student_id = p_student_id
       FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'STUDENT_NOT_FOUND: Student ID % does not exist', p_student_id
            USING ERRCODE = 'P0002';
    END IF;

    IF LOWER(p_mode) = 'restrict' THEN
        IF v_course_id IS NOT NULL THEN
            RAISE EXCEPTION 'RESTRICTED_DELETION: Student ID % is currently enrolled in course ID %. Unassign the course first or delete with mode=cascade.',
                p_student_id, v_course_id
                USING ERRCODE = '23503';
        END IF;
    ELSIF LOWER(p_mode) <> 'cascade' THEN
        RAISE EXCEPTION 'INVALID_DELETE_MODE: Mode must be restrict or cascade, got %', p_mode
            USING ERRCODE = '22023';
    END IF;

    -- Record audit entry before removing the student record
    INSERT INTO student_course_audit (
        student_id, student_email, action, old_course_id, new_course_id, performed_by, details
    )
    VALUES (
        p_student_id, v_email, 'DELETE_CASCADE', v_course_id, NULL, p_actor,
        format('Deleted student (mode=%s, previous course_id=%s)',
               LOWER(p_mode), COALESCE(v_course_id::TEXT, 'NULL'))
    );

    -- Detach course relationship cleanly and remove student
    DELETE FROM students WHERE student_id = p_student_id;

    -- Clean up linked student login account when cascading
    IF LOWER(p_mode) = 'cascade' AND v_user_id IS NOT NULL THEN
        DELETE FROM users WHERE user_id = v_user_id AND role = 'student';
    ELSE
        v_user_id := NULL;
    END IF;

    RETURN QUERY SELECT p_student_id, v_course_id, v_user_id;
END;
$$;
