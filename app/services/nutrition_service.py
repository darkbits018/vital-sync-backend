"""
Nutrition service for meal and preset management
"""
from sqlalchemy.orm import Session
from sqlalchemy import and_, func, desc
from typing import Optional, List, Dict, Any, Tuple
from datetime import date, datetime
import uuid

from app.models.nutrition import Meal, MealPreset, MealTypeEnum
from app.models.user import User
from app.schemas.nutrition import (
    MealCreate, MealUpdate, MealPresetCreate, MealPresetUpdate,
    DailyMacroTotals, CreateMealFromPresetRequest
)


class NutritionService:
    """Service for nutrition-related database operations"""
    
    def __init__(self, db: Session):
        self.db = db
    
    # Meal Management Methods
    
    async def create_meal(self, user_id: str, meal_data: MealCreate) -> Meal:
        """
        Create a new meal entry
        
        Args:
            user_id: User ID
            meal_data: Meal creation data
            
        Returns:
            Created Meal instance
        """
        meal = Meal(
            id=uuid.uuid4(),
            user_id=user_id,
            **meal_data.dict()
        )
        
        self.db.add(meal)
        self.db.commit()
        self.db.refresh(meal)
        
        return meal
    
    async def get_meal_by_id(self, meal_id: str, user_id: str) -> Optional[Meal]:
        """Get meal by ID for specific user"""
        return self.db.query(Meal).filter(
            and_(Meal.id == meal_id, Meal.user_id == user_id)
        ).first()
    
    async def update_meal(self, meal_id: str, user_id: str, update_data: MealUpdate) -> Optional[Meal]:
        """
        Update an existing meal
        
        Args:
            meal_id: Meal ID
            user_id: User ID
            update_data: Fields to update
            
        Returns:
            Updated Meal instance or None if not found
        """
        meal = await self.get_meal_by_id(meal_id, user_id)
        if not meal:
            return None
        
        # Update fields
        update_dict = update_data.dict(exclude_unset=True)
        for field, value in update_dict.items():
            setattr(meal, field, value)
        
        meal.updated_at = datetime.utcnow()
        self.db.commit()
        self.db.refresh(meal)
        
        return meal
    
    async def delete_meal(self, meal_id: str, user_id: str) -> bool:
        """
        Delete a meal
        
        Args:
            meal_id: Meal ID
            user_id: User ID
            
        Returns:
            True if successful
        """
        meal = await self.get_meal_by_id(meal_id, user_id)
        if not meal:
            return False
        
        try:
            self.db.delete(meal)
            self.db.commit()
            return True
        except Exception:
            self.db.rollback()
            return False
    
    async def get_meals(
        self, 
        user_id: str, 
        date_filter: Optional[date] = None,
        meal_type: Optional[MealTypeEnum] = None,
        limit: int = 50, 
        offset: int = 0
    ) -> Tuple[List[Meal], int]:
        """
        Get user's meals with filtering and pagination
        
        Args:
            user_id: User ID
            date_filter: Filter by specific date
            meal_type: Filter by meal type
            limit: Maximum results
            offset: Pagination offset
            
        Returns:
            Tuple of (meals list, total count)
        """
        query = self.db.query(Meal).filter(Meal.user_id == user_id)
        
        # Apply filters
        if date_filter:
            query = query.filter(Meal.date == date_filter)
        
        if meal_type:
            query = query.filter(Meal.meal_type == meal_type)
        
        # Get total count
        total = query.count()
        
        # Apply pagination and ordering
        meals = query.order_by(desc(Meal.date), desc(Meal.created_at)).offset(offset).limit(limit).all()
        
        return meals, total
    
    async def get_meals_by_date(self, user_id: str, target_date: date) -> List[Meal]:
        """Get all meals for a specific date"""
        return self.db.query(Meal).filter(
            and_(Meal.user_id == user_id, Meal.date == target_date)
        ).order_by(Meal.created_at).all()
    
    async def calculate_daily_totals(self, user_id: str, target_date: date) -> DailyMacroTotals:
        """
        Calculate daily macro totals for a specific date
        
        Args:
            user_id: User ID
            target_date: Date to calculate totals for
            
        Returns:
            DailyMacroTotals with aggregated values
        """
        result = self.db.query(
            func.sum(Meal.calories).label('total_calories'),
            func.sum(Meal.protein).label('total_protein'),
            func.sum(Meal.carbs).label('total_carbs'),
            func.sum(Meal.fat).label('total_fat'),
            func.sum(Meal.fiber).label('total_fiber'),
            func.sum(Meal.sugar).label('total_sugar'),
            func.count(Meal.id).label('meal_count')
        ).filter(
            and_(Meal.user_id == user_id, Meal.date == target_date)
        ).first()
        
        return DailyMacroTotals(
            date=target_date,
            total_calories=int(result.total_calories or 0),
            total_protein=round(float(result.total_protein or 0), 1),
            total_carbs=round(float(result.total_carbs or 0), 1),
            total_fat=round(float(result.total_fat or 0), 1),
            total_fiber=round(float(result.total_fiber or 0), 1),
            total_sugar=round(float(result.total_sugar or 0), 1),
            meal_count=int(result.meal_count or 0)
        )
    
    # Meal Preset Management Methods
    
    async def create_meal_preset(self, user_id: str, preset_data: MealPresetCreate) -> MealPreset:
        """
        Create a new meal preset
        
        Args:
            user_id: User ID
            preset_data: Preset creation data
            
        Returns:
            Created MealPreset instance
        """
        preset = MealPreset(
            id=uuid.uuid4(),
            user_id=user_id,
            **preset_data.dict()
        )
        
        self.db.add(preset)
        self.db.commit()
        self.db.refresh(preset)
        
        return preset
    
    async def get_meal_preset_by_id(self, preset_id: str, user_id: str) -> Optional[MealPreset]:
        """Get meal preset by ID for specific user"""
        return self.db.query(MealPreset).filter(
            and_(MealPreset.id == preset_id, MealPreset.user_id == user_id)
        ).first()
    
    async def update_meal_preset(
        self, 
        preset_id: str, 
        user_id: str, 
        update_data: MealPresetUpdate
    ) -> Optional[MealPreset]:
        """
        Update an existing meal preset
        
        Args:
            preset_id: Preset ID
            user_id: User ID
            update_data: Fields to update
            
        Returns:
            Updated MealPreset instance or None if not found
        """
        preset = await self.get_meal_preset_by_id(preset_id, user_id)
        if not preset:
            return None
        
        # Update fields
        update_dict = update_data.dict(exclude_unset=True)
        for field, value in update_dict.items():
            setattr(preset, field, value)
        
        preset.updated_at = datetime.utcnow()
        self.db.commit()
        self.db.refresh(preset)
        
        return preset
    
    async def delete_meal_preset(self, preset_id: str, user_id: str) -> bool:
        """
        Delete a meal preset
        
        Args:
            preset_id: Preset ID
            user_id: User ID
            
        Returns:
            True if successful
        """
        preset = await self.get_meal_preset_by_id(preset_id, user_id)
        if not preset:
            return False
        
        try:
            self.db.delete(preset)
            self.db.commit()
            return True
        except Exception:
            self.db.rollback()
            return False
    
    async def get_meal_presets(
        self, 
        user_id: str, 
        include_public: bool = True,
        limit: int = 50, 
        offset: int = 0
    ) -> Tuple[List[MealPreset], int]:
        """
        Get user's meal presets with pagination
        
        Args:
            user_id: User ID
            include_public: Include public presets from other users
            limit: Maximum results
            offset: Pagination offset
            
        Returns:
            Tuple of (presets list, total count)
        """
        if include_public:
            query = self.db.query(MealPreset).filter(
                (MealPreset.user_id == user_id) | (MealPreset.is_public == True)
            )
        else:
            query = self.db.query(MealPreset).filter(MealPreset.user_id == user_id)
        
        # Get total count
        total = query.count()
        
        # Apply pagination and ordering
        presets = query.order_by(desc(MealPreset.usage_count), desc(MealPreset.created_at)).offset(offset).limit(limit).all()
        
        return presets, total
    
    async def create_meal_from_preset(
        self, 
        user_id: str, 
        request_data: CreateMealFromPresetRequest
    ) -> Optional[Meal]:
        """
        Create a meal from a preset
        
        Args:
            user_id: User ID
            request_data: Preset usage request data
            
        Returns:
            Created Meal instance or None if preset not found
        """
        # Get the preset (can be user's own or public)
        preset = self.db.query(MealPreset).filter(
            and_(
                MealPreset.id == request_data.preset_id,
                (MealPreset.user_id == user_id) | (MealPreset.is_public == True)
            )
        ).first()
        
        if not preset:
            return None
        
        # Create meal from preset data
        meal_data = MealCreate(
            name=preset.name,
            calories=preset.calories,
            protein=preset.protein,
            carbs=preset.carbs,
            fat=preset.fat,
            fiber=preset.fiber,
            sugar=preset.sugar,
            date=request_data.date,
            meal_type=request_data.meal_type or preset.meal_type,
            image_url=preset.image_url,
            notes=request_data.notes or preset.notes
        )
        
        # Create the meal
        meal = await self.create_meal(user_id, meal_data)
        
        # Increment usage count for the preset
        preset.usage_count += 1
        self.db.commit()
        
        return meal
    
    async def get_nutrition_stats(self, user_id: str, days: int = 30) -> Dict[str, Any]:
        """
        Get nutrition statistics for the user
        
        Args:
            user_id: User ID
            days: Number of days to analyze
            
        Returns:
            Dictionary with nutrition statistics
        """
        from datetime import timedelta
        
        end_date = date.today()
        start_date = end_date - timedelta(days=days-1)
        
        # Get meals in date range
        meals = self.db.query(Meal).filter(
            and_(
                Meal.user_id == user_id,
                Meal.date >= start_date,
                Meal.date <= end_date
            )
        ).all()
        
        if not meals:
            return {
                "total_meals": 0,
                "days_tracked": 0,
                "avg_calories_per_day": 0,
                "avg_protein_per_day": 0,
                "avg_carbs_per_day": 0,
                "avg_fat_per_day": 0,
                "most_common_meal_type": None
            }
        
        # Calculate statistics
        total_meals = len(meals)
        unique_dates = len(set(meal.date for meal in meals))
        
        total_calories = sum(meal.calories for meal in meals)
        total_protein = sum(meal.protein for meal in meals)
        total_carbs = sum(meal.carbs for meal in meals)
        total_fat = sum(meal.fat for meal in meals)
        
        # Meal type frequency
        meal_type_counts = {}
        for meal in meals:
            meal_type_counts[meal.meal_type] = meal_type_counts.get(meal.meal_type, 0) + 1
        
        most_common_meal_type = max(meal_type_counts, key=meal_type_counts.get) if meal_type_counts else None
        
        return {
            "total_meals": total_meals,
            "days_tracked": unique_dates,
            "avg_calories_per_day": round(total_calories / unique_dates, 1) if unique_dates > 0 else 0,
            "avg_protein_per_day": round(total_protein / unique_dates, 1) if unique_dates > 0 else 0,
            "avg_carbs_per_day": round(total_carbs / unique_dates, 1) if unique_dates > 0 else 0,
            "avg_fat_per_day": round(total_fat / unique_dates, 1) if unique_dates > 0 else 0,
            "most_common_meal_type": most_common_meal_type
        }