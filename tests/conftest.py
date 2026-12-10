from __future__ import annotations

import os
from collections.abc import AsyncIterator

import asyncpg
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.main import create_app

TEST_DB_URL = os.getenv(
    "TEST_DATABASE_URL",
    os.getenv("DATABASE_URL", "postgresql://admin@127.0.0.1:5439/student_course_test"),
)


@pytest_asyncio.fixture(scope="function")
async def client() -> AsyncIterator[AsyncClient]:
    # Clean database before each test for deterministic isolation
    conn = await asyncpg.connect(TEST_DB_URL)
    try:
        await conn.execute(
            """
            DROP TABLE IF EXISTS student_course_audit CASCADE;
            DROP TABLE IF EXISTS students CASCADE;
            DROP TABLE IF EXISTS users CASCADE;
            DROP TABLE IF EXISTS courses CASCADE;
            """
        )
    finally:
        await conn.close()

    settings = Settings(
        database_url=TEST_DB_URL,
        jwt_secret="test-jwt-secret-key-for-sciqus-suite-2026",
        auto_init_schema=True,
        seed_demo_data=True,
    )
    app = create_app(settings)

    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
            yield ac


async def auth_header(client: AsyncClient, email: str, password: str) -> dict[str, str]:
    resp = await client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
