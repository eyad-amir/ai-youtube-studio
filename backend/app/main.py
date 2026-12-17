"""AI YouTube Studio — FastAPI Main Application Entrypoint."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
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

app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])


@app.middleware("http")
async def protect_local_studio(request: Request, call_next):
    origin = request.headers.get("origin")
    allowed = {f"http://{host}:{port}" for host in ("localhost", "127.0.0.1")
               for port in (settings.port, 5173)}
    if (origin and origin not in allowed) or (
        request.method not in ("GET", "HEAD", "OPTIONS")
        and request.headers.get("sec-fetch-site") == "cross-site"
    ):
        return JSONResponse({"detail": "Local studio requests only"}, status_code=403)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = "object-src 'none'; script-src 'self'; base-uri 'none'"
    return response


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
            raise HTTPException(404, "Not found")
        candidate = (FRONTEND_DIST / full_path).resolve()
        if full_path and candidate.is_relative_to(FRONTEND_DIST.resolve()) and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_DIST / "index.html"))
