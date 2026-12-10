from __future__ import annotations

from fastapi import Request

from app.core.config import Settings
from app.db.pool import DatabasePool


def get_db(request: Request) -> DatabasePool:
    return request.app.state.db


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings
