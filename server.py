"""
🛫 Airport AI Monitoring System — Main Server (MongoDB + secure auth)
Run: python server.py
  or: uvicorn server:app --reload --host 0.0.0.0 --port 8000
"""
import asyncio
import logging
import time
from datetime import datetime
from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from pymongo.errors import PyMongoError
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from config.settings import API_HOST, API_PORT, CORS_ORIGINS, ALLOWED_HOSTS, ENVIRONMENT, ZONES
from config.db import connect_db, close_db, get_db

from backend.websocket.manager import ConnectionManager
from backend.api import alerts, queue, tracking, auth, dashboard, reports, audit, health
from backend.api import settings as settings_api
from backend.services import alert_service, queue_service, tracking_service, user_service
from backend.services import audit_service, session_service
from backend.security.rate_limit import limiter

logger = logging.getLogger(__name__)

# ─── WebSocket Manager ────────────────────────────────────
ws_manager = ConnectionManager()
alert_service.set_ws_manager(ws_manager)
queue_service.set_ws_manager(ws_manager)
tracking_service.set_ws_manager(ws_manager)
auth.set_ws_manager(ws_manager)


# ─── Seed zone_status collection ──────────────────────────
async def seed_zones():
    db = get_db()
    for zone_id, info in ZONES.items():
        existing = await db.zone_status.find_one({"zone": zone_id})
        if not existing:
            await db.zone_status.insert_one({
                "zone": zone_id, "zone_type": info["type"].value,
                "current_occupancy": 0, "avg_wait_minutes": 0.0,
                "status": "normal", "updated_at": datetime.utcnow(),
            })
    print(f"✅ {len(ZONES)} zones seeded")


# ─── App Lifecycle ────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    await connect_db()
    await seed_zones()
    await user_service.ensure_indexes()
    await audit_service.ensure_indexes()
    await session_service.ensure_indexes()
    print("🛫 Airport Monitor API running (MongoDB + secure auth)")
    yield
    await close_db()
    print("🛬 Shutting down")


# ─── Create App ───────────────────────────────────────────
app = FastAPI(
    title="Airport AI Monitor",
    description="Real-time airport monitoring with secure auth",
    version="3.0.0",
    lifespan=lifespan,
    # The API reference is for development only
    docs_url=None if ENVIRONMENT == "production" else "/docs",
    redoc_url=None,
    openapi_url=None if ENVIRONMENT == "production" else "/openapi.json",
)

# Rate limiter wiring
app.state.limiter = limiter
app.add_middleware(SlowAPIMiddleware)

@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    return JSONResponse(status_code=429, content={"detail": f"Too many requests. Limit: {exc.detail}"})

@app.exception_handler(PyMongoError)
async def database_error_handler(request: Request, exc: PyMongoError):
    logger.error("Database error on %s %s", request.method, request.url.path, exc_info=exc)
    return JSONResponse(status_code=503, content={"detail": "The database is not available. Please try again in a moment."})

@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response

# HTTP Host header attack protection — only respond to allowed hosts.
# Without this, an attacker can craft a request with a malicious Host header
# (matters when password-reset emails or absolute URLs are built from request.url).
app.add_middleware(TrustedHostMiddleware, allowed_hosts=ALLOWED_HOSTS)

# Tightened CORS — explicit origins only, no wildcard with credentials
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

# ─── Routers ────────────────────────────────────────────
app.include_router(auth.router)
app.include_router(alerts.router)
app.include_router(queue.router)
app.include_router(tracking.router)
app.include_router(dashboard.router)
app.include_router(reports.router)
app.include_router(audit.router)
app.include_router(health.router)
app.include_router(settings_api.router)


# ─── WebSocket ──────────────────────────────────────────
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket, token: str = None):
    """Real-time alert push channel.

    Authentication: requires a valid session JWT, passed as ?token=... query param.
    Browsers cannot set custom headers on WebSocket connections, so the query
    string is the standard way to authenticate WS clients. The token is the same
    JWT issued at /api/auth/login (stored in sessionStorage on the client).

    Connection flow:
      1. Client opens WS with ?token=<jwt>
      2. We decode and validate the token (signature, expiration, type='session')
      3. On success: accept, register, push alerts in real time
      4. On failure: close with 1008 (policy violation) so the client knows
         the connection was rejected for auth reasons (not a network error)
    """
    # Validate token BEFORE accepting the connection
    if not token:
        await websocket.close(code=1008, reason="Missing token")
        return
    session = await session_service.get_session(token)
    if not session:
        await websocket.close(code=1008, reason="Invalid or expired token")
        return

    await ws_manager.connect(websocket, session)
    try:
        # The feed ends when the session does
        async with asyncio.timeout(session["exp"] - time.time()):
            while True:
                await websocket.receive_text()
    except TimeoutError:
        await websocket.close(code=1008, reason="Session expired")
    except WebSocketDisconnect:
        pass
    finally:
        ws_manager.disconnect(websocket)


# ─── Health ─────────────────────────────────────────────
@app.get("/")
def root():
    return {"service": "Airport AI Monitor", "database": "MongoDB", "status": "running"}

@app.get("/health")
async def health():
    try:
        db = get_db()
        await db.command("ping")
        return {"status": "ok", "database": "connected"}
    except Exception:
        logger.exception("Health check could not reach the database")
        return {"status": "error", "database": "unavailable"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("server:app", host=API_HOST, port=API_PORT, reload=ENVIRONMENT != "production")
