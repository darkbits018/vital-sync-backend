"""Context management for intelligent AI responses"""
from typing import Dict, List, Optional, Any
from datetime import datetime, date, timedelta
from dataclasses import dataclass
from sqlalchemy.orm import Session

from app.services.user_service import UserService
from app.services.nutrition_service import NutritionService
from app.services.workout_service import WorkoutService
from app.services.medicine_service import MedicineService
from app.services.analytics_service import AnalyticsService


@dataclass
class UserContext:
    """Complete user context for AI decision making"""
    user_id: str
    name: str
    age: Optional[int]
    gender: Optional[str]
    height: Optional[float]
    weight: Optional[float]
    goal: str
    activity_level: str
    dietary_restrictions: List[str]
    health_conditions: List[str]
    preferences: Dict[str, Any]


@dataclass
class NutritionContext:
    """Recent nutrition context"""
    today_calories: float
    today_protein: float
    today_carbs: float
    today_fat: float
    today_fiber: float
    daily_calorie_goal: float
    daily_protein_goal: float
    meals_logged_today: int
    last_meal_time: Optional[datetime]
    common_foods: List[str]
    macro_adherence_week: float
    nutrition_patterns: Dict[str, Any]


@dataclass
class WorkoutContext:
    """Recent workout context"""
    last_workout_date: Optional[date]
    last_workout_type: Optional[str]
    workouts_this_week: int
    workout_streak: int
    favorite_exercises: List[str]
    recent_muscle_groups: List[str]
    workout_frequency_goal: int
    average_workout_duration: int
    workout_patterns: Dict[str, Any]


@dataclass
class MedicineContext:
    """Medicine and supplement context"""
    active_medicines: List[Dict[str, Any]]
    adherence_rate: float
    missed_doses_today: int
    upcoming_reminders: List[Dict[str, Any]]
    medicine_interactions: List[str]
    supplement_gaps: List[str]


@dataclass
class ConversationContext:
    """Current conversation context"""
    session_id: str
    conversation_history: List[Dict[str, Any]]
    current_topic: Optional[str]
    pending_questions: List[str]
    user_mood: Optional[str]
    conversation_style: str
    last_interaction: datetime


class ContextManager:
    """Intelligent context management for personalized AI responses"""
    
    def __init__(self):
        pass
    
    def get_complete_context(self, user_id: str, session_id: str, db: Session) -> Dict[str, Any]:
        """Get complete context for AI decision making"""

        user_service = UserService(db)
        nutrition_service = NutritionService(db)
        workout_service = WorkoutService(db)
        medicine_service = MedicineService(db)
        analytics_service = AnalyticsService(db)

        user_context = self._get_user_context(user_id, user_service)
        nutrition_context = self._get_nutrition_context(user_id, nutrition_service, analytics_service, db)
        workout_context = self._get_workout_context(user_id, workout_service, user_context)
        medicine_context = self._get_medicine_context(user_id, medicine_service)
        conversation_context = self._get_conversation_context(session_id)

        return {
            "user": user_context,
            "nutrition": nutrition_context,
            "workout": workout_context,
            "medicine": medicine_context,
            "conversation": conversation_context,
            "timestamp": datetime.utcnow()
        }
    
    def _get_user_context(self, user_id: str, user_service: UserService) -> UserContext:
        """Get user profile context"""
        try:
            user = user_service.get_user_by_id(user_id)
            if not user:
                return self._create_default_user_context(user_id)
            
            return UserContext(
                user_id=user_id,
                name=user.name or "User",
                age=user.age,
                gender=user.gender,
                height=user.height,
                weight=user.weight,
                goal=user.goal or "maintain",
                activity_level=user.activity_level or "moderate",
                dietary_restrictions=getattr(user, 'dietary_restrictions', []),
                health_conditions=getattr(user, 'health_conditions', []),
                preferences=getattr(user, 'preferences', {})
            )
        except Exception:
            return self._create_default_user_context(user_id)
    
    def _get_nutrition_context(self, user_id: str, nutrition_service: NutritionService, analytics_service: AnalyticsService, db: Session) -> NutritionContext:
        """Get nutrition context"""
        try:
            today = datetime.utcnow().date()
            daily_totals = nutrition_service.get_daily_macro_totals(user_id, today)

            # Get real macro targets from analytics service
            daily_calorie_goal = 2000
            daily_protein_goal = 150
            try:
                macro_targets = analytics_service.get_macro_targets(user_id)
                if isinstance(macro_targets, dict):
                    daily_calorie_goal = macro_targets.get("calories", 2000) or 2000
                    daily_protein_goal = macro_targets.get("protein", 150) or 150
                elif hasattr(macro_targets, 'calories'):
                    daily_calorie_goal = macro_targets.calories or 2000
                    daily_protein_goal = macro_targets.protein or 150
            except Exception:
                pass

            # get_meals is async
            import asyncio
            try:
                loop = asyncio.get_event_loop()
                recent_meals, _ = loop.run_until_complete(
                    nutrition_service.get_meals(user_id=user_id, limit=20, offset=0)
                ) if not loop.is_running() else ([], 0)
            except Exception:
                recent_meals = []

            common_foods = self._analyze_common_foods(recent_meals)
            last_meal_time = recent_meals[0].created_at if recent_meals else None
            week_ago = today - timedelta(days=7)
            macro_adherence = self._calculate_macro_adherence(
                user_id, nutrition_service, week_ago, today, daily_calorie_goal
            )

            return NutritionContext(
                today_calories=daily_totals.total_calories,
                today_protein=daily_totals.total_protein,
                today_carbs=daily_totals.total_carbs,
                today_fat=daily_totals.total_fat,
                today_fiber=daily_totals.total_fiber,
                daily_calorie_goal=daily_calorie_goal,
                daily_protein_goal=daily_protein_goal,
                meals_logged_today=daily_totals.meal_count,
                last_meal_time=last_meal_time,
                common_foods=common_foods,
                macro_adherence_week=macro_adherence,
                nutrition_patterns={}
            )
        except Exception:
            return self._create_default_nutrition_context()
    
    def _get_workout_context(self, user_id: str, workout_service: WorkoutService, user_context: "UserContext") -> WorkoutContext:
        """Get workout context"""
        try:
            import asyncio
            try:
                loop = asyncio.get_event_loop()
                recent_workouts, _ = loop.run_until_complete(
                    workout_service.get_workouts(user_id=user_id, limit=10, offset=0)
                ) if not loop.is_running() else ([], 0)
            except Exception:
                recent_workouts = []

            last_workout_date = recent_workouts[0].date if recent_workouts else None
            last_workout_type = None
            if recent_workouts:
                name_lower = recent_workouts[0].name.lower()
                last_workout_type = "cardio" if any(w in name_lower for w in ["cardio", "run", "bike", "swim"]) else "strength"

            week_start = datetime.utcnow().date() - timedelta(days=datetime.utcnow().weekday())
            workouts_this_week = len([w for w in recent_workouts if w.date >= week_start])
            workout_streak = self._calculate_workout_streak(recent_workouts)
            favorite_exercises = self._analyze_favorite_exercises(recent_workouts)
            recent_muscle_groups = self._analyze_recent_muscle_groups(recent_workouts)
            avg_duration = sum(w.duration for w in recent_workouts[:5]) // 5 if recent_workouts else 60

            # Derive workout frequency goal from user's fitness goal
            goal = user_context.goal if user_context else "maintain"
            if goal in ["build_muscle", "gain_weight"]:
                workout_frequency_goal = 4  # More frequent for muscle building
            elif goal == "lose_weight":
                workout_frequency_goal = 4  # Cardio + strength for weight loss
            else:
                workout_frequency_goal = 3  # Maintenance default

            return WorkoutContext(
                last_workout_date=last_workout_date,
                last_workout_type=last_workout_type,
                workouts_this_week=workouts_this_week,
                workout_streak=workout_streak,
                favorite_exercises=favorite_exercises,
                recent_muscle_groups=recent_muscle_groups,
                workout_frequency_goal=workout_frequency_goal,
                average_workout_duration=avg_duration,
                workout_patterns={}
            )
        except Exception:
            return self._create_default_workout_context()
    
    def _get_medicine_context(self, user_id: str, medicine_service: MedicineService) -> MedicineContext:
        """Get medicine context"""
        try:
            import asyncio
            try:
                loop = asyncio.get_event_loop()
                active_medicines_data, _ = loop.run_until_complete(
                    medicine_service.get_medicines(user_id=user_id, is_active=True)
                ) if not loop.is_running() else ([], 0)
            except Exception:
                active_medicines_data = []

            active_medicines = [
                {"name": med.name, "dosage": med.dosage,
                 "frequency": med.frequency, "timing": med.timing_with_meals}
                for med in active_medicines_data
            ]

            try:
                adherence_stats = medicine_service.get_adherence_statistics(user_id)
                adherence_rate = adherence_stats.get("overall_adherence_rate", 0.0) if isinstance(adherence_stats, dict) else 0.0
            except Exception:
                adherence_rate = 0.0

            try:
                upcoming_reminders_data = medicine_service.get_upcoming_reminders(user_id, limit=5)
                upcoming_reminders = [
                    {"medicine_name": r.medicine.name, "scheduled_time": r.scheduled_time, "status": r.status}
                    for r in upcoming_reminders_data
                ]
            except Exception:
                upcoming_reminders = []

            return MedicineContext(
                active_medicines=active_medicines,
                adherence_rate=adherence_rate,
                missed_doses_today=0,
                upcoming_reminders=upcoming_reminders,
                medicine_interactions=[],
                supplement_gaps=[]
            )
        except Exception:
            return self._create_default_medicine_context()
    
    def _get_conversation_context(self, session_id: str) -> ConversationContext:
        """Get conversation context"""
        # This would integrate with Redis memory manager
        return ConversationContext(
            session_id=session_id,
            conversation_history=[],
            current_topic=None,
            pending_questions=[],
            user_mood=None,
            conversation_style="friendly",
            last_interaction=datetime.utcnow()
        )
    
    def generate_contextual_response_hints(self, context: Dict[str, Any], user_input: str) -> Dict[str, Any]:
        """Generate hints for contextual AI responses"""
        hints = {
            "personalization": [],
            "suggestions": [],
            "warnings": [],
            "encouragement": [],
            "follow_ups": []
        }
        
        user_ctx = context["user"]
        nutrition_ctx = context["nutrition"]
        workout_ctx = context["workout"]
        medicine_ctx = context["medicine"]
        
        # Personalization hints
        hints["personalization"].append(f"User's name is {user_ctx.name}")
        hints["personalization"].append(f"User's goal is {user_ctx.goal}")
        
        # Nutrition-based suggestions
        if nutrition_ctx.today_protein < nutrition_ctx.daily_protein_goal * 0.7:
            hints["suggestions"].append("User is low on protein today - suggest protein-rich foods")
        
        if nutrition_ctx.meals_logged_today == 0 and datetime.utcnow().hour > 10:
            hints["suggestions"].append("User hasn't logged any meals today - encourage logging")
        
        # Workout-based suggestions
        if workout_ctx.last_workout_date:
            days_since_workout = (datetime.utcnow().date() - workout_ctx.last_workout_date).days
            if days_since_workout > 3:
                hints["suggestions"].append("User hasn't worked out in a few days - gentle encouragement")
        
        # Medicine adherence
        if medicine_ctx.adherence_rate < 0.8:
            hints["warnings"].append("User has low medicine adherence - be supportive")
        
        # Encouragement based on progress
        if workout_ctx.workout_streak > 5:
            hints["encouragement"].append(f"Celebrate {workout_ctx.workout_streak}-day workout streak")
        
        if nutrition_ctx.macro_adherence_week > 0.8:
            hints["encouragement"].append("Praise good nutrition consistency this week")
        
        return hints
    
    def _create_default_user_context(self, user_id: str) -> UserContext:
        """Create default user context"""
        return UserContext(
            user_id=user_id,
            name="User",
            age=None,
            gender=None,
            height=None,
            weight=None,
            goal="maintain",
            activity_level="moderate",
            dietary_restrictions=[],
            health_conditions=[],
            preferences={}
        )
    
    def _create_default_nutrition_context(self) -> NutritionContext:
        """Create default nutrition context"""
        return NutritionContext(
            today_calories=0,
            today_protein=0,
            today_carbs=0,
            today_fat=0,
            today_fiber=0,
            daily_calorie_goal=2000,
            daily_protein_goal=150,
            meals_logged_today=0,
            last_meal_time=None,
            common_foods=[],
            macro_adherence_week=0.0,
            nutrition_patterns={}
        )
    
    def _create_default_workout_context(self) -> WorkoutContext:
        """Create default workout context"""
        return WorkoutContext(
            last_workout_date=None,
            last_workout_type=None,
            workouts_this_week=0,
            workout_streak=0,
            favorite_exercises=[],
            recent_muscle_groups=[],
            workout_frequency_goal=3,  # Conservative default - overridden when user context is available
            average_workout_duration=60,
            workout_patterns={}
        )
    
    def _create_default_medicine_context(self) -> MedicineContext:
        """Create default medicine context"""
        return MedicineContext(
            active_medicines=[],
            adherence_rate=0.0,
            missed_doses_today=0,
            upcoming_reminders=[],
            medicine_interactions=[],
            supplement_gaps=[]
        )
    
    def _analyze_common_foods(self, meals: List) -> List[str]:
        """Analyze common foods from recent meals"""
        food_count = {}
        for meal in meals:
            meal_name = meal.name.lower()
            words = meal_name.split()
            for word in words:
                if len(word) > 3:  # Skip short words
                    food_count[word] = food_count.get(word, 0) + 1
        
        # Return top 5 most common foods
        return sorted(food_count.keys(), key=lambda x: food_count[x], reverse=True)[:5]
    
    def _calculate_macro_adherence(self, user_id: str, nutrition_service: NutritionService, start_date: date, end_date: date, calorie_goal: float = 2000) -> float:
        """Calculate macro adherence - % of logged days where calories were within 15% of real goal"""
        try:
            days_checked = 0
            days_on_target = 0
            current = start_date

            while current <= end_date:
                try:
                    daily = nutrition_service.get_daily_macro_totals(user_id, current)
                    if daily.meal_count > 0:
                        days_checked += 1
                        if calorie_goal > 0:
                            ratio = daily.total_calories / calorie_goal
                            if 0.85 <= ratio <= 1.15:
                                days_on_target += 1
                except Exception:
                    pass
                current += timedelta(days=1)

            if days_checked == 0:
                return 0.0
            return round(days_on_target / days_checked, 2)

        except Exception:
            return 0.0
    
    def _calculate_workout_streak(self, workouts: List) -> int:
        """Calculate current workout streak"""
        if not workouts:
            return 0
        
        streak = 0
        current_date = datetime.utcnow().date()
        
        for workout in sorted(workouts, key=lambda x: x.date, reverse=True):
            if (current_date - workout.date).days <= streak + 1:
                streak += 1
                current_date = workout.date
            else:
                break
        
        return streak
    
    def _analyze_favorite_exercises(self, workouts: List) -> List[str]:
        """Analyze favorite exercises from recent workouts"""
        exercise_count = {}
        
        for workout in workouts:
            for exercise in workout.exercises:
                exercise_count[exercise.name] = exercise_count.get(exercise.name, 0) + 1
        
        return sorted(exercise_count.keys(), key=lambda x: exercise_count[x], reverse=True)[:5]
    
    def _analyze_recent_muscle_groups(self, workouts: List) -> List[str]:
        """Analyze recently worked muscle groups from workout names and exercises"""
        recent_workouts = workouts[:5]
        muscle_groups = []

        for workout in recent_workouts:
            name_lower = workout.name.lower()
            # Detect from workout name
            if any(ex in name_lower for ex in ["leg", "squat", "lunge", "hamstring", "calf"]):
                muscle_groups.append("legs")
            elif any(ex in name_lower for ex in ["chest", "bench", "push", "pec"]):
                muscle_groups.append("chest")
            elif any(ex in name_lower for ex in ["back", "pull", "row", "lat"]):
                muscle_groups.append("back")
            elif any(ex in name_lower for ex in ["shoulder", "press", "delt"]):
                muscle_groups.append("shoulders")
            elif any(ex in name_lower for ex in ["arm", "curl", "tricep", "bicep"]):
                muscle_groups.append("arms")
            # Also check exercise names
            for exercise in workout.exercises:
                ex_lower = exercise.name.lower()
                if any(w in ex_lower for w in ["squat", "lunge", "deadlift", "leg"]):
                    muscle_groups.append("legs")
                elif any(w in ex_lower for w in ["bench", "chest", "fly"]):
                    muscle_groups.append("chest")
                elif any(w in ex_lower for w in ["row", "pulldown", "pull-up"]):
                    muscle_groups.append("back")

        return list(set(muscle_groups))