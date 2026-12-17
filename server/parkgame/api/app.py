"""FastAPI application factory."""
from __future__ import annotations

import logging
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from ..config import Settings
from ..db import Base, make_engine, make_sessionmaker
from ..errors import GameError
from ..hub import Hub
from . import routes_auth, routes_games, routes_me, routes_test, ws

log = logging.getLogger("parkgame.app")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    engine = make_engine(settings.database_url)
    Base.metadata.create_all(engine)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        import asyncio

        app.state.hub.loop = asyncio.get_running_loop()
        stop = threading.Event()
        thread = None
        if settings.embedded_worker:
            from ..worker import run_forever

            thread = threading.Thread(target=run_forever, name="parkgame-worker", daemon=True,
                                      args=(app.state.sessionmaker, settings, app.state.hub, stop))
            thread.start()
        yield
        stop.set()
        if thread:
            thread.join(timeout=5)

    app = FastAPI(title="Parkgame API", version="1.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.engine = engine
    app.state.sessionmaker = make_sessionmaker(engine)
    app.state.hub = Hub()

    @app.exception_handler(GameError)
    async def _game_error(_req: Request, exc: GameError) -> JSONResponse:
        return JSONResponse(status_code=exc.status, content={"detail": exc.detail()})

    @app.exception_handler(RequestValidationError)
    async def _validation(_req: Request, exc: RequestValidationError) -> JSONResponse:
        first = exc.errors()[0] if exc.errors() else {}
        where = ".".join(str(p) for p in first.get("loc", ()) if p != "body")
        return JSONResponse(status_code=422, content={"detail": {
            "code": "bad_request", "message": f"{where}: {first.get('msg', 'invalid')}".strip(": "),
        }})

    for r in (routes_auth.router, routes_games.router, routes_me.router, ws.router):
        app.include_router(r, prefix="/api")
    if settings.test_mode:
        log.warning("PARKGAME_TEST_MODE is on: /api/test endpoints are enabled")
        app.include_router(routes_test.router, prefix="/api")

    @app.get("/api/health")
    def health() -> dict:
        return {"ok": True, "test_mode": settings.test_mode}

    dist = settings.client_dist
    if dist.is_dir() and (dist / "index.html").is_file():
        if (dist / "assets").is_dir():
            app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        def spa(path: str):
            if path.startswith("api/"):
                return JSONResponse(status_code=404, content={"detail": {"code": "not_found",
                                                                          "message": "Not found"}})
            f = (dist / path).resolve()
            if path and f.is_file() and dist.resolve() in f.parents:
                return FileResponse(f)
            return FileResponse(dist / "index.html")

    return app
