from __future__ import annotations

import os
from collections.abc import AsyncIterator

import asyncpg
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.main import create_app

TEST_DB_URL = os.getenv(
    "TEST_DATABASE_URL",
    os.getenv("DATABASE_URL", "postgresql://admin@127.0.0.1:5439/student_course_test"),
)
TEST_JWT_SECRET = "test-jwt-secret-key-for-sciqus-suite-2026"


@pytest_asyncio.fixture(scope="function")
async def client() -> AsyncIterator[AsyncClient]:
    conn = await asyncpg.connect(TEST_DB_URL)
    try:
        await conn.execute(
            """
            DROP SCHEMA IF EXISTS audit CASCADE;
            DROP SCHEMA IF EXISTS academic CASCADE;
            DROP SCHEMA IF EXISTS auth CASCADE;
            """
        )
    finally:
        await conn.close()

    settings = Settings(
        database_url=TEST_DB_URL,
        jwt_secret=TEST_JWT_SECRET,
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
