"""
Vital Sync Backend - FastAPI Application
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth, nutrition, workouts, medicine, analytics
from app.database import engine, Base

# Create database tables
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Vital Sync API",
    description="Comprehensive fitness and health tracking backend",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth.router, prefix="/auth", tags=["authentication"])
app.include_router(nutrition.router, prefix="/nutrition", tags=["nutrition"])
app.include_router(workouts.router, tags=["workouts"])
app.include_router(medicine.router, tags=["medicine"])
app.include_router(analytics.router, tags=["analytics"])

@app.get("/")
async def root():
    """Health check endpoint"""
    return {"message": "Vital Sync API is running", "status": "healthy"}

@app.get("/health")
async def health_check():
    """Detailed health check"""
    return {
        "status": "healthy",
        "service": "vital-sync-backend",
        "version": "1.0.0"
    }