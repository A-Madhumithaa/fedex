"""NEXORA AI – Unified Multi-Agent Incident Intelligence Platform API."""

from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from database.connection import get_database_dialect
from database.models import init_db
from database.seed import seed_demo_data
from services.llm_service import get_active_llm_provider
from services.websocket_manager import ws_manager

from api.auth import router as auth_router
from api.dashboard import router as dashboard_router
from api.applications import router as applications_router
from api.incidents import router as incidents_router
from api.agents import router as agents_router
from api.root_cause import router as root_cause_router
from api.evidence import router as evidence_router
from api.predictions import router as predictions_router
from api.reports import router as reports_router
from api.chat import router as chat_router
from api.security import router as security_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    await seed_demo_data()
    yield


app = FastAPI(
    title="NEXORA AI API",
    description="Unified Multi-Agent Incident Intelligence & Application Flaw Detection Platform (Strict Read-Only).",
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

for r in (
    auth_router,
    dashboard_router,
    applications_router,
    incidents_router,
    agents_router,
    root_cause_router,
    evidence_router,
    predictions_router,
    reports_router,
    chat_router,
    security_router,
):
    app.include_router(r)


@app.get("/api/health")
def api_health():
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "strict_read_only": settings.STRICT_READ_ONLY,
        "demo_data_enabled": settings.ENABLE_DEMO_DATA,
        "database": get_database_dialect(),
        "llm_provider": get_active_llm_provider(),
    }


@app.websocket("/ws/live")
async def websocket_live(websocket: WebSocket):
    await ws_manager.connect(websocket)
    try:
        await websocket.send_json({"type": "connected", "payload": {"service": "NEXORA AI", "read_only": True}})
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"type": "pong", "payload": {}})
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
    except Exception:
        ws_manager.disconnect(websocket)
