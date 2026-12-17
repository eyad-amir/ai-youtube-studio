"""AI YouTube Studio — FastAPI Main Application Entrypoint."""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api import routes_automation, routes_channel, routes_strategy, routes_studio, routes_system
from app.config import BASE_DIR, settings
from app.database import db
from app.migrations.runner import run_migrations


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.ensure_dirs()
    run_migrations(db)
    routes_automation.automation_service.initialize(start_worker=True)
    yield
    routes_automation.automation_service.shutdown()


app = FastAPI(
    title="AI YouTube Studio",
    description="Local-first, zero-cost autonomous YouTube management & video production operating system.",
    version="1.0.0",
    lifespan=lifespan,
)

# Allow local Vite dev server during development while staying localhost-only
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        f"http://127.0.0.1:{settings.port}",
        f"http://localhost:{settings.port}",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(routes_system.router)
app.include_router(routes_channel.router)
app.include_router(routes_strategy.router)
app.include_router(routes_studio.router)
app.include_router(routes_automation.router)

# Serve compiled React frontend when present
FRONTEND_DIST = BASE_DIR / "frontend" / "dist"
if FRONTEND_DIST.exists() and (FRONTEND_DIST / "index.html").exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            return {"detail": "Not found"}
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.exists() and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_DIST / "index.html"))
