"""
Analytics and reporting service
"""
from datetime import datetime, date, timedelta
from typing import List, Optional, Dict, Any, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func, desc
from uuid import UUID
from collections import defaultdict, Counter

from app.models.user import User, MacroTargets
from app.models.nutrition import Meal
from app.models.workout import Workout, Exercise, ExerciseSet
from app.utils.calculations import MacroCalculator
from app.schemas.analytics import (
    NutritionAnalytics,
    WorkoutAnalytics,
    ProgressTracking,
    StreakAnalysis,
    MacroBreakdown,
    DailyMacroSummary,
    MacroAdherenceStats,
    WorkoutFrequencyStats,
    ExercisePerformance,
    HealthMetrics
)


class AnalyticsService:
    def __init__(self, db: Session):
        self.db = db
        self.macro_calculator = MacroCalculator()

    # Nutrition Analytics
    async def get_nutrition_analytics(
        self,
        user_id: str,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        days: int = 30
    ) -> NutritionAnalytics:
        """Get comprehensive nutrition analytics"""
        
        # Set date range
        if not end_date:
            end_date = date.today()
        if not start_date:
            start_date = end_date - timedelta(days=days)
        
        user = self.db.query(User).filter(User.id == UUID(user_id)).first()
        if not user:
            raise ValueError("User not found")
        
        # Get user's macro targets
        macro_targets = self.db.query(MacroTargets).filter(
            MacroTargets.user_id == UUID(user_id)
        ).first()
        
        if not macro_targets:
            # Calculate default targets
            bmr = self.macro_calculator.calculate_bmr(user)
            tdee = self.macro_calculator.calculate_tdee(bmr, user.activity_level)
            goal_macros = self.macro_calculator.calculate_goal_macros(tdee, user.goal)
            
            target_breakdown = MacroBreakdown(
                calories=goal_macros['calories'],
                protein=goal_macros['protein'],
                carbs=goal_macros['carbs'],
                fat=goal_macros['fat'],
                fiber=25.0,
                sugar=50.0
            )
        else:
            target_breakdown = MacroBreakdown(
                calories=float(macro_targets.calories),
                protein=float(macro_targets.protein),
                carbs=float(macro_targets.carbs),
                fat=float(macro_targets.fat),
                fiber=float(macro_targets.fiber or 25),
                sugar=float(macro_targets.sugar or 50)
            )
        
        # Get meals in date range
        meals = self.db.query(Meal).filter(
            Meal.user_id == UUID(user_id),
            Meal.date >= start_date,
            Meal.date <= end_date
        ).order_by(Meal.date).all()
        
        # Calculate daily summaries
        daily_summaries = []
        daily_meals = defaultdict(list)
        
        for meal in meals:
            daily_meals[meal.date].append(meal)
        
        # Generate daily summaries
        current_date = start_date
        while current_date <= end_date:
            day_meals = daily_meals.get(current_date, [])
            
            actual_breakdown = MacroBreakdown(
                calories=sum(meal.calories for meal in day_meals),
                protein=sum(meal.protein for meal in day_meals),
                carbs=sum(meal.carbs for meal in day_meals),
                fat=sum(meal.fat for meal in day_meals),
                fiber=sum(meal.fiber or 0 for meal in day_meals),
                sugar=sum(meal.sugar or 0 for meal in day_meals)
            )
            
            # Calculate adherence percentage
            adherence = self._calculate_adherence_percentage(actual_breakdown, target_breakdown)
            
            daily_summaries.append(DailyMacroSummary(
                date=current_date,
                actual=actual_breakdown,
                target=target_breakdown,
                adherence_percentage=adherence,
                meal_count=len(day_meals)
            ))
            
            current_date += timedelta(days=1)
        
        # Calculate period summary
        total_calories = sum(s.actual.calories for s in daily_summaries)
        total_meals = sum(s.meal_count for s in daily_summaries)
        avg_daily_calories = total_calories / len(daily_summaries) if daily_summaries else 0
        
        period_summary = {
            "total_meals": total_meals,
            "total_calories": total_calories,
            "average_daily_calories": round(avg_daily_calories, 1),
            "days_analyzed": len(daily_summaries),
            "days_with_meals": sum(1 for s in daily_summaries if s.meal_count > 0)
        }
        
        # Calculate macro trends (7-day moving averages)
        macro_trends = self._calculate_macro_trends(daily_summaries)
        
        # Calculate adherence stats
        adherence_stats = self._calculate_adherence_stats(daily_summaries)
        
        # Analyze meal timing patterns
        meal_timing_patterns = self._analyze_meal_timing_patterns(meals)
        
        # Calculate calorie distribution by meal type
        calorie_distribution = self._calculate_calorie_distribution(meals)
        
        # Nutrient analysis
        nutrient_analysis = self._analyze_nutrients(daily_summaries, target_breakdown)
        
        return NutritionAnalytics(
            period_summary=period_summary,
            daily_summaries=daily_summaries,
            macro_trends=macro_trends,
            adherence_stats=adherence_stats,
            meal_timing_patterns=meal_timing_patterns,
            calorie_distribution=calorie_distribution,
            nutrient_analysis=nutrient_analysis
        )

    # Workout Analytics
    async def get_workout_analytics(
        self,
        user_id: str,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        days: int = 30
    ) -> WorkoutAnalytics:
        """Get comprehensive workout analytics"""
        
        # Set date range
        if not end_date:
            end_date = date.today()
        if not start_date:
            start_date = end_date - timedelta(days=days)
        
        # Get workouts in date range
        workouts = self.db.query(Workout).filter(
            Workout.user_id == UUID(user_id),
            Workout.date >= start_date,
            Workout.date <= end_date
        ).order_by(Workout.date).all()
        
        # Calculate frequency stats
        frequency_stats = self._calculate_workout_frequency_stats(workouts, start_date, end_date)
        
        # Analyze exercise performance
        performance_trends = await self._analyze_exercise_performance(user_id, start_date, end_date)
        
        # Duration analysis
        duration_analysis = self._analyze_workout_duration(workouts)
        
        # Calorie analysis
        calorie_analysis = self._analyze_workout_calories(workouts)
        
        # Exercise variety analysis
        exercise_variety = self._analyze_exercise_variety(workouts)
        
        # Strength progression analysis
        strength_progression = await self._analyze_strength_progression(user_id, start_date, end_date)
        
        # Workout consistency analysis
        workout_consistency = self._analyze_workout_consistency(workouts, start_date, end_date)
        
        return WorkoutAnalytics(
            frequency_stats=frequency_stats,
            performance_trends=performance_trends,
            duration_analysis=duration_analysis,
            calorie_analysis=calorie_analysis,
            exercise_variety=exercise_variety,
            strength_progression=strength_progression,
            workout_consistency=workout_consistency
        )

    # Progress Tracking
    async def get_progress_tracking(
        self,
        user_id: str,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        days: int = 90
    ) -> ProgressTracking:
        """Get progress tracking analytics"""
        
        # Set date range
        if not end_date:
            end_date = date.today()
        if not start_date:
            start_date = end_date - timedelta(days=days)
        
        # Weight progression (placeholder - would need weight tracking model)
        weight_progression = []
        
        # Strength gains analysis
        strength_gains = await self._analyze_strength_gains(user_id, start_date, end_date)
        
        # Endurance improvements (placeholder)
        endurance_improvements = []
        
        # Body measurements (placeholder)
        body_measurements = []
        
        # Performance metrics
        performance_metrics = await self._calculate_performance_metrics(user_id, start_date, end_date)
        
        return ProgressTracking(
            weight_progression=weight_progression,
            strength_gains=strength_gains,
            endurance_improvements=endurance_improvements,
            body_measurements=body_measurements,
            performance_metrics=performance_metrics
        )

    # Streak Analysis
    async def get_streak_analysis(
        self,
        user_id: str,
        activity_type: str = "workout",
        days: int = 365
    ) -> StreakAnalysis:
        """Get streak analysis for workouts or nutrition"""
        
        end_date = date.today()
        start_date = end_date - timedelta(days=days)
        
        if activity_type == "workout":
            # Get workout dates
            workout_dates = self.db.query(func.date(Workout.date)).filter(
                Workout.user_id == UUID(user_id),
                Workout.date >= start_date,
                Workout.date <= end_date
            ).distinct().all()
            
            activity_dates = [d[0] for d in workout_dates]
        else:
            # Get meal dates
            meal_dates = self.db.query(func.date(Meal.date)).filter(
                Meal.user_id == UUID(user_id),
                Meal.date >= start_date,
                Meal.date <= end_date
            ).distinct().all()
            
            activity_dates = [d[0] for d in meal_dates]
        
        # Calculate streaks
        current_streak, longest_streak, streak_history = self._calculate_streaks(activity_dates, end_date)
        
        # Analyze streak breakdown reasons (placeholder)
        streak_breakdown_reasons = {"rest_day": 5, "missed": 3, "travel": 2}
        
        # Calculate consistency score
        total_days = (end_date - start_date).days + 1
        active_days = len(activity_dates)
        consistency_score = (active_days / total_days) * 100 if total_days > 0 else 0
        
        return StreakAnalysis(
            current_streak=current_streak,
            longest_streak=longest_streak,
            streak_history=streak_history,
            streak_breakdown_reasons=streak_breakdown_reasons,
            consistency_score=round(consistency_score, 1)
        )

    # Health Data Integration
    async def get_current_macro_targets(self, user_id: str) -> Dict[str, Any]:
        """Get current macro targets for user"""
        user = self.db.query(User).filter(User.id == UUID(user_id)).first()
        if not user:
            raise ValueError("User not found")
        
        macro_targets = self.db.query(MacroTargets).filter(
            MacroTargets.user_id == UUID(user_id)
        ).first()
        
        if macro_targets:
            return {
                "user_id": str(user.id),
                "calories": macro_targets.calories,
                "protein": macro_targets.protein,
                "carbs": macro_targets.carbs,
                "fat": macro_targets.fat,
                "fiber": macro_targets.fiber,
                "sugar": macro_targets.sugar,
                "created_at": macro_targets.created_at,
                "updated_at": macro_targets.updated_at
            }
        
        # Calculate default targets
        bmr = self.macro_calculator.calculate_bmr(user)
        tdee = self.macro_calculator.calculate_tdee(bmr, user.activity_level)
        goal_macros = self.macro_calculator.calculate_goal_macros(tdee, user.goal)
        
        return {
            "user_id": str(user.id),
            "calories": int(goal_macros['calories']),
            "protein": int(goal_macros['protein']),
            "carbs": int(goal_macros['carbs']),
            "fat": int(goal_macros['fat']),
            "fiber": 25,
            "sugar": 50,
            "bmr": round(bmr, 1),
            "tdee": round(tdee, 1),
            "calculated": True
        }

    async def recalculate_macro_targets(self, user_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
        """Recalculate macro targets with updated user data"""
        user = self.db.query(User).filter(User.id == UUID(user_id)).first()
        if not user:
            raise ValueError("User not found")
        
        # Update user data if provided
        if updates:
            for field, value in updates.items():
                if hasattr(user, field):
                    setattr(user, field, value)
        
        # Recalculate
        bmr = self.macro_calculator.calculate_bmr(user)
        tdee = self.macro_calculator.calculate_tdee(bmr, user.activity_level)
        goal_macros = self.macro_calculator.calculate_goal_macros(tdee, user.goal)
        
        # Update or create macro targets
        macro_targets = self.db.query(MacroTargets).filter(
            MacroTargets.user_id == UUID(user_id)
        ).first()
        
        if macro_targets:
            macro_targets.calories = int(goal_macros['calories'])
            macro_targets.protein = int(goal_macros['protein'])
            macro_targets.carbs = int(goal_macros['carbs'])
            macro_targets.fat = int(goal_macros['fat'])
            macro_targets.updated_at = datetime.utcnow()
        else:
            macro_targets = MacroTargets(
                user_id=UUID(user_id),
                calories=int(goal_macros['calories']),
                protein=int(goal_macros['protein']),
                carbs=int(goal_macros['carbs']),
                fat=int(goal_macros['fat']),
                fiber=25,
                sugar=50
            )
            self.db.add(macro_targets)
        
        self.db.commit()
        self.db.refresh(macro_targets)
        
        return {
            "user_id": str(user.id),
            "calories": macro_targets.calories,
            "protein": macro_targets.protein,
            "carbs": macro_targets.carbs,
            "fat": macro_targets.fat,
            "fiber": macro_targets.fiber,
            "sugar": macro_targets.sugar,
            "bmr": round(bmr, 1),
            "tdee": round(tdee, 1),
            "updated_at": macro_targets.updated_at
        }

    async def get_health_metrics(self, user_id: str) -> HealthMetrics:
        """Get current health metrics for user"""
        user = self.db.query(User).filter(User.id == UUID(user_id)).first()
        if not user:
            raise ValueError("User not found")
        
        # Calculate BMI
        bmi_data = self.macro_calculator.calculate_bmi(user.weight, user.height)
        
        # Calculate ideal weight range
        weight_range = self.macro_calculator.calculate_ideal_weight_range(user.height, user.gender)
        
        # Estimate body fat
        body_fat_data = self.macro_calculator.calculate_body_fat_estimate(user)
        
        # Calculate water intake recommendation
        water_data = self.macro_calculator.calculate_water_intake_recommendation(user)
        
        # Estimate calories burned (BMR + activity)
        bmr = self.macro_calculator.calculate_bmr(user)
        tdee = self.macro_calculator.calculate_tdee(bmr, user.activity_level)
        
        return HealthMetrics(
            current_weight=user.weight,
            target_weight=weight_range['ideal_weight'],
            bmi=bmi_data['bmi'],
            bmi_category=bmi_data['category'],
            body_fat_estimate=body_fat_data['estimated_body_fat_percentage'],
            water_intake_recommendation=water_data['daily_water_ml'],
            calories_burned_estimate=round(tdee, 1)
        )

    # Helper Methods
    def _calculate_adherence_percentage(self, actual: MacroBreakdown, target: MacroBreakdown) -> float:
        """Calculate overall adherence percentage"""
        if target.calories == 0:
            return 0.0
        
        # Calculate adherence for each macro
        cal_adherence = min(100, (actual.calories / target.calories) * 100) if target.calories > 0 else 0
        protein_adherence = min(100, (actual.protein / target.protein) * 100) if target.protein > 0 else 0
        carbs_adherence = min(100, (actual.carbs / target.carbs) * 100) if target.carbs > 0 else 0
        fat_adherence = min(100, (actual.fat / target.fat) * 100) if target.fat > 0 else 0
        
        # Average adherence (weighted by importance)
        overall_adherence = (cal_adherence * 0.4 + protein_adherence * 0.3 + 
                           carbs_adherence * 0.2 + fat_adherence * 0.1)
        
        return round(overall_adherence, 1)

    def _calculate_macro_trends(self, daily_summaries: List[DailyMacroSummary]) -> Dict[str, List[float]]:
        """Calculate 7-day moving averages for macro trends"""
        if len(daily_summaries) < 7:
            return {}
        
        trends = {
            "calories": [],
            "protein": [],
            "carbs": [],
            "fat": []
        }
        
        for i in range(6, len(daily_summaries)):
            window = daily_summaries[i-6:i+1]
            
            trends["calories"].append(sum(s.actual.calories for s in window) / 7)
            trends["protein"].append(sum(s.actual.protein for s in window) / 7)
            trends["carbs"].append(sum(s.actual.carbs for s in window) / 7)
            trends["fat"].append(sum(s.actual.fat for s in window) / 7)
        
        return trends

    def _calculate_adherence_stats(self, daily_summaries: List[DailyMacroSummary]) -> Dict[str, float]:
        """Calculate adherence statistics"""
        if not daily_summaries:
            return {}
        
        adherence_scores = [s.adherence_percentage for s in daily_summaries]
        days_on_track = sum(1 for score in adherence_scores if score >= 80)
        
        return {
            "overall_adherence": round(sum(adherence_scores) / len(adherence_scores), 1),
            "days_on_track": days_on_track,
            "total_days": len(daily_summaries),
            "adherence_rate": round((days_on_track / len(daily_summaries)) * 100, 1)
        }

    def _analyze_meal_timing_patterns(self, meals: List[Meal]) -> Dict[str, int]:
        """Analyze meal timing patterns"""
        meal_type_counts = Counter(meal.meal_type.value for meal in meals)
        return dict(meal_type_counts)

    def _calculate_calorie_distribution(self, meals: List[Meal]) -> Dict[str, float]:
        """Calculate calorie distribution by meal type"""
        if not meals:
            return {}
        
        total_calories = sum(meal.calories for meal in meals)
        if total_calories == 0:
            return {}
        
        meal_calories = defaultdict(float)
        for meal in meals:
            meal_calories[meal.meal_type.value] += meal.calories
        
        return {
            meal_type: round((calories / total_calories) * 100, 1)
            for meal_type, calories in meal_calories.items()
        }

    def _analyze_nutrients(self, daily_summaries: List[DailyMacroSummary], target: MacroBreakdown) -> Dict[str, Any]:
        """Analyze nutrient intake patterns"""
        if not daily_summaries:
            return {}
        
        avg_fiber = sum(s.actual.fiber or 0 for s in daily_summaries) / len(daily_summaries)
        avg_sugar = sum(s.actual.sugar or 0 for s in daily_summaries) / len(daily_summaries)
        
        return {
            "average_fiber": round(avg_fiber, 1),
            "average_sugar": round(avg_sugar, 1),
            "fiber_target": target.fiber or 25,
            "sugar_target": target.sugar or 50,
            "fiber_adherence": round((avg_fiber / (target.fiber or 25)) * 100, 1),
            "sugar_status": "within_limits" if avg_sugar <= (target.sugar or 50) else "exceeds_limit"
        }

    def _calculate_workout_frequency_stats(
        self, 
        workouts: List[Workout], 
        start_date: date, 
        end_date: date
    ) -> WorkoutFrequencyStats:
        """Calculate workout frequency statistics"""
        total_days = (end_date - start_date).days + 1
        total_workouts = len(workouts)
        workout_days = len(set(workout.date for workout in workouts))
        rest_days = total_days - workout_days
        
        # Calculate average per week
        weeks = total_days / 7
        average_per_week = total_workouts / weeks if weeks > 0 else 0
        
        # Find most/least active days
        day_counts = Counter(workout.date.strftime('%A') for workout in workouts)
        most_active_day = day_counts.most_common(1)[0][0] if day_counts else "None"
        least_active_day = day_counts.most_common()[-1][0] if len(day_counts) > 1 else "None"
        
        return WorkoutFrequencyStats(
            total_workouts=total_workouts,
            average_per_week=round(average_per_week, 1),
            most_active_day=most_active_day,
            least_active_day=least_active_day,
            workout_days=workout_days,
            rest_days=rest_days
        )

    async def _analyze_exercise_performance(
        self, 
        user_id: str, 
        start_date: date, 
        end_date: date
    ) -> List[ExercisePerformance]:
        """Analyze performance for each exercise"""
        # Get all exercises with sets in date range
        exercises_data = self.db.query(
            Exercise.name,
            func.count(ExerciseSet.id).label('total_sets'),
            func.sum(ExerciseSet.reps).label('total_reps'),
            func.sum(ExerciseSet.weight * ExerciseSet.reps).label('total_weight'),
            func.avg(ExerciseSet.weight).label('average_weight'),
            func.max(ExerciseSet.weight).label('max_weight')
        ).join(Workout).join(ExerciseSet).filter(
            Workout.user_id == UUID(user_id),
            Workout.date >= start_date,
            Workout.date <= end_date,
            ExerciseSet.completed == True
        ).group_by(Exercise.name).all()
        
        performance_trends = []
        for exercise_data in exercises_data:
            # Calculate progression (placeholder - would need historical comparison)
            progression_percentage = 0.0  # Would calculate based on historical data
            
            performance_trends.append(ExercisePerformance(
                exercise_name=exercise_data.name,
                total_sets=exercise_data.total_sets or 0,
                total_reps=exercise_data.total_reps or 0,
                total_weight=round(exercise_data.total_weight or 0, 1),
                average_weight=round(exercise_data.average_weight or 0, 1),
                max_weight=round(exercise_data.max_weight or 0, 1),
                progression_percentage=progression_percentage
            ))
        
        return performance_trends

    def _analyze_workout_duration(self, workouts: List[Workout]) -> Dict[str, float]:
        """Analyze workout duration patterns"""
        if not workouts:
            return {}
        
        durations = [workout.duration for workout in workouts]
        
        return {
            "average_duration": round(sum(durations) / len(durations), 1),
            "min_duration": min(durations),
            "max_duration": max(durations),
            "total_duration": sum(durations)
        }

    def _analyze_workout_calories(self, workouts: List[Workout]) -> Dict[str, float]:
        """Analyze workout calorie patterns"""
        if not workouts:
            return {}
        
        calories = [workout.calories for workout in workouts]
        
        return {
            "average_calories": round(sum(calories) / len(calories), 1),
            "min_calories": min(calories),
            "max_calories": max(calories),
            "total_calories": sum(calories)
        }

    def _analyze_exercise_variety(self, workouts: List[Workout]) -> Dict[str, int]:
        """Analyze exercise variety"""
        exercise_counts = Counter()
        
        for workout in workouts:
            for exercise in workout.exercises:
                exercise_counts[exercise.name] += 1
        
        return dict(exercise_counts.most_common(10))  # Top 10 exercises

    async def _analyze_strength_progression(
        self, 
        user_id: str, 
        start_date: date, 
        end_date: date
    ) -> Dict[str, List[float]]:
        """Analyze strength progression over time"""
        # This would require more complex queries to track progression
        # Placeholder implementation
        return {
            "bench_press": [100, 105, 110, 115],
            "squat": [150, 155, 160, 165],
            "deadlift": [180, 185, 190, 195]
        }

    def _analyze_workout_consistency(
        self, 
        workouts: List[Workout], 
        start_date: date, 
        end_date: date
    ) -> Dict[str, Any]:
        """Analyze workout consistency patterns"""
        workout_dates = set(workout.date for workout in workouts)
        total_days = (end_date - start_date).days + 1
        
        return {
            "consistency_percentage": round((len(workout_dates) / total_days) * 100, 1),
            "longest_gap": 0,  # Would calculate actual gaps
            "average_gap": 0,  # Would calculate average rest days
            "most_consistent_week": "Week 1"  # Would analyze weekly patterns
        }

    async def _analyze_strength_gains(
        self, 
        user_id: str, 
        start_date: date, 
        end_date: date
    ) -> List[Dict[str, Any]]:
        """Analyze strength gains over time"""
        # Placeholder implementation
        return [
            {
                "exercise": "Bench Press",
                "start_weight": 100,
                "current_weight": 115,
                "gain_percentage": 15.0,
                "gain_kg": 15
            }
        ]

    async def _calculate_performance_metrics(
        self, 
        user_id: str, 
        start_date: date, 
        end_date: date
    ) -> Dict[str, float]:
        """Calculate overall performance metrics"""
        workouts = self.db.query(Workout).filter(
            Workout.user_id == UUID(user_id),
            Workout.date >= start_date,
            Workout.date <= end_date
        ).all()
        
        if not workouts:
            return {}
        
        total_volume = sum(
            sum(
                sum(set.weight * set.reps for set in exercise.sets if set.completed)
                for exercise in workout.exercises
            )
            for workout in workouts
        )
        
        return {
            "total_volume": round(total_volume, 1),
            "average_workout_volume": round(total_volume / len(workouts), 1),
            "total_workouts": len(workouts),
            "total_duration": sum(workout.duration for workout in workouts)
        }

    def _calculate_streaks(
        self, 
        activity_dates: List[date], 
        end_date: date
    ) -> Tuple[int, int, List[Dict[str, Any]]]:
        """Calculate current and longest streaks"""
        if not activity_dates:
            return 0, 0, []
        
        activity_dates = sorted(set(activity_dates))
        
        # Calculate current streak
        current_streak = 0
        current_date = end_date
        
        while current_date in activity_dates:
            current_streak += 1
            current_date -= timedelta(days=1)
        
        # Calculate longest streak
        longest_streak = 0
        current_run = 0
        streak_history = []
        
        prev_date = None
        for activity_date in activity_dates:
            if prev_date is None or (activity_date - prev_date).days == 1:
                current_run += 1
            else:
                if current_run > 0:
                    streak_history.append({
                        "length": current_run,
                        "start_date": prev_date - timedelta(days=current_run-1),
                        "end_date": prev_date
                    })
                    longest_streak = max(longest_streak, current_run)
                current_run = 1
            
            prev_date = activity_date
        
        # Don't forget the last streak
        if current_run > 0:
            streak_history.append({
                "length": current_run,
                "start_date": prev_date - timedelta(days=current_run-1),
                "end_date": prev_date
            })
            longest_streak = max(longest_streak, current_run)
        
        return current_streak, longest_streak, streak_history[-10:]  # Last 10 streaks