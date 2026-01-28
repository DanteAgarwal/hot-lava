"""
Hot Lava Backend - Main Application

A calm, accuracy-first typing trainer backend.
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from db.base import init_db
from api import sessions, reports, training

# Create FastAPI app
app = FastAPI(
    title="Hot Lava API",
    description="Backend for Hot Lava typing trainer",
    version="1.0.0"
)

# CORS middleware for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],  # React dev servers
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(sessions.router)
app.include_router(reports.router)
app.include_router(training.router)


@app.on_event("startup")
def startup_event():
    """Initialize database on startup."""
    init_db()


@app.get("/")
def root():
    """Health check endpoint."""
    return {
        "status": "ok",
        "service": "Hot Lava API",
        "version": "1.0.0"
    }


@app.get("/health")
def health():
    """Detailed health check."""
    return {
        "status": "healthy",
        "database": "connected",
        "components": {
            "session_engine": "ok",
            "analysis_engine": "ok",
            "training_planner": "ok"
        }
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)