"""
GhostTab FastAPI Backend
Receives browsing telemetry, persists to SQLite, runs analytics, returns insights
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import uvicorn

from database import init_db
from routes.sync import router as sync_router
from routes.analytics import router as analytics_router
from routes.insights import router as insights_router
from routes.reports import router as reports_router



@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize database on startup"""
    init_db()
    print("🔥 GhostTab Backend — Database initialized")
    yield
    print("👻 GhostTab Backend — Shutting down")


app = FastAPI(
    title="GhostTab Intelligence API",
    description="AI-powered browser behavior analytics engine",
    version="1.0.0",
    lifespan=lifespan
)

# Allow Chrome extension to call the API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],           # Restrict in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Routers ──────────────────────────────────────────────────────────────────
app.include_router(sync_router,      prefix="/api", tags=["sync"])
app.include_router(analytics_router, prefix="/api", tags=["analytics"])
app.include_router(insights_router,  prefix="/api", tags=["insights"])
app.include_router(reports_router,                  tags=["reports"])


@app.get("/")
async def root():
    return {
        "service": "GhostTab Intelligence",
        "status": "operational",
        "version": "1.0.0"
    }


@app.get("/health")
async def health():
    from groq_client import check_groq_connection
    groq_status = await check_groq_connection()
    return {"status": "ok", "groq": groq_status}


if __name__ == "__main__":
    uvicorn.run(
        "app:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
        log_level="info"
    )