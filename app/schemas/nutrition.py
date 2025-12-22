"""
Pydantic schemas for nutrition tracking
"""
from datetime import date, datetime
from typing import Optional, List
from pydantic import BaseModel, Field, validator
from enum import Enum


class MealTypeEnum(str, Enum):
    breakfast = "breakfast"
    lunch = "lunch"
    dinner = "dinner"
    snack = "snack"


class MealCreate(BaseModel):
    """Schema for creating a new meal"""
    name: str = Field(..., min_length=1, max_length=200, description="Meal name")
    calories: int = Field(..., ge=1, le=5000, description="Calories (1-5000)")
    protein: float = Field(..., ge=0, le=200, description="Protein in grams (0-200)")
    carbs: float = Field(..., ge=0, le=500, description="Carbs in grams (0-500)")
    fat: float = Field(..., ge=0, le=200, description="Fat in grams (0-200)")
    fiber: Optional[float] = Field(None, ge=0, le=100, description="Fiber in grams (0-100)")
    sugar: Optional[float] = Field(None, ge=0, le=200, description="Sugar in grams (0-200)")
    date: date = Field(..., description="Meal date")
    meal_type: MealTypeEnum = Field(..., description="Type of meal")
    image_url: Optional[str] = Field(None, max_length=500, description="Image URL")
    notes: Optional[str] = Field(None, max_length=1000, description="Meal notes")

    @validator('protein', 'carbs', 'fat', 'fiber', 'sugar')
    def round_to_one_decimal(cls, v):
        if v is not None:
            return round(v, 1)
        return v

    @validator('name')
    def validate_name(cls, v):
        return v.strip()


class MealUpdate(BaseModel):
    """Schema for updating an existing meal"""
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    calories: Optional[int] = Field(None, ge=1, le=5000)
    protein: Optional[float] = Field(None, ge=0, le=200)
    carbs: Optional[float] = Field(None, ge=0, le=500)
    fat: Optional[float] = Field(None, ge=0, le=200)
    fiber: Optional[float] = Field(None, ge=0, le=100)
    sugar: Optional[float] = Field(None, ge=0, le=200)
    date: Optional[date] = None
    meal_type: Optional[MealTypeEnum] = None
    image_url: Optional[str] = Field(None, max_length=500)
    notes: Optional[str] = Field(None, max_length=1000)

    @validator('protein', 'carbs', 'fat', 'fiber', 'sugar')
    def round_to_one_decimal(cls, v):
        if v is not None:
            return round(v, 1)
        return v

    @validator('name')
    def validate_name(cls, v):
        if v is not None:
            return v.strip()
        return v


class MealResponse(BaseModel):
    """Schema for meal API responses"""
    id: str
    user_id: str
    name: str
    calories: int
    protein: float
    carbs: float
    fat: float
    fiber: Optional[float]
    sugar: Optional[float]
    date: date
    meal_type: MealTypeEnum
    image_url: Optional[str]
    notes: Optional[str]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class MealPresetCreate(BaseModel):
    """Schema for creating a meal preset"""
    name: str = Field(..., min_length=1, max_length=200, description="Preset name")
    calories: int = Field(..., ge=1, le=5000, description="Calories (1-5000)")
    protein: float = Field(..., ge=0, le=200, description="Protein in grams")
    carbs: float = Field(..., ge=0, le=500, description="Carbs in grams")
    fat: float = Field(..., ge=0, le=200, description="Fat in grams")
    fiber: Optional[float] = Field(None, ge=0, le=100, description="Fiber in grams")
    sugar: Optional[float] = Field(None, ge=0, le=200, description="Sugar in grams")
    meal_type: MealTypeEnum = Field(..., description="Default meal type")
    image_url: Optional[str] = Field(None, max_length=500, description="Image URL")
    notes: Optional[str] = Field(None, max_length=1000, description="Preset notes")
    is_public: bool = Field(False, description="Make preset public")

    @validator('protein', 'carbs', 'fat', 'fiber', 'sugar')
    def round_to_one_decimal(cls, v):
        if v is not None:
            return round(v, 1)
        return v

    @validator('name')
    def validate_name(cls, v):
        return v.strip()


class MealPresetUpdate(BaseModel):
    """Schema for updating a meal preset"""
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    calories: Optional[int] = Field(None, ge=1, le=5000)
    protein: Optional[float] = Field(None, ge=0, le=200)
    carbs: Optional[float] = Field(None, ge=0, le=500)
    fat: Optional[float] = Field(None, ge=0, le=200)
    fiber: Optional[float] = Field(None, ge=0, le=100)
    sugar: Optional[float] = Field(None, ge=0, le=200)
    meal_type: Optional[MealTypeEnum] = None
    image_url: Optional[str] = Field(None, max_length=500)
    notes: Optional[str] = Field(None, max_length=1000)
    is_public: Optional[bool] = None

    @validator('protein', 'carbs', 'fat', 'fiber', 'sugar')
    def round_to_one_decimal(cls, v):
        if v is not None:
            return round(v, 1)
        return v

    @validator('name')
    def validate_name(cls, v):
        if v is not None:
            return v.strip()
        return v


class MealPresetResponse(BaseModel):
    """Schema for meal preset API responses"""
    id: str
    user_id: str
    name: str
    calories: int
    protein: float
    carbs: float
    fat: float
    fiber: Optional[float]
    sugar: Optional[float]
    meal_type: MealTypeEnum
    image_url: Optional[str]
    notes: Optional[str]
    usage_count: int
    is_public: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class DailyMacroTotals(BaseModel):
    """Schema for daily macro totals"""
    date: date
    total_calories: int
    total_protein: float
    total_carbs: float
    total_fat: float
    total_fiber: float
    total_sugar: float
    meal_count: int


class MealListResponse(BaseModel):
    """Schema for paginated meal list responses"""
    meals: List[MealResponse]
    total: int
    has_more: bool
    daily_totals: Optional[DailyMacroTotals] = None


class MealPresetListResponse(BaseModel):
    """Schema for meal preset list responses"""
    presets: List[MealPresetResponse]
    total: int
    has_more: bool


class CreateMealFromPresetRequest(BaseModel):
    """Schema for creating a meal from a preset"""
    preset_id: str = Field(..., description="Meal preset ID")
    date: date = Field(..., description="Date for the meal")
    meal_type: Optional[MealTypeEnum] = Field(None, description="Override meal type")
    notes: Optional[str] = Field(None, max_length=1000, description="Additional notes")