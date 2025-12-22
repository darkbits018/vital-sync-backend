"""
Nutrition tracking API endpoints
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import date

from app.dependencies import get_db, get_current_user
from app.models.user import User
from app.services.nutrition_service import NutritionService
from app.services.external_nutrition_service import ExternalNutritionService, NutritionSearchResult, BarcodeResult
from app.schemas.nutrition import (
    MealCreate, MealUpdate, MealResponse, MealListResponse,
    MealPresetCreate, MealPresetUpdate, MealPresetResponse, MealPresetListResponse,
    DailyMacroTotals, CreateMealFromPresetRequest
)

router = APIRouter(prefix="/nutrition", tags=["nutrition"])


# External nutrition data endpoints
@router.get("/search", response_model=List[NutritionSearchResult])
async def search_foods(
    query: str = Query(..., min_length=2, max_length=100, description="Food search query"),
    limit: int = Query(20, ge=1, le=50, description="Maximum results"),
    current_user: User = Depends(get_current_user)
):
    """
    Search for foods in external nutrition databases
    
    - **query**: Food name or description to search for
    - **limit**: Maximum number of results (1-50)
    
    Returns nutrition data per 100g from multiple sources (USDA, Edamam, Open Food Facts)
    """
    external_service = ExternalNutritionService()
    try:
        results = await external_service.search_foods(query, limit)
        return results
    finally:
        await external_service.close()


@router.get("/barcode/{barcode}", response_model=BarcodeResult)
async def lookup_barcode(
    barcode: str,
    current_user: User = Depends(get_current_user)
):
    """
    Look up nutrition data by product barcode
    
    - **barcode**: Product barcode (UPC, EAN, etc.)
    
    Returns product information and nutrition data if found
    """
    if not barcode.isdigit() or len(barcode) < 8:
        raise HTTPException(status_code=400, detail="Invalid barcode format")
    
    external_service = ExternalNutritionService()
    try:
        result = await external_service.lookup_barcode(barcode)
        if not result:
            raise HTTPException(status_code=404, detail="Product not found")
        return result
    finally:
        await external_service.close()


# Meal management endpoints
@router.get("/meals", response_model=MealListResponse)
async def get_meals(
    date_filter: Optional[date] = Query(None, description="Filter by specific date"),
    meal_type: Optional[str] = Query(None, description="Filter by meal type"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get user's meals with filtering and pagination"""
    service = NutritionService(db)
    
    meals, total = await service.get_meals(
        user_id=str(current_user.id),
        date_filter=date_filter,
        meal_type=meal_type,
        limit=limit,
        offset=offset
    )
    
    # Calculate daily totals if filtering by specific date
    daily_totals = None
    if date_filter:
        daily_totals = await service.calculate_daily_totals(str(current_user.id), date_filter)
    
    return MealListResponse(
        meals=[MealResponse.from_orm(meal) for meal in meals],
        total=total,
        has_more=offset + len(meals) < total,
        daily_totals=daily_totals
    )


@router.post("/meals", response_model=MealResponse)
async def create_meal(
    meal_data: MealCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Create a new meal entry"""
    service = NutritionService(db)
    meal = await service.create_meal(str(current_user.id), meal_data)
    return MealResponse.from_orm(meal)


@router.get("/meals/{meal_id}", response_model=MealResponse)
async def get_meal(
    meal_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get specific meal by ID"""
    service = NutritionService(db)
    meal = await service.get_meal_by_id(meal_id, str(current_user.id))
    
    if not meal:
        raise HTTPException(status_code=404, detail="Meal not found")
    
    return MealResponse.from_orm(meal)


@router.put("/meals/{meal_id}", response_model=MealResponse)
async def update_meal(
    meal_id: str,
    update_data: MealUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Update an existing meal"""
    service = NutritionService(db)
    meal = await service.update_meal(meal_id, str(current_user.id), update_data)
    
    if not meal:
        raise HTTPException(status_code=404, detail="Meal not found")
    
    return MealResponse.from_orm(meal)


@router.delete("/meals/{meal_id}")
async def delete_meal(
    meal_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Delete a meal"""
    service = NutritionService(db)
    success = await service.delete_meal(meal_id, str(current_user.id))
    
    if not success:
        raise HTTPException(status_code=404, detail="Meal not found")
    
    return {"message": "Meal deleted successfully"}


@router.get("/meals/date/{target_date}", response_model=List[MealResponse])
async def get_meals_by_date(
    target_date: date,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get all meals for a specific date"""
    service = NutritionService(db)
    meals = await service.get_meals_by_date(str(current_user.id), target_date)
    return [MealResponse.from_orm(meal) for meal in meals]


@router.get("/daily-totals/{target_date}", response_model=DailyMacroTotals)
async def get_daily_totals(
    target_date: date,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get daily macro totals for a specific date"""
    service = NutritionService(db)
    return await service.calculate_daily_totals(str(current_user.id), target_date)


# Meal presets endpoints
@router.get("/meal-presets", response_model=MealPresetListResponse)
async def get_meal_presets(
    include_public: bool = Query(True, description="Include public presets"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get user's meal presets with pagination"""
    service = NutritionService(db)
    
    presets, total = await service.get_meal_presets(
        user_id=str(current_user.id),
        include_public=include_public,
        limit=limit,
        offset=offset
    )
    
    return MealPresetListResponse(
        presets=[MealPresetResponse.from_orm(preset) for preset in presets],
        total=total,
        has_more=offset + len(presets) < total
    )


@router.post("/meal-presets", response_model=MealPresetResponse)
async def create_meal_preset(
    preset_data: MealPresetCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Create a new meal preset"""
    service = NutritionService(db)
    preset = await service.create_meal_preset(str(current_user.id), preset_data)
    return MealPresetResponse.from_orm(preset)


@router.get("/meal-presets/{preset_id}", response_model=MealPresetResponse)
async def get_meal_preset(
    preset_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get specific meal preset by ID"""
    service = NutritionService(db)
    preset = await service.get_meal_preset_by_id(preset_id, str(current_user.id))
    
    if not preset:
        raise HTTPException(status_code=404, detail="Meal preset not found")
    
    return MealPresetResponse.from_orm(preset)


@router.put("/meal-presets/{preset_id}", response_model=MealPresetResponse)
async def update_meal_preset(
    preset_id: str,
    update_data: MealPresetUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Update an existing meal preset"""
    service = NutritionService(db)
    preset = await service.update_meal_preset(preset_id, str(current_user.id), update_data)
    
    if not preset:
        raise HTTPException(status_code=404, detail="Meal preset not found")
    
    return MealPresetResponse.from_orm(preset)


@router.delete("/meal-presets/{preset_id}")
async def delete_meal_preset(
    preset_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Delete a meal preset"""
    service = NutritionService(db)
    success = await service.delete_meal_preset(preset_id, str(current_user.id))
    
    if not success:
        raise HTTPException(status_code=404, detail="Meal preset not found")
    
    return {"message": "Meal preset deleted successfully"}


@router.post("/meal-presets/{preset_id}/use", response_model=MealResponse)
async def create_meal_from_preset(
    preset_id: str,
    request_data: CreateMealFromPresetRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Create a meal from a preset"""
    # Ensure the preset_id matches
    request_data.preset_id = preset_id
    
    service = NutritionService(db)
    meal = await service.create_meal_from_preset(str(current_user.id), request_data)
    
    if not meal:
        raise HTTPException(status_code=404, detail="Meal preset not found")
    
    return MealResponse.from_orm(meal)


@router.get("/stats")
async def get_nutrition_stats(
    days: int = Query(30, ge=1, le=365, description="Number of days to analyze"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get nutrition statistics for the user"""
    service = NutritionService(db)
    return await service.get_nutrition_stats(str(current_user.id), days)