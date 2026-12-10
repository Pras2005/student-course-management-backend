#!/usr/bin/env python3
"""Async performance & concurrency benchmark for Sciqus Student & Course API.

Measures throughput (RPS), latency percentiles (p50, p95, p99), and error rate
across stateless JWT RBAC, asyncpg pooled reads, and PL/pgSQL ACID writes,
plus PostgreSQL EXPLAIN ANALYZE execution timings.
"""

from __future__ import annotations

import asyncio
import json
import os
import statistics
import time
from dataclasses import asdict, dataclass
from typing import Any, Awaitable, Callable

import asyncpg
import httpx

BASE_URL = os.getenv("BENCH_BASE_URL", "http://127.0.0.1:8099")
DB_URL = os.getenv("DATABASE_URL", "postgresql://admin@127.0.0.1:5439/student_course_db")


@dataclass
class BenchResult:
    scenario: str
    endpoint: str
    total_requests: int
    concurrency: int
    succeeded: int
    failed: int
    duration_sec: float
    rps: float
    avg_ms: float
    p50_ms: float
    p95_ms: float
    p99_ms: float


def percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, int(round((pct / 100.0) * (len(sorted_vals) - 1)))))
    return sorted_vals[idx]


async def run_scenario(
    *,
    scenario: str,
    endpoint: str,
    total_requests: int,
    concurrency: int,
    task_fn: Callable[[int], Awaitable[bool]],
) -> BenchResult:
    sem = asyncio.Semaphore(concurrency)
    latencies: list[float] = []
    succeeded = 0
    failed = 0

    async def worker(idx: int) -> None:
        nonlocal succeeded, failed
        async with sem:
            t0 = time.perf_counter()
            ok = await task_fn(idx)
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            latencies.append(elapsed_ms)
            if ok:
                succeeded += 1
            else:
                failed += 1

    start = time.perf_counter()
    await asyncio.gather(*(worker(i) for i in range(total_requests)))
    duration = time.perf_counter() - start
    latencies.sort()

    return BenchResult(
        scenario=scenario,
        endpoint=endpoint,
        total_requests=total_requests,
        concurrency=concurrency,
        succeeded=succeeded,
        failed=failed,
        duration_sec=round(duration, 3),
        rps=round(total_requests / duration, 1),
        avg_ms=round(statistics.mean(latencies), 2),
        p50_ms=round(percentile(latencies, 50), 2),
        p95_ms=round(percentile(latencies, 95), 2),
        p99_ms=round(percentile(latencies, 99), 2),
    )


async def collect_explain_timings() -> list[dict[str, Any]]:
    conn = await asyncpg.connect(DB_URL)
    queries = [
        (
            "Student enrollments view (course_id filter)",
            "SELECT * FROM academic.v_student_enrollments WHERE course_id = 1",
        ),
        (
            "Course summary aggregation view",
            "SELECT * FROM academic.v_course_summary ORDER BY course_id",
        ),
        (
            "Auth login email lookup (expression index)",
            "SELECT user_id, role FROM auth.users WHERE LOWER(email) = LOWER('admin@sciqus.edu')",
        ),
    ]
    plans: list[dict[str, Any]] = []
    try:
        for label, sql in queries:
            rows = await conn.fetch(f"EXPLAIN (ANALYZE, FORMAT JSON) {sql}")
            plan_json = json.loads(rows[0][0])[0]
            plans.append(
                {
                    "label": label,
                    "planning_ms": round(plan_json.get("Planning Time", 0.0), 3),
                    "execution_ms": round(plan_json.get("Execution Time", 0.0), 3),
                }
            )
    finally:
        await conn.close()
    return plans


async def main() -> None:
    limits = httpx.Limits(max_connections=100, max_keepalive_connections=50)
    async with httpx.AsyncClient(base_url=BASE_URL, limits=limits, timeout=20.0) as client:
        # Login once to obtain stateless JWTs
        admin_res = await client.post(
            "/api/auth/login",
            json={"email": "admin@sciqus.edu", "password": "Admin@123"},
        )
        admin_res.raise_for_status()
        admin_headers = {"Authorization": f"Bearer {admin_res.json()['access_token']}"}

        student_res = await client.post(
            "/api/auth/login",
            json={"email": "aarav.sharma@sciqus.edu", "password": "Student@123"},
        )
        student_res.raise_for_status()
        student_headers = {"Authorization": f"Bearer {student_res.json()['access_token']}"}

        # Warmup
        for _ in range(15):
            await client.get("/api/courses", headers=admin_headers)

        results: list[BenchResult] = []

        # 1. Stateless JWT RBAC verification (zero DB round-trips)
        results.append(
            await run_scenario(
                scenario="Stateless JWT RBAC (Zero DB)",
                endpoint="GET /api/auth/me",
                total_requests=600,
                concurrency=40,
                task_fn=lambda _i: _check_get(client, "/api/auth/me", admin_headers),
            )
        )

        # 2. Course summary view reads (asyncpg connection pool)
        results.append(
            await run_scenario(
                scenario="Course Catalog Aggregation",
                endpoint="GET /api/courses",
                total_requests=400,
                concurrency=40,
                task_fn=lambda _i: _check_get(client, "/api/courses", admin_headers),
            )
        )

        # 3. Joined student + course reads (academic.v_student_enrollments)
        results.append(
            await run_scenario(
                scenario="Joined Student Enrollments",
                endpoint="GET /api/students",
                total_requests=400,
                concurrency=40,
                task_fn=lambda _i: _check_get(client, "/api/students", admin_headers),
            )
        )

        # 4. Student-role scoped profile lookup (stateless JWT student_id -> PK read)
        results.append(
            await run_scenario(
                scenario="Student Scoped Profile Read",
                endpoint="GET /api/students/me",
                total_requests=400,
                concurrency=40,
                task_fn=lambda _i: _check_get(client, "/api/students/me", student_headers),
            )
        )

        # 5. Concurrent ACID stored-procedure lifecycle (sp_register -> sp_update -> sp_delete cascade)
        async def tx_lifecycle(i: int) -> bool:
            email = f"bench.user.{i}@sciqus.edu"
            r1 = await client.post(
                "/api/students",
                headers=admin_headers,
                json={
                    "first_name": "Bench",
                    "last_name": f"User{i}",
                    "email": email,
                    "course_id": 1,
                    "status": "active",
                },
            )
            if r1.status_code != 201:
                return False
            sid = r1.json()["student_id"]
            r2 = await client.put(
                f"/api/students/{sid}",
                headers=admin_headers,
                json={"course_id": 2},
            )
            if r2.status_code != 200:
                return False
            r3 = await client.delete(
                f"/api/students/{sid}?mode=cascade",
                headers=admin_headers,
            )
            return r3.status_code == 200

        results.append(
            await run_scenario(
                scenario="ACID Stored-Proc Write Cycle (3 TX)",
                endpoint="POST -> PUT -> DELETE /api/students",
                total_requests=120,
                concurrency=20,
                task_fn=tx_lifecycle,
            )
        )

    explains = await collect_explain_timings()

    summary = {
        "total_http_requests": sum(r.total_requests for r in results[:-1]) + results[-1].total_requests * 3,
        "error_rate_pct": round(
            100.0 * sum(r.failed for r in results) / max(1, sum(r.total_requests for r in results)),
            2,
        ),
        "scenarios": [asdict(r) for r in results],
        "explain_analyze": explains,
    }
    print(json.dumps(summary, indent=2))


async def _check_get(client: httpx.AsyncClient, path: str, headers: dict[str, str]) -> bool:
    resp = await client.get(path, headers=headers)
    return resp.status_code == 200


if __name__ == "__main__":
    asyncio.run(main())
