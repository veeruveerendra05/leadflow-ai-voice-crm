import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

from database import check_mongo_connection, close_mongo_connection
from routes.auth import router as auth_router
from routes.leads import router as leads_router
from routes.followups import router as followups_router
from routes.activities import router as activities_router
from routes.analytics import router as analytics_router
from routes.voice import router as voice_router
from routes.notes import router as notes_router
from services.gemini_service import get_ai_provider_status
from schemas.schemas import AIProviderStatusResponse

# Load environment variables from .env
load_dotenv()

# Lifecycle event handler for clean startup/shutdown
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: ensure clean user-owned operation (no demo records seeded)
    yield
    # Shutdown: cleanly close database connection
    close_mongo_connection()

app = FastAPI(
    title="LeadFlow AI Backend",
    description="Backend API for LeadFlow AI - Voice-First Multilingual CRM for Bharat",
    version="1.0.0",
    lifespan=lifespan
)

# CORS Configuration
cors_origins_env = os.getenv("CORS_ORIGINS", "")
allowed_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:5174",
    "http://127.0.0.1:5174",
    "http://localhost:5175",
    "http://127.0.0.1:5175",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://0.0.0.0:3000",
]
if cors_origins_env:
    for origin in cors_origins_env.split(","):
        cleaned = origin.strip()
        if cleaned and cleaned not in allowed_origins:
            allowed_origins.append(cleaned)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API Routers
app.include_router(auth_router)
app.include_router(leads_router)
app.include_router(followups_router)
app.include_router(activities_router)
app.include_router(analytics_router)
app.include_router(voice_router)
app.include_router(notes_router)

@app.get("/")
def read_root():
    """Root endpoint returning basic service status."""
    return {
        "message": "LeadFlow AI Backend Running",
        "tagline": "Speak. Capture. Follow up. Close.",
        "version": "1.0.0"
    }

@app.get("/health")
def health_check():
    """
    Standard health check endpoint.
    Includes database connectivity status.
    """
    db_status = check_mongo_connection()
    return {
        "status": "ok",
        "app": "LeadFlow AI Backend",
        "database": {
            "connected": db_status.get("connected", False),
            "configured": db_status.get("configured", False),
            "database_name": db_status.get("database", "leadflow_db"),
            "message": db_status.get("message", "")
        }
    }

@app.get("/health/db")
def database_health_check():
    """Dedicated database connection health check."""
    return check_mongo_connection()

@app.get("/api/status/ai", response_model=AIProviderStatusResponse)
def ai_provider_status():
    """Returns the current AI provider status (Gemini live or deterministic NLP fallback)."""
    return get_ai_provider_status()

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    host = os.getenv("HOST", "127.0.0.1")
    uvicorn.run("main:app", host=host, port=port, reload=True)
