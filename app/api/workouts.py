"""
Workout tracking API endpoints
"""
from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.services.workout_service import WorkoutService
from app.schemas.workout import (
    WorkoutCreate, WorkoutUpdate, WorkoutResponse, WorkoutListResponse,
    WorkoutPresetCreate, WorkoutPresetUpdate, WorkoutPresetResponse, WorkoutPresetListResponse,
    CreateWorkoutFromPresetRequest, WorkoutStats
)

router = APIRouter(prefix="/workouts", tags=["workouts"])


# Workout Management Endpoints
@router.get("", response_model=WorkoutListResponse)
async def get_workouts(
    date_filter: Optional[date] = Query(None, description="Filter by specific date"),
    limit: int = Query(50, ge=1, le=100, description="Maximum results"),
    offset: int = Query(0, ge=0, description="Results offset"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get user's workouts with filtering and pagination"""
    service = WorkoutService(db)
    
    workouts, total = await service.get_workouts(
        user_id=str(current_user.id),
        date_filter=date_filter,
        limit=limit,
        offset=offset
    )
    
    return WorkoutListResponse(
        workouts=[WorkoutResponse.from_orm(workout) for workout in workouts],
        total=total,
        has_more=offset + len(workouts) < total
    )


@router.post("", response_model=WorkoutResponse)
async def create_workout(
    workout_data: WorkoutCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Create a new workout"""
    service = WorkoutService(db)
    workout = await service.create_workout(str(current_user.id), workout_data)
    return WorkoutResponse.from_orm(workout)


@router.get("/{workout_id}", response_model=WorkoutResponse)
async def get_workout(
    workout_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get specific workout by ID"""
    service = WorkoutService(db)
    workout = await service.get_workout_by_id(workout_id, str(current_user.id))
    
    if not workout:
        raise HTTPException(status_code=404, detail="Workout not found")
    
    return WorkoutResponse.from_orm(workout)


@router.put("/{workout_id}", response_model=WorkoutResponse)
async def update_workout(
    workout_id: str,
    update_data: WorkoutUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Update an existing workout"""
    service = WorkoutService(db)
    workout = await service.update_workout(workout_id, str(current_user.id), update_data)
    
    if not workout:
        raise HTTPException(status_code=404, detail="Workout not found")
    
    return WorkoutResponse.from_orm(workout)


@router.delete("/{workout_id}")
async def delete_workout(
    workout_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Delete a workout"""
    service = WorkoutService(db)
    success = await service.delete_workout(workout_id, str(current_user.id))
    
    if not success:
        raise HTTPException(status_code=404, detail="Workout not found")
    
    return {"message": "Workout deleted successfully"}


@router.get("/date/{target_date}", response_model=list[WorkoutResponse])
async def get_workouts_by_date(
    target_date: date,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get all workouts for a specific date"""
    service = WorkoutService(db)
    workouts = await service.get_workouts_by_date(str(current_user.id), target_date)
    return [WorkoutResponse.from_orm(workout) for workout in workouts]


@router.get("/streak/info")
async def get_workout_streak(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get workout streak information"""
    service = WorkoutService(db)
    streak_info = await service.get_workout_streak(str(current_user.id))
    return streak_info


@router.get("/stats/summary", response_model=WorkoutStats)
async def get_workout_stats(
    days: int = Query(30, ge=1, le=365, description="Number of days to analyze"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get comprehensive workout statistics"""
    service = WorkoutService(db)
    stats = await service.get_workout_stats(str(current_user.id), days)
    return stats


# Workout Presets Endpoints
@router.get("/presets", response_model=WorkoutPresetListResponse)
async def get_workout_presets(
    include_public: bool = Query(True, description="Include public presets"),
    category: Optional[str] = Query(None, description="Filter by category"),
    difficulty: Optional[str] = Query(None, description="Filter by difficulty level"),
    limit: int = Query(50, ge=1, le=100, description="Maximum results"),
    offset: int = Query(0, ge=0, description="Results offset"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get workout presets with filtering"""
    service = WorkoutService(db)
    
    presets, total = await service.get_workout_presets(
        user_id=str(current_user.id),
        include_public=include_public,
        category=category,
        difficulty=difficulty,
        limit=limit,
        offset=offset
    )
    
    return WorkoutPresetListResponse(
        presets=[WorkoutPresetResponse.from_orm(preset) for preset in presets],
        total=total,
        has_more=offset + len(presets) < total
    )


@router.post("/presets", response_model=WorkoutPresetResponse)
async def create_workout_preset(
    preset_data: WorkoutPresetCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Create a new workout preset"""
    service = WorkoutService(db)
    preset = await service.create_workout_preset(str(current_user.id), preset_data)
    return WorkoutPresetResponse.from_orm(preset)


@router.get("/presets/{preset_id}", response_model=WorkoutPresetResponse)
async def get_workout_preset(
    preset_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get specific workout preset by ID"""
    service = WorkoutService(db)
    preset = await service.get_workout_preset_by_id(preset_id, str(current_user.id))
    
    if not preset:
        raise HTTPException(status_code=404, detail="Workout preset not found")
    
    return WorkoutPresetResponse.from_orm(preset)


@router.put("/presets/{preset_id}", response_model=WorkoutPresetResponse)
async def update_workout_preset(
    preset_id: str,
    update_data: WorkoutPresetUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Update an existing workout preset"""
    service = WorkoutService(db)
    preset = await service.update_workout_preset(preset_id, str(current_user.id), update_data)
    
    if not preset:
        raise HTTPException(status_code=404, detail="Workout preset not found")
    
    return WorkoutPresetResponse.from_orm(preset)


@router.delete("/presets/{preset_id}")
async def delete_workout_preset(
    preset_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Delete a workout preset"""
    service = WorkoutService(db)
    success = await service.delete_workout_preset(preset_id, str(current_user.id))
    
    if not success:
        raise HTTPException(status_code=404, detail="Workout preset not found")
    
    return {"message": "Workout preset deleted successfully"}


@router.post("/presets/{preset_id}/use", response_model=WorkoutResponse)
async def create_workout_from_preset(
    preset_id: str,
    request_data: CreateWorkoutFromPresetRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Create a workout from a preset"""
    # Ensure the preset_id matches
    request_data.preset_id = preset_id
    
    service = WorkoutService(db)
    workout = await service.create_workout_from_preset(str(current_user.id), request_data)
    
    if not workout:
        raise HTTPException(status_code=404, detail="Workout preset not found")
    
    return WorkoutResponse.from_orm(workout)