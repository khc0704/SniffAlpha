"""FastAPI application factory."""

from __future__ import annotations

import asyncio
import importlib
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request

from . import __version__
from .adapters.http import close_client
from .config import get_settings
from .db import SessionLocal
from .errors import error_response, install_error_handlers
from .migrate import upgrade_db
from .security import CSRF_HEADER, CSRF_VALUE, SESSION_COOKIE, SESSION_TTL
from .services.users import bootstrap_admin

UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    upgrade_db()
    with SessionLocal() as db:
        bootstrap_admin(db, settings.bootstrap_admin_password)
    from .services.reports import recover_interrupted_reports

    recover_interrupted_reports()
    sync_task: asyncio.Task | None = None
    if settings.auto_sync_instruments:
        from .services.instruments import sync_if_empty

        sync_task = asyncio.create_task(sync_if_empty())
    app.state.sync_task = sync_task
    try:
        yield
    finally:
        if sync_task is not None and not sync_task.done():
            sync_task.cancel()
        await close_client()


def create_app() -> FastAPI:
    app = FastAPI(title="SniffAlpha API", version=__version__, lifespan=lifespan)
    install_error_handlers(app)

    @app.middleware("http")
    async def csrf_and_session_cookie(request: Request, call_next):
        if request.method in UNSAFE_METHODS and request.url.path.startswith("/api"):
            if request.headers.get(CSRF_HEADER) != CSRF_VALUE:
                return error_response(403, "csrf_failed", "缺少 X-Requested-With 標頭（CSRF 防護）")
        response = await call_next(request)
        settings = get_settings()
        token = getattr(request.state, "refresh_session_token", None)
        if token:
            response.set_cookie(
                SESSION_COOKIE,
                token,
                max_age=int(SESSION_TTL.total_seconds()),
                httponly=True,
                samesite="lax",
                secure=settings.is_prod,
                path="/",
            )
        elif getattr(request.state, "clear_session_cookie", False):
            response.delete_cookie(
                SESSION_COOKIE, path="/", httponly=True, samesite="lax", secure=settings.is_prod
            )
        return response

    from .routers import (
        admin,
        auth,
        instruments,
        llm,
        market,
        portfolio,
        reports,
        scoreboard,
        snapshots,
        system,
        watchlist,
    )

    routers = [system, auth, admin, instruments, watchlist, market, snapshots, portfolio, llm, reports, scoreboard]
    for r in routers:
        app.include_router(r.router)
    try:
        decisions = importlib.import_module(f"{__package__}.routers.decisions")
    except ModuleNotFoundError as exc:
        if exc.name != f"{__package__}.routers.decisions":
            raise
        logging.getLogger("sniffalpha").warning("routers.decisions not available yet")
    else:
        app.include_router(decisions.router)
    return app


app = create_app()
