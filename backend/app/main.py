"""
XeroxGo FastAPI Backend Entrypoint
Orchestrates offline local server, SQLite WAL database,
CUPS HP Smart Tank 585 printing worker, and automatic privacy cleanup.
"""

import os
import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.core.config import settings
from app.core.database import init_db
from app.api.endpoints import router as api_router
from app.workers.print_worker import print_worker
from app.workers.cleanup_worker import cleanup_worker

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("xeroxgo")

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initializing XeroxGo server on Raspberry Pi...")
    # 1. Initialize SQLite Database & Seeds
    await init_db()
    # 2. Start Automatic Print Queue Worker
    print_worker.start()
    # 3. Start Automatic Privacy Cleanup Worker
    cleanup_worker.start()
    logger.info("XeroxGo system ready. Tagline: Scan. Customize. Print. Collect.")
    yield
    # Shutdown
    logger.info("Stopping XeroxGo services...")
    print_worker.stop()
    cleanup_worker.stop()

app = FastAPI(
    title=settings.PROJECT_NAME,
    description="XeroxGo — Fully Offline Self-Service Printing System for HP Smart Tank 585",
    version=settings.VERSION,
    lifespan=lifespan,
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url=None
)

# CORS Middleware (Local Network Router, Localhost, & Tunnels)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS or ["*"],
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1|192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+|172\.(1[6-9]|2\d|3[01])\.\d+\.\d+)(:\d+)?$|^https://[a-z0-9-]+\.(loca\.lt|trycloudflare\.com|onrender\.com)$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Security Headers (Section 22 Network Security)
@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response: Response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=()"
    return response

# Captive Portal Mobile Auto-Detection & Redirection (Android, iOS, Windows)
@app.get("/generate_204")
@app.get("/gen_204")
@app.get("/hotspot-detect.html")
@app.get("/ncsi.txt")
@app.get("/connecttest.txt")
async def captive_portal_redirect(request: Request):
    """
    Redirects connecting Android, iPhone and Windows mobile devices straight to XeroxGo printing homepage.
    """
    host = request.headers.get("host") or f"{settings.SERVER_IP}:{settings.SERVER_PORT}"
    from fastapi.responses import RedirectResponse
    return RedirectResponse(url=f"http://{host}/", status_code=302)

# Mount API Router under /api
app.include_router(api_router, prefix=settings.API_PREFIX)

# Static Frontend Distribution (React SPA)
dist_dir = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"

if dist_dir.exists():
    assets_dir = dist_dir / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(request: Request, full_path: str):
        if full_path.startswith("api"):
            return Response(status_code=404, content="API route not found")
        target_file = dist_dir / full_path
        if target_file.is_file():
            return FileResponse(target_file)
        return FileResponse(dist_dir / "index.html")
else:
    @app.get("/")
    async def root():
        return {
            "system": settings.PROJECT_NAME,
            "tagline": settings.PROJECT_TAGLINE,
            "version": settings.VERSION,
            "status": "online",
            "printer": settings.PRINTER_MODEL,
            "mode": "offline-self-service"
        }
