"""
Workout tracking Pydantic schemas
"""
from datetime import date, datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, validator
from uuid import UUID


# Set schemas
class SetBase(BaseModel):
    reps: int = Field(..., ge=1, le=1000, description="Number of repetitions")
    weight: float = Field(..., ge=0, le=1000, description="Weight in kg")
    completed: bool = Field(default=False, description="Whether set was completed")
    notes: Optional[str] = Field(None, max_length=500, description="Set notes")


class SetCreate(SetBase):
    pass


class SetUpdate(BaseModel):
    reps: Optional[int] = Field(None, ge=1, le=1000)
    weight: Optional[float] = Field(None, ge=0, le=1000)
    completed: Optional[bool] = None
    notes: Optional[str] = Field(None, max_length=500)


class SetResponse(SetBase):
    id: UUID
    exercise_id: UUID
    order_index: int
    created_at: datetime

    class Config:
        from_attributes = True


# Exercise schemas
class ExerciseBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, description="Exercise name")
    rest_time: Optional[int] = Field(None, ge=0, le=600, description="Rest time in seconds")
    notes: Optional[str] = Field(None, max_length=500, description="Exercise notes")


class ExerciseCreate(ExerciseBase):
    sets: List[SetCreate] = Field(..., min_items=1, max_items=20, description="Exercise sets")


class ExerciseUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    rest_time: Optional[int] = Field(None, ge=0, le=600)
    notes: Optional[str] = Field(None, max_length=500)
    sets: Optional[List[SetCreate]] = Field(None, min_items=1, max_items=20)


class ExerciseResponse(ExerciseBase):
    id: UUID
    workout_id: UUID
    order_index: int
    sets: List[SetResponse]
    created_at: datetime

    class Config:
        from_attributes = True


# Workout schemas
class WorkoutBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=200, description="Workout name")
    date: date = Field(..., description="Workout date")
    duration: int = Field(..., ge=1, le=600, description="Duration in minutes")
    calories: int = Field(..., ge=1, le=2000, description="Calories burned")
    notes: Optional[str] = Field(None, max_length=1000, description="Workout notes")
    images: Optional[List[str]] = Field(None, max_items=4, description="Image URLs")

    @validator('images')
    def validate_images(cls, v):
        if v is not None:
            for url in v:
                if len(url) > 500:
                    raise ValueError('Image URL too long')
        return v


class WorkoutCreate(WorkoutBase):
    exercises: List[ExerciseCreate] = Field(..., min_items=1, max_items=20, description="Workout exercises")


class WorkoutUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    date: Optional[date] = None
    duration: Optional[int] = Field(None, ge=1, le=600)
    calories: Optional[int] = Field(None, ge=1, le=2000)
    notes: Optional[str] = Field(None, max_length=1000)
    images: Optional[List[str]] = Field(None, max_items=4)
    exercises: Optional[List[ExerciseCreate]] = Field(None, min_items=1, max_items=20)

    @validator('images')
    def validate_images(cls, v):
        if v is not None:
            for url in v:
                if len(url) > 500:
                    raise ValueError('Image URL too long')
        return v


class WorkoutResponse(WorkoutBase):
    id: UUID
    user_id: UUID
    exercises: List[ExerciseResponse]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class WorkoutListResponse(BaseModel):
    workouts: List[WorkoutResponse]
    total: int
    has_more: bool


# Workout preset schemas
class WorkoutPresetBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=200, description="Preset name")
    description: Optional[str] = Field(None, max_length=1000, description="Preset description")
    estimated_duration: Optional[int] = Field(None, ge=1, le=600, description="Estimated duration in minutes")
    estimated_calories: Optional[int] = Field(None, ge=1, le=2000, description="Estimated calories")
    category: Optional[str] = Field(None, max_length=50, description="Workout category")
    difficulty_level: Optional[str] = Field(None, regex="^(beginner|intermediate|advanced)$")
    is_public: bool = Field(default=False, description="Whether preset is public")
    image_url: Optional[str] = Field(None, max_length=500, description="Preset image URL")


class WorkoutPresetCreate(WorkoutPresetBase):
    exercises_data: List[Dict[str, Any]] = Field(..., min_items=1, max_items=20, description="Exercise template data")


class WorkoutPresetUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = Field(None, max_length=1000)
    estimated_duration: Optional[int] = Field(None, ge=1, le=600)
    estimated_calories: Optional[int] = Field(None, ge=1, le=2000)
    category: Optional[str] = Field(None, max_length=50)
    difficulty_level: Optional[str] = Field(None, regex="^(beginner|intermediate|advanced)$")
    is_public: Optional[bool] = None
    image_url: Optional[str] = Field(None, max_length=500)
    exercises_data: Optional[List[Dict[str, Any]]] = Field(None, min_items=1, max_items=20)


class WorkoutPresetResponse(WorkoutPresetBase):
    id: UUID
    user_id: UUID
    exercises_data: List[Dict[str, Any]]
    usage_count: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class WorkoutPresetListResponse(BaseModel):
    presets: List[WorkoutPresetResponse]
    total: int
    has_more: bool


class CreateWorkoutFromPresetRequest(BaseModel):
    preset_id: UUID
    date: date = Field(..., description="Date for the workout")
    notes: Optional[str] = Field(None, max_length=1000, description="Additional notes")


# Workout statistics schemas
class WorkoutStats(BaseModel):
    total_workouts: int
    total_duration: int  # minutes
    total_calories: int
    average_duration: float
    average_calories: float
    current_streak: int
    longest_streak: int
    workouts_this_week: int
    workouts_this_month: int
    favorite_exercises: List[Dict[str, Any]]


# Exercise search schemas
class ExerciseSearchResult(BaseModel):
    name: str
    category: str
    muscle_groups: List[str]
    equipment: Optional[str]
    difficulty: str
    instructions: Optional[str]
    image_url: Optional[str]


class ExerciseSearchResponse(BaseModel):
    exercises: List[ExerciseSearchResult]
    total: int