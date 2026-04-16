"""Proactive suggestion engine - analyzes user data and generates actionable insights"""
from typing import Dict, List, Optional, Any
from datetime import datetime, date, timedelta
from dataclasses import dataclass
from enum import Enum


class SuggestionType(Enum):
    NUTRITION = "nutrition"
    WORKOUT = "workout"
    MEDICINE = "medicine"
    RECOVERY = "recovery"
    GOAL = "goal"


class SuggestionPriority(Enum):
    HIGH = "high"      # Needs attention now
    MEDIUM = "medium"  # Worth mentioning
    LOW = "low"        # Nice to know


@dataclass
class Suggestion:
    type: SuggestionType
    priority: SuggestionPriority
    message: str
    action: Optional[str] = None  # What the user could do about it


class SuggestionEngine:
    """Analyzes user context and generates proactive, personalized suggestions"""

    def generate_suggestions(self, context: Dict[str, Any]) -> List[Suggestion]:
        """Generate all relevant suggestions from current context"""
        suggestions = []

        suggestions.extend(self._nutrition_suggestions(context))
        suggestions.extend(self._workout_suggestions(context))
        suggestions.extend(self._medicine_suggestions(context))
        suggestions.extend(self._recovery_suggestions(context))
        suggestions.extend(self._goal_suggestions(context))

        # Sort by priority: HIGH first
        priority_order = {
            SuggestionPriority.HIGH: 0,
            SuggestionPriority.MEDIUM: 1,
            SuggestionPriority.LOW: 2
        }
        suggestions.sort(key=lambda s: priority_order[s.priority])

        return suggestions

    def format_for_agent(self, suggestions: List[Suggestion], max_suggestions: int = 3) -> str:
        """Format top suggestions as a string for the agent to include in response"""
        if not suggestions:
            return ""

        top = suggestions[:max_suggestions]
        lines = []
        for s in top:
            icon = "🔴" if s.priority == SuggestionPriority.HIGH else "🟡" if s.priority == SuggestionPriority.MEDIUM else "🟢"
            lines.append(f"{icon} {s.message}")
            if s.action:
                lines.append(f"   → {s.action}")

        return "\n".join(lines)

    # -------------------------------------------------------------------------
    # Nutrition Suggestions
    # -------------------------------------------------------------------------

    def _nutrition_suggestions(self, context: Dict[str, Any]) -> List[Suggestion]:
        suggestions = []
        nutrition = context.get("nutrition")
        user = context.get("user")
        if not nutrition or not user:
            return suggestions

        hour = datetime.utcnow().hour
        protein_pct = nutrition.today_protein / nutrition.daily_protein_goal if nutrition.daily_protein_goal > 0 else 1
        calorie_pct = nutrition.today_calories / nutrition.daily_calorie_goal if nutrition.daily_calorie_goal > 0 else 1

        # No meals logged and it's past 10am
        if nutrition.meals_logged_today == 0 and hour >= 10:
            suggestions.append(Suggestion(
                type=SuggestionType.NUTRITION,
                priority=SuggestionPriority.HIGH,
                message="You haven't logged any meals today yet.",
                action="Tell me what you've eaten and I'll log it for you."
            ))

        # Low protein
        if protein_pct < 0.5 and hour >= 14:
            remaining = round(nutrition.daily_protein_goal - nutrition.today_protein)
            suggestions.append(Suggestion(
                type=SuggestionType.NUTRITION,
                priority=SuggestionPriority.HIGH,
                message=f"You're {remaining}g short on protein today ({round(nutrition.today_protein)}g/{round(nutrition.daily_protein_goal)}g).",
                action="Add a high-protein snack like Greek yogurt, eggs, or a protein shake."
            ))
        elif protein_pct < 0.75 and hour >= 16:
            remaining = round(nutrition.daily_protein_goal - nutrition.today_protein)
            suggestions.append(Suggestion(
                type=SuggestionType.NUTRITION,
                priority=SuggestionPriority.MEDIUM,
                message=f"Protein is a bit low - {remaining}g still to go.",
                action="Consider a protein-rich dinner to hit your goal."
            ))

        # Low fiber
        if nutrition.today_fiber < 15 and hour >= 15:
            suggestions.append(Suggestion(
                type=SuggestionType.NUTRITION,
                priority=SuggestionPriority.MEDIUM,
                message=f"Only {round(nutrition.today_fiber)}g fiber logged today (goal: 25g).",
                action="Add vegetables, legumes, or fruit to boost fiber."
            ))

        # Over calories
        if calorie_pct > 1.1 and user.goal in ["lose_weight"]:
            over = round(nutrition.today_calories - nutrition.daily_calorie_goal)
            suggestions.append(Suggestion(
                type=SuggestionType.NUTRITION,
                priority=SuggestionPriority.MEDIUM,
                message=f"You're {over} calories over your goal today.",
                action="Keep dinner light - focus on vegetables and lean protein."
            ))

        # Under calories for muscle building
        if calorie_pct < 0.7 and user.goal in ["build_muscle", "gain_weight"] and hour >= 18:
            under = round(nutrition.daily_calorie_goal - nutrition.today_calories)
            suggestions.append(Suggestion(
                type=SuggestionType.NUTRITION,
                priority=SuggestionPriority.MEDIUM,
                message=f"You're {under} calories under your goal - important for muscle building.",
                action="Add a calorie-dense snack like nuts, peanut butter, or a mass shake."
            ))

        # Good nutrition adherence - positive reinforcement
        if nutrition.macro_adherence_week > 0.85:
            suggestions.append(Suggestion(
                type=SuggestionType.NUTRITION,
                priority=SuggestionPriority.LOW,
                message=f"Great nutrition consistency this week - {round(nutrition.macro_adherence_week * 100)}% adherence!",
                action=None
            ))

        return suggestions

    # -------------------------------------------------------------------------
    # Workout Suggestions
    # -------------------------------------------------------------------------

    def _workout_suggestions(self, context: Dict[str, Any]) -> List[Suggestion]:
        suggestions = []
        workout = context.get("workout")
        user = context.get("user")
        if not workout or not user:
            return suggestions

        today = date.today()

        # Days since last workout
        if workout.last_workout_date:
            days_since = (today - workout.last_workout_date).days
            if days_since >= 4:
                suggestions.append(Suggestion(
                    type=SuggestionType.WORKOUT,
                    priority=SuggestionPriority.HIGH,
                    message=f"It's been {days_since} days since your last workout.",
                    action="Even a 20-minute session keeps momentum going. Want me to suggest a quick workout?"
                ))
            elif days_since == 3:
                suggestions.append(Suggestion(
                    type=SuggestionType.WORKOUT,
                    priority=SuggestionPriority.MEDIUM,
                    message="3 days since your last workout - good recovery time.",
                    action="Ready to get back at it? Tell me what you're planning."
                ))
        else:
            suggestions.append(Suggestion(
                type=SuggestionType.WORKOUT,
                priority=SuggestionPriority.MEDIUM,
                message="No workouts logged yet.",
                action="Tell me about your workout and I'll log it for you."
            ))

        # Workout frequency vs goal
        if workout.workouts_this_week < workout.workout_frequency_goal:
            remaining = workout.workout_frequency_goal - workout.workouts_this_week
            days_left_in_week = 6 - today.weekday()
            if days_left_in_week <= remaining:
                suggestions.append(Suggestion(
                    type=SuggestionType.WORKOUT,
                    priority=SuggestionPriority.HIGH,
                    message=f"Need {remaining} more workout(s) this week to hit your goal - only {days_left_in_week} days left.",
                    action="Plan your remaining sessions now to stay on track."
                ))

        # Muscle group imbalance - check if same group worked too many times
        if workout.recent_muscle_groups:
            from collections import Counter
            group_counts = Counter(workout.recent_muscle_groups)
            for group, count in group_counts.items():
                if count >= 3:
                    suggestions.append(Suggestion(
                        type=SuggestionType.WORKOUT,
                        priority=SuggestionPriority.MEDIUM,
                        message=f"You've trained {group} {count} times recently - consider a rest day for it.",
                        action="Focus on a different muscle group or do active recovery."
                    ))

        # Streak celebration
        if workout.workout_streak >= 7:
            suggestions.append(Suggestion(
                type=SuggestionType.WORKOUT,
                priority=SuggestionPriority.LOW,
                message=f"🔥 {workout.workout_streak}-day workout streak! Incredible consistency.",
                action=None
            ))
        elif workout.workout_streak >= 3:
            suggestions.append(Suggestion(
                type=SuggestionType.WORKOUT,
                priority=SuggestionPriority.LOW,
                message=f"Nice {workout.workout_streak}-day streak going - keep it up!",
                action=None
            ))

        return suggestions

    # -------------------------------------------------------------------------
    # Medicine Suggestions
    # -------------------------------------------------------------------------

    def _medicine_suggestions(self, context: Dict[str, Any]) -> List[Suggestion]:
        suggestions = []
        medicine = context.get("medicine")
        if not medicine:
            return suggestions

        # Low adherence
        if medicine.adherence_rate > 0 and medicine.adherence_rate < 0.7:
            suggestions.append(Suggestion(
                type=SuggestionType.MEDICINE,
                priority=SuggestionPriority.HIGH,
                message=f"Medicine adherence is at {round(medicine.adherence_rate * 100)}% - below the recommended 80%.",
                action="Try setting a consistent time each day. I can adjust your reminder schedule."
            ))

        # Missed doses today
        if medicine.missed_doses_today > 0:
            suggestions.append(Suggestion(
                type=SuggestionType.MEDICINE,
                priority=SuggestionPriority.HIGH,
                message=f"You've missed {medicine.missed_doses_today} dose(s) today.",
                action="Check your upcoming reminders and take any missed doses if still appropriate."
            ))

        # Upcoming reminders
        if medicine.upcoming_reminders:
            next_reminder = medicine.upcoming_reminders[0]
            suggestions.append(Suggestion(
                type=SuggestionType.MEDICINE,
                priority=SuggestionPriority.LOW,
                message=f"Upcoming: {next_reminder.get('medicine_name', 'medicine')} reminder soon.",
                action=None
            ))

        return suggestions

    # -------------------------------------------------------------------------
    # Recovery Suggestions
    # -------------------------------------------------------------------------

    def _recovery_suggestions(self, context: Dict[str, Any]) -> List[Suggestion]:
        suggestions = []
        workout = context.get("workout")
        if not workout:
            return suggestions

        # High workout frequency - suggest recovery
        if workout.workouts_this_week >= 6:
            suggestions.append(Suggestion(
                type=SuggestionType.RECOVERY,
                priority=SuggestionPriority.MEDIUM,
                message="6+ workouts this week - your body needs recovery time.",
                action="Consider an active recovery day: light walk, stretching, or yoga."
            ))

        # Long average duration
        if workout.average_workout_duration > 90:
            suggestions.append(Suggestion(
                type=SuggestionType.RECOVERY,
                priority=SuggestionPriority.LOW,
                message=f"Your average workout is {workout.average_workout_duration} min - quite long.",
                action="Ensure you're getting 7-9 hours of sleep for proper recovery."
            ))

        return suggestions

    # -------------------------------------------------------------------------
    # Goal-based Suggestions
    # -------------------------------------------------------------------------

    def _goal_suggestions(self, context: Dict[str, Any]) -> List[Suggestion]:
        suggestions = []
        user = context.get("user")
        nutrition = context.get("nutrition")
        workout = context.get("workout")
        if not user or not nutrition or not workout:
            return suggestions

        goal = user.goal

        if goal == "lose_weight":
            # Check if doing enough cardio
            if workout.last_workout_date:
                recent_types = [workout.last_workout_type] if workout.last_workout_type else []
                if "cardio" not in " ".join(recent_types).lower() and workout.workouts_this_week > 0:
                    suggestions.append(Suggestion(
                        type=SuggestionType.GOAL,
                        priority=SuggestionPriority.LOW,
                        message="For weight loss, mixing in cardio sessions helps with calorie burn.",
                        action="Try adding 1-2 cardio sessions per week alongside strength training."
                    ))

        elif goal == "build_muscle":
            # Check protein is adequate
            if nutrition.daily_protein_goal > 0:
                protein_pct = nutrition.today_protein / nutrition.daily_protein_goal
                if protein_pct < 0.8:
                    suggestions.append(Suggestion(
                        type=SuggestionType.GOAL,
                        priority=SuggestionPriority.MEDIUM,
                        message="Muscle building requires consistent high protein intake.",
                        action=f"Aim for {round(nutrition.daily_protein_goal)}g protein daily - you're at {round(nutrition.today_protein)}g today."
                    ))

        elif goal == "maintain":
            # Check balance
            calorie_pct = nutrition.today_calories / nutrition.daily_calorie_goal if nutrition.daily_calorie_goal > 0 else 1
            if 0.9 <= calorie_pct <= 1.1:
                suggestions.append(Suggestion(
                    type=SuggestionType.GOAL,
                    priority=SuggestionPriority.LOW,
                    message="Calories are right on target today - great balance!",
                    action=None
                ))

        return suggestions
