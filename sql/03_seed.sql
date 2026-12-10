-- ============================================================================
-- Student & Course Management System - Sample Seed Data (academic schema)
-- ============================================================================

INSERT INTO academic.courses (course_name, course_code, course_duration, duration_unit, description)
VALUES
    ('Backend Engineering with SQL & APIs', 'CS-301', 6, 'months', 'Relational modeling, query optimization, REST APIs, and transactional systems.'),
    ('Distributed Systems & Cloud Architecture', 'CS-402', 16, 'weeks', 'Fault-tolerant services, replication, observability, and container orchestration.'),
    ('Applied Data Engineering', 'DS-210', 4, 'months', 'ETL pipelines, analytical warehousing, indexing strategies, and data governance.'),
    ('Full-Stack Web Systems', 'WD-205', 24, 'weeks', 'End-to-end web architecture from PostgreSQL schemas to accessible interfaces.')
ON CONFLICT (course_code) DO NOTHING;
