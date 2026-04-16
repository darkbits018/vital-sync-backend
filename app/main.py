"""
Vital Sync Backend - FastAPI Application
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth, nutrition, workouts, medicine, analytics, upload, social, challenges, rewards, chat
from app.api import notifications
from app.database import engine, Base
from app.services.notification_service import FCMService

# Create database tables
Base.metadata.create_all(bind=engine)

# Initialize Firebase for push notifications
FCMService.initialize()

app = FastAPI(
    title="Vital Sync API",
    description="Comprehensive fitness and health tracking backend with AI assistant",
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
app.include_router(upload.router, tags=["upload"])
app.include_router(social.router, tags=["social"])
app.include_router(challenges.router, tags=["challenges"])
app.include_router(rewards.router, tags=["rewards"])
app.include_router(chat.router, tags=["ai-chat"])
app.include_router(notifications.router, tags=["notifications"])

@app.get("/")
async def root():
    """Health check endpoint"""
    return {"message": "Vital Sync API with AI Assistant is running", "status": "healthy"}

@app.get("/health")
async def health_check():
    """Detailed health check"""
    return {
        "status": "healthy",
        "service": "vital-sync-backend",
        "version": "1.0.0",
        "features": ["nutrition", "workouts", "medicine", "social", "ai-assistant"]
    }