"""
Analytics and reporting Pydantic schemas
"""
from datetime import date, datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from uuid import UUID


# Base Analytics Schemas
class DateRangeFilter(BaseModel):
    start_date: Optional[date] = Field(None, description="Start date for analysis")
    end_date: Optional[date] = Field(None, description="End date for analysis")
    days: Optional[int] = Field(None, ge=1, le=365, description="Number of days to analyze")


# Nutrition Analytics Schemas
class MacroBreakdown(BaseModel):
    calories: float
    protein: float
    carbs: float
    fat: float
    fiber: Optional[float] = None
    sugar: Optional[float] = None


class DailyMacroSummary(BaseModel):
    date: date
    actual: MacroBreakdown
    target: MacroBreakdown
    adherence_percentage: float
    meal_count: int


class NutritionAnalytics(BaseModel):
    period_summary: Dict[str, Any]
    daily_summaries: List[DailyMacroSummary]
    macro_trends: Dict[str, List[float]]
    adherence_stats: Dict[str, float]
    meal_timing_patterns: Dict[str, int]
    calorie_distribution: Dict[str, float]
    nutrient_analysis: Dict[str, Any]


class MacroAdherenceStats(BaseModel):
    overall_adherence: float
    calories_adherence: float
    protein_adherence: float
    carbs_adherence: float
    fat_adherence: float
    days_on_track: int
    total_days: int
    streak_current: int
    streak_longest: int


# Workout Analytics Schemas
class WorkoutFrequencyStats(BaseModel):
    total_workouts: int
    average_per_week: float
    most_active_day: str
    least_active_day: str
    workout_days: int
    rest_days: int


class ExercisePerformance(BaseModel):
    exercise_name: str
    total_sets: int
    total_reps: int
    total_weight: float
    average_weight: float
    max_weight: float
    progression_percentage: float


class WorkoutAnalytics(BaseModel):
    frequency_stats: WorkoutFrequencyStats
    performance_trends: List[ExercisePerformance]
    duration_analysis: Dict[str, float]
    calorie_analysis: Dict[str, float]
    exercise_variety: Dict[str, int]
    strength_progression: Dict[str, List[float]]
    workout_consistency: Dict[str, Any]


class ProgressTracking(BaseModel):
    weight_progression: List[Dict[str, Any]]
    strength_gains: List[Dict[str, Any]]
    endurance_improvements: List[Dict[str, Any]]
    body_measurements: List[Dict[str, Any]]
    performance_metrics: Dict[str, float]


class StreakAnalysis(BaseModel):
    current_streak: int
    longest_streak: int
    streak_history: List[Dict[str, Any]]
    streak_breakdown_reasons: Dict[str, int]
    consistency_score: float


# Health Data Integration Schemas
class HealthMetrics(BaseModel):
    current_weight: float
    target_weight: Optional[float]
    bmi: float
    bmi_category: str
    body_fat_estimate: Optional[float]
    water_intake_recommendation: float
    calories_burned_estimate: float


class MacroTargetsResponse(BaseModel):
    user_id: UUID
    calories: int
    protein: int
    carbs: int
    fat: int
    fiber: Optional[int]
    sugar: Optional[int]
    bmr: float
    tdee: float
    created_at: datetime
    updated_at: datetime


class HealthCalculationRequest(BaseModel):
    weight: Optional[float] = Field(None, ge=20, le=500, description="Weight in kg")
    height: Optional[int] = Field(None, ge=50, le=300, description="Height in cm")
    age: Optional[int] = Field(None, ge=13, le=120, description="Age in years")
    activity_level: Optional[str] = Field(None, description="Activity level")
    goal: Optional[str] = Field(None, description="Fitness goal")


# Combined Analytics Schemas
class UserAnalyticsSummary(BaseModel):
    user_id: UUID
    period: str
    nutrition_summary: Dict[str, Any]
    workout_summary: Dict[str, Any]
    health_metrics: HealthMetrics
    achievements: List[Dict[str, Any]]
    recommendations: List[str]
    generated_at: datetime


class AnalyticsRequest(BaseModel):
    start_date: Optional[date] = Field(None, description="Start date for analysis")
    end_date: Optional[date] = Field(None, description="End date for analysis")
    days: Optional[int] = Field(30, ge=1, le=365, description="Number of days to analyze")
    include_trends: bool = Field(True, description="Include trend analysis")
    include_predictions: bool = Field(False, description="Include predictive analytics")


# Response wrapper schemas
class NutritionAnalyticsResponse(BaseModel):
    analytics: NutritionAnalytics
    generated_at: datetime
    period_analyzed: str


class WorkoutAnalyticsResponse(BaseModel):
    analytics: WorkoutAnalytics
    generated_at: datetime
    period_analyzed: str


class ProgressTrackingResponse(BaseModel):
    progress: ProgressTracking
    generated_at: datetime
    period_analyzed: str


class StreakAnalysisResponse(BaseModel):
    streaks: StreakAnalysis
    generated_at: datetime
    period_analyzed: str