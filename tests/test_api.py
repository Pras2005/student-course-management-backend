from __future__ import annotations

import asyncpg
import pytest
from httpx import AsyncClient

from tests.conftest import TEST_DB_URL, auth_header


@pytest.mark.asyncio
async def test_health_endpoint(client: AsyncClient) -> None:
    res = await client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["database_connected"] is True


@pytest.mark.asyncio
async def test_auth_and_rbac_enforcement(client: AsyncClient) -> None:
    # Unauthenticated request blocked
    assert (await client.get("/api/students")).status_code == 401

    # Invalid password blocked
    bad_login = await client.post(
        "/api/auth/login",
        json={"email": "admin@sciqus.edu", "password": "wrongpassword"},
    )
    assert bad_login.status_code == 401

    # Student role login
    student_headers = await auth_header(client, "aarav.sharma@sciqus.edu", "Student@123")
    me = await client.get("/api/students/me", headers=student_headers)
    assert me.status_code == 200
    my_data = me.json()
    assert my_data["email"] == "aarav.sharma@sciqus.edu"
    assert my_data["course"]["course_code"] == "CS-301"

    # Student listing /api/students only returns their own record
    own_list = await client.get("/api/students", headers=student_headers)
    assert own_list.status_code == 200
    assert len(own_list.json()) == 1
    assert own_list.json()[0]["student_id"] == my_data["student_id"]

    # Student cannot inspect another student's profile
    other_id = my_data["student_id"] + 1
    forbidden_view = await client.get(f"/api/students/{other_id}", headers=student_headers)
    assert forbidden_view.status_code == 403

    # Student cannot perform admin write operations or view course rosters
    assert (
        await client.post(
            "/api/courses",
            headers=student_headers,
            json={"course_name": "Unauthorized", "course_code": "NO-101", "course_duration": 4},
        )
    ).status_code == 403
    assert (await client.get("/api/courses/1/students", headers=student_headers)).status_code == 403
    assert (await client.delete(f"/api/students/{my_data['student_id']}", headers=student_headers)).status_code == 403


@pytest.mark.asyncio
async def test_course_crud_and_constraints(client: AsyncClient) -> None:
    admin = await auth_header(client, "admin@sciqus.edu", "Admin@123")

    # Create course
    created = await client.post(
        "/api/courses",
        headers=admin,
        json={
            "course_name": "Database Internals",
            "course_code": "db-501",
            "course_duration": 10,
            "duration_unit": "weeks",
            "description": "Storage engines, MVCC, and query planning.",
        },
    )
    assert created.status_code == 201
    course = created.json()
    assert course["course_code"] == "DB-501"
    assert course["enrolled_students"] == 0

    # Duplicate course_code blocked (409)
    dup = await client.post(
        "/api/courses",
        headers=admin,
        json={"course_name": "Duplicate", "course_code": "DB-501", "course_duration": 5},
    )
    assert dup.status_code == 409
    assert dup.json()["code"] == "DUPLICATE_COURSE_CODE"

    # Retrieve students enrolled in seeded CS-301 course
    courses = (await client.get("/api/courses", headers=admin)).json()
    cs301 = next(c for c in courses if c["course_code"] == "CS-301")
    roster = await client.get(f"/api/courses/{cs301['course_id']}/students", headers=admin)
    assert roster.status_code == 200
    assert len(roster.json()) == 2
    assert all(s["course"]["course_code"] == "CS-301" for s in roster.json())

    # Deleting a course with enrolled students is blocked by FK ON DELETE RESTRICT
    blocked_del = await client.delete(f"/api/courses/{cs301['course_id']}", headers=admin)
    assert blocked_del.status_code == 409

    # Deleting an empty course succeeds
    ok_del = await client.delete(f"/api/courses/{course['course_id']}", headers=admin)
    assert ok_del.status_code == 204


@pytest.mark.asyncio
async def test_student_registration_and_transaction_rollback(client: AsyncClient) -> None:
    admin = await auth_header(client, "admin@sciqus.edu", "Admin@123")

    # Attempt to register student with non-existent course_id + portal_password
    bad_reg = await client.post(
        "/api/students",
        headers=admin,
        json={
            "first_name": "Ghost",
            "last_name": "User",
            "email": "ghost.rollback@sciqus.edu",
            "course_id": 99999,
            "portal_password": "Password@123",
        },
    )
    assert bad_reg.status_code == 404
    assert bad_reg.json()["code"] == "COURSE_NOT_FOUND"

    # Verify ACID rollback: portal user must NOT have been committed to users table
    conn = await asyncpg.connect(TEST_DB_URL)
    try:
        leaked_user = await conn.fetchval(
            "SELECT COUNT(*) FROM users WHERE email = $1",
            "ghost.rollback@sciqus.edu",
        )
        assert leaked_user == 0
    finally:
        await conn.close()

    # Valid student registration with course & portal credentials
    courses = (await client.get("/api/courses", headers=admin)).json()
    target_course = courses[0]
    created = await client.post(
        "/api/students",
        headers=admin,
        json={
            "first_name": "Priya",
            "last_name": "Verma",
            "email": "priya.verma@sciqus.edu",
            "phone": "+91-98201-55555",
            "course_id": target_course["course_id"],
            "portal_password": "Student@123",
        },
    )
    assert created.status_code == 201
    student = created.json()
    assert student["full_name"] == "Priya Verma"
    assert student["course"]["course_id"] == target_course["course_id"]

    # Newly created student can sign in immediately
    priya_headers = await auth_header(client, "priya.verma@sciqus.edu", "Student@123")
    priya_me = await client.get("/api/students/me", headers=priya_headers)
    assert priya_me.status_code == 200
    assert priya_me.json()["student_id"] == student["student_id"]


@pytest.mark.asyncio
async def test_student_update_reassignment_and_delete_policies(client: AsyncClient) -> None:
    admin = await auth_header(client, "admin@sciqus.edu", "Admin@123")
    courses = (await client.get("/api/courses", headers=admin)).json()
    c1, c2 = courses[0], courses[1]

    # Create student assigned to c1
    reg = await client.post(
        "/api/students",
        headers=admin,
        json={
            "first_name": "Siddharth",
            "last_name": "Rao",
            "email": "siddharth.rao@sciqus.edu",
            "course_id": c1["course_id"],
            "portal_password": "Student@123",
        },
    )
    assert reg.status_code == 201
    sid = reg.json()["student_id"]

    # Update details and reassign to c2 via sp_update_student
    upd = await client.put(
        f"/api/students/{sid}",
        headers=admin,
        json={"phone": "+91-99000-11111", "course_id": c2["course_id"]},
    )
    assert upd.status_code == 200
    assert upd.json()["course_id"] == c2["course_id"]
    assert upd.json()["course"]["course_code"] == c2["course_code"]

    # Reassignment to non-existent course fails cleanly
    bad_upd = await client.put(
        f"/api/students/{sid}",
        headers=admin,
        json={"course_id": 88888},
    )
    assert bad_upd.status_code == 404

    # Policy 1: Delete with mode=restrict MUST be blocked while assigned to a course
    restricted = await client.delete(f"/api/students/{sid}?mode=restrict", headers=admin)
    assert restricted.status_code == 409
    assert restricted.json()["code"] == "RESTRICTED_DELETION"

    # Policy 2: Delete with mode=cascade succeeds and cleans up linked portal user
    cascaded = await client.delete(f"/api/students/{sid}?mode=cascade", headers=admin)
    assert cascaded.status_code == 200
    body = cascaded.json()
    assert body["deleted_student_id"] == sid
    assert body["detached_course_id"] == c2["course_id"]
    assert body["removed_user_account"] is True

    # Confirm student and linked portal login are gone
    assert (await client.get(f"/api/students/{sid}", headers=admin)).status_code == 404
    login_after = await client.post(
        "/api/auth/login",
        json={"email": "siddharth.rao@sciqus.edu", "password": "Student@123"},
    )
    assert login_after.status_code == 401

    # Confirm audit log recorded REGISTER, COURSE_REASSIGN, and DELETE_CASCADE
    logs = (await client.get("/api/audit-logs", headers=admin)).json()
    sid_actions = [row["action"] for row in logs if row["student_id"] == sid]
    assert "REGISTER" in sid_actions
    assert "COURSE_REASSIGN" in sid_actions
    assert "DELETE_CASCADE" in sid_actions

    # Also verify mode=restrict SUCCEEDS once a student is unassigned from their course
    reg2 = await client.post(
        "/api/students",
        headers=admin,
        json={
            "first_name": "Neha",
            "last_name": "Joshi",
            "email": "neha.joshi@sciqus.edu",
            "course_id": c1["course_id"],
        },
    )
    sid2 = reg2.json()["student_id"]
    unassigned = await client.put(
        f"/api/students/{sid2}",
        headers=admin,
        json={"unassign_course": True},
    )
    assert unassigned.status_code == 200
    assert unassigned.json()["course_id"] is None

    restrict_ok = await client.delete(f"/api/students/{sid2}?mode=restrict", headers=admin)
    assert restrict_ok.status_code == 200
    assert restrict_ok.json()["deleted_student_id"] == sid2
