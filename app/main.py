from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.core.config import PROJECT_ROOT, Settings, get_settings
from app.core.exceptions import register_exception_handlers
from app.db.initializer import initialize_database
from app.db.pool import DatabasePool
from app.db.seed import seed_demo_data
from app.routers import audit, auth, courses, health, students


def create_app(custom_settings: Settings | None = None) -> FastAPI:
    settings = custom_settings or get_settings()

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        db = DatabasePool(settings)
        await db.connect()
        application.state.db = db
        application.state.settings = settings

        if settings.auto_init_schema:
            await initialize_database(db)
        if settings.seed_demo_data:
            await seed_demo_data(db)

        try:
            yield
        finally:
            await db.close()

    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Async REST API for Student & Course Management powered by FastAPI, "
            "PostgreSQL (`asyncpg`), PL/pgSQL stored procedures, ACID transactions, "
            "and JWT Role-Based Access Control (Admin & Student roles)."
        ),
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(application)

    application.include_router(health.router)
    application.include_router(auth.router)
    application.include_router(courses.router)
    application.include_router(students.router)
    application.include_router(audit.router)

    frontend_dir = PROJECT_ROOT / "frontend"
    if frontend_dir.exists():
        application.mount(
            "/assets",
            StaticFiles(directory=frontend_dir),
            name="frontend-assets",
        )

        @application.get("/", include_in_schema=False)
        async def serve_frontend() -> FileResponse:
            return FileResponse(frontend_dir / "index.html")

    return application


app = create_app()
