"""
Analytics and reporting API endpoints
"""
from datetime import date, datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.services.analytics_service import AnalyticsService
from app.schemas.analytics import (
    NutritionAnalyticsResponse,
    WorkoutAnalyticsResponse,
    ProgressTrackingResponse,
    StreakAnalysisResponse,
    MacroTargetsResponse,
    HealthCalculationRequest,
    HealthMetrics,
    AnalyticsRequest
)

router = APIRouter(prefix="/analytics", tags=["Analytics & Reporting"])


# Nutrition Analytics
@router.get("/nutrition", response_model=NutritionAnalyticsResponse)
async def get_nutrition_analytics(
    start_date: Optional[date] = Query(None, description="Start date for analysis"),
    end_date: Optional[date] = Query(None, description="End date for analysis"),
    days: int = Query(30, ge=1, le=365, description="Number of days to analyze"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get comprehensive nutrition analytics
    
    - **start_date**: Start date for analysis (YYYY-MM-DD)
    - **end_date**: End date for analysis (YYYY-MM-DD)
    - **days**: Number of days to analyze (1-365, default 30)
    
    Returns detailed nutrition analytics including:
    - Daily macro summaries with adherence rates
    - Macro trends and patterns
    - Meal timing analysis
    - Calorie distribution by meal type
    - Nutrient analysis and recommendations
    """
    service = AnalyticsService(db)
    
    try:
        analytics = await service.get_nutrition_analytics(
            user_id=str(current_user.id),
            start_date=start_date,
            end_date=end_date,
            days=days
        )
        
        period_analyzed = f"{days} days"
        if start_date and end_date:
            period_analyzed = f"{start_date} to {end_date}"
        
        return NutritionAnalyticsResponse(
            analytics=analytics,
            generated_at=datetime.utcnow(),
            period_analyzed=period_analyzed
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate nutrition analytics"
        )


@router.get("/nutrition/adherence")
async def get_nutrition_adherence(
    days: int = Query(30, ge=1, le=365, description="Number of days to analyze"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get nutrition adherence rates and statistics
    
    - **days**: Number of days to analyze (1-365, default 30)
    
    Returns adherence statistics including overall rates, streaks, and trends
    """
    service = AnalyticsService(db)
    
    try:
        analytics = await service.get_nutrition_analytics(
            user_id=str(current_user.id),
            days=days
        )
        
        return {
            "adherence_stats": analytics.adherence_stats,
            "period_summary": analytics.period_summary,
            "generated_at": datetime.utcnow(),
            "days_analyzed": days
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to calculate adherence statistics"
        )


# Workout Analytics
@router.get("/workouts", response_model=WorkoutAnalyticsResponse)
async def get_workout_analytics(
    start_date: Optional[date] = Query(None, description="Start date for analysis"),
    end_date: Optional[date] = Query(None, description="End date for analysis"),
    days: int = Query(30, ge=1, le=365, description="Number of days to analyze"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get comprehensive workout analytics
    
    - **start_date**: Start date for analysis (YYYY-MM-DD)
    - **end_date**: End date for analysis (YYYY-MM-DD)
    - **days**: Number of days to analyze (1-365, default 30)
    
    Returns detailed workout analytics including:
    - Workout frequency and consistency
    - Exercise performance trends
    - Strength progression analysis
    - Duration and calorie analysis
    - Exercise variety metrics
    """
    service = AnalyticsService(db)
    
    try:
        analytics = await service.get_workout_analytics(
            user_id=str(current_user.id),
            start_date=start_date,
            end_date=end_date,
            days=days
        )
        
        period_analyzed = f"{days} days"
        if start_date and end_date:
            period_analyzed = f"{start_date} to {end_date}"
        
        return WorkoutAnalyticsResponse(
            analytics=analytics,
            generated_at=datetime.utcnow(),
            period_analyzed=period_analyzed
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate workout analytics"
        )


@router.get("/workouts/progress", response_model=ProgressTrackingResponse)
async def get_progress_tracking(
    start_date: Optional[date] = Query(None, description="Start date for analysis"),
    end_date: Optional[date] = Query(None, description="End date for analysis"),
    days: int = Query(90, ge=1, le=365, description="Number of days to analyze"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get progress tracking analytics
    
    - **start_date**: Start date for analysis (YYYY-MM-DD)
    - **end_date**: End date for analysis (YYYY-MM-DD)
    - **days**: Number of days to analyze (1-365, default 90)
    
    Returns progress tracking including:
    - Strength gains over time
    - Performance improvements
    - Body measurement changes
    - Overall performance metrics
    """
    service = AnalyticsService(db)
    
    try:
        progress = await service.get_progress_tracking(
            user_id=str(current_user.id),
            start_date=start_date,
            end_date=end_date,
            days=days
        )
        
        period_analyzed = f"{days} days"
        if start_date and end_date:
            period_analyzed = f"{start_date} to {end_date}"
        
        return ProgressTrackingResponse(
            progress=progress,
            generated_at=datetime.utcnow(),
            period_analyzed=period_analyzed
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate progress tracking"
        )


@router.get("/streaks", response_model=StreakAnalysisResponse)
async def get_streak_analysis(
    activity_type: str = Query("workout", regex="^(workout|nutrition)$", description="Type of activity to analyze"),
    days: int = Query(365, ge=1, le=365, description="Number of days to analyze"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get streak analysis for workouts or nutrition
    
    - **activity_type**: Type of activity ('workout' or 'nutrition')
    - **days**: Number of days to analyze (1-365, default 365)
    
    Returns streak analysis including:
    - Current active streak
    - Longest streak achieved
    - Streak history and patterns
    - Consistency score
    - Breakdown reasons analysis
    """
    service = AnalyticsService(db)
    
    try:
        streaks = await service.get_streak_analysis(
            user_id=str(current_user.id),
            activity_type=activity_type,
            days=days
        )
        
        return StreakAnalysisResponse(
            streaks=streaks,
            generated_at=datetime.utcnow(),
            period_analyzed=f"{days} days"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate streak analysis"
        )


# Health Data Integration
@router.get("/health/macro-targets")
async def get_current_macro_targets(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get current macro targets for the user
    
    Returns current macro targets including calories, protein, carbs, fat,
    and calculated BMR/TDEE values
    """
    service = AnalyticsService(db)
    
    try:
        targets = await service.get_current_macro_targets(str(current_user.id))
        return targets
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch macro targets"
        )


@router.post("/health/calculate-macros")
async def recalculate_macro_targets(
    calculation_request: HealthCalculationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Recalculate macro targets with updated user data
    
    - **weight**: Updated weight in kg (optional)
    - **height**: Updated height in cm (optional)
    - **age**: Updated age in years (optional)
    - **activity_level**: Updated activity level (optional)
    - **goal**: Updated fitness goal (optional)
    
    Returns recalculated macro targets based on updated information
    """
    service = AnalyticsService(db)
    
    try:
        updates = calculation_request.dict(exclude_unset=True)
        targets = await service.recalculate_macro_targets(str(current_user.id), updates)
        return targets
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to recalculate macro targets"
        )


@router.get("/health/bmr")
async def get_bmr_calculation(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get BMR (Basal Metabolic Rate) calculation for the user
    
    Returns BMR calculation using the Mifflin-St Jeor equation
    """
    service = AnalyticsService(db)
    
    try:
        from app.utils.calculations import MacroCalculator
        calculator = MacroCalculator()
        
        bmr = calculator.calculate_bmr(current_user)
        
        return {
            "bmr": round(bmr, 1),
            "formula": "Mifflin-St Jeor equation",
            "user_data": {
                "weight": current_user.weight,
                "height": current_user.height,
                "age": current_user.age,
                "gender": current_user.gender.value
            },
            "calculated_at": datetime.utcnow()
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to calculate BMR"
        )


@router.get("/health/tdee")
async def get_tdee_calculation(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get TDEE (Total Daily Energy Expenditure) calculation for the user
    
    Returns TDEE calculation based on BMR and activity level
    """
    service = AnalyticsService(db)
    
    try:
        from app.utils.calculations import MacroCalculator
        calculator = MacroCalculator()
        
        bmr = calculator.calculate_bmr(current_user)
        tdee = calculator.calculate_tdee(bmr, current_user.activity_level)
        
        activity_multipliers = {
            "sedentary": 1.2,
            "light": 1.375,
            "moderate": 1.55,
            "active": 1.725,
            "very_active": 1.9
        }
        
        return {
            "tdee": round(tdee, 1),
            "bmr": round(bmr, 1),
            "activity_level": current_user.activity_level.value,
            "activity_multiplier": activity_multipliers.get(current_user.activity_level.value, 1.2),
            "calculated_at": datetime.utcnow()
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to calculate TDEE"
        )


@router.get("/health/metrics", response_model=HealthMetrics)
async def get_health_metrics(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get comprehensive health metrics for the user
    
    Returns health metrics including:
    - Current and target weight
    - BMI and category
    - Body fat estimate
    - Water intake recommendation
    - Estimated daily calorie burn
    """
    service = AnalyticsService(db)
    
    try:
        metrics = await service.get_health_metrics(str(current_user.id))
        return metrics
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to calculate health metrics"
        )


# Combined Analytics Dashboard
@router.get("/dashboard")
async def get_analytics_dashboard(
    days: int = Query(30, ge=1, le=90, description="Number of days to analyze"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get combined analytics dashboard data
    
    - **days**: Number of days to analyze (1-90, default 30)
    
    Returns a comprehensive dashboard with key metrics from all areas:
    - Nutrition summary
    - Workout summary
    - Health metrics
    - Recent achievements
    - Quick recommendations
    """
    service = AnalyticsService(db)
    
    try:
        # Get nutrition analytics
        nutrition_analytics = await service.get_nutrition_analytics(
            user_id=str(current_user.id),
            days=days
        )
        
        # Get workout analytics
        workout_analytics = await service.get_workout_analytics(
            user_id=str(current_user.id),
            days=days
        )
        
        # Get health metrics
        health_metrics = await service.get_health_metrics(str(current_user.id))
        
        # Get current streaks
        workout_streaks = await service.get_streak_analysis(
            user_id=str(current_user.id),
            activity_type="workout",
            days=days
        )
        
        nutrition_streaks = await service.get_streak_analysis(
            user_id=str(current_user.id),
            activity_type="nutrition",
            days=days
        )
        
        # Generate recommendations based on data
        recommendations = []
        
        if nutrition_analytics.adherence_stats.get("overall_adherence", 0) < 70:
            recommendations.append("Consider meal prepping to improve nutrition consistency")
        
        if workout_analytics.frequency_stats.average_per_week < 3:
            recommendations.append("Try to increase workout frequency to 3-4 times per week")
        
        if workout_streaks.current_streak == 0:
            recommendations.append("Start a new workout streak - even 10 minutes counts!")
        
        return {
            "period_analyzed": f"{days} days",
            "nutrition_summary": {
                "total_meals": nutrition_analytics.period_summary.get("total_meals", 0),
                "average_daily_calories": nutrition_analytics.period_summary.get("average_daily_calories", 0),
                "adherence_rate": nutrition_analytics.adherence_stats.get("overall_adherence", 0),
                "current_streak": nutrition_streaks.current_streak
            },
            "workout_summary": {
                "total_workouts": workout_analytics.frequency_stats.total_workouts,
                "average_per_week": workout_analytics.frequency_stats.average_per_week,
                "total_duration": workout_analytics.duration_analysis.get("total_duration", 0),
                "current_streak": workout_streaks.current_streak
            },
            "health_metrics": {
                "current_weight": health_metrics.current_weight,
                "bmi": health_metrics.bmi,
                "bmi_category": health_metrics.bmi_category,
                "daily_calorie_target": await service.get_current_macro_targets(str(current_user.id))
            },
            "achievements": [
                {"type": "nutrition_streak", "value": nutrition_streaks.longest_streak, "description": f"Longest nutrition streak: {nutrition_streaks.longest_streak} days"},
                {"type": "workout_streak", "value": workout_streaks.longest_streak, "description": f"Longest workout streak: {workout_streaks.longest_streak} days"}
            ],
            "recommendations": recommendations,
            "generated_at": datetime.utcnow()
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate analytics dashboard"
        )