"""Goal tracking - monitors progress and provides milestone updates"""
from typing import Dict, List, Optional, Any
from datetime import datetime, date, timedelta
from dataclasses import dataclass
from enum import Enum


class GoalStatus(Enum):
    ON_TRACK = "on_track"
    NEEDS_ATTENTION = "needs_attention"
    BEHIND = "behind"
    ACHIEVED = "achieved"


@dataclass
class GoalProgress:
    goal_type: str
    status: GoalStatus
    summary: str
    weekly_trend: str       # "improving", "declining", "stable"
    milestone: Optional[str]  # celebration message if milestone hit
    recommendation: str


class GoalTracker:
    """Tracks progress toward user goals and surfaces milestone updates"""

    def analyze_progress(self, context: Dict[str, Any]) -> GoalProgress:
        """Analyze overall goal progress from context"""
        user = context.get("user")
        nutrition = context.get("nutrition")
        workout = context.get("workout")

        if not user:
            return self._default_progress()

        goal = user.goal

        if goal == "lose_weight":
            return self._track_weight_loss(user, nutrition, workout)
        elif goal == "build_muscle":
            return self._track_muscle_building(user, nutrition, workout)
        elif goal == "gain_weight":
            return self._track_weight_gain(user, nutrition, workout)
        elif goal == "maintain":
            return self._track_maintenance(user, nutrition, workout)
        else:
            return self._default_progress()

    def format_for_agent(self, progress: GoalProgress) -> str:
        """Format goal progress as a string for the agent"""
        status_icon = {
            GoalStatus.ON_TRACK: "✅",
            GoalStatus.NEEDS_ATTENTION: "⚠️",
            GoalStatus.BEHIND: "🔴",
            GoalStatus.ACHIEVED: "🏆"
        }.get(progress.status, "📊")

        lines = [
            f"{status_icon} Goal ({progress.goal_type}): {progress.summary}",
            f"📈 Trend: {progress.weekly_trend}",
            f"💡 {progress.recommendation}"
        ]

        if progress.milestone:
            lines.insert(0, f"🎉 {progress.milestone}")

        return "\n".join(lines)

    # -------------------------------------------------------------------------
    # Goal-specific trackers
    # -------------------------------------------------------------------------

    def _track_weight_loss(self, user, nutrition, workout) -> GoalProgress:
        """Track weight loss goal progress"""
        issues = []
        positives = []

        # Calorie adherence
        if nutrition:
            calorie_pct = nutrition.today_calories / nutrition.daily_calorie_goal if nutrition.daily_calorie_goal > 0 else 1
            if calorie_pct <= 1.05:
                positives.append("calories on target")
            else:
                issues.append(f"{round((calorie_pct - 1) * 100)}% over calorie goal")

            # Protein check (important for preserving muscle during weight loss)
            protein_pct = nutrition.today_protein / nutrition.daily_protein_goal if nutrition.daily_protein_goal > 0 else 1
            if protein_pct >= 0.8:
                positives.append("good protein intake")
            else:
                issues.append("protein too low - risk of muscle loss")

        # Workout frequency
        if workout:
            if workout.workouts_this_week >= 3:
                positives.append(f"{workout.workouts_this_week} workouts this week")
            else:
                issues.append("low workout frequency")

        # Determine status
        if not issues:
            status = GoalStatus.ON_TRACK
            summary = f"On track - {', '.join(positives)}"
            trend = "improving"
        elif len(issues) == 1:
            status = GoalStatus.NEEDS_ATTENTION
            summary = f"Mostly good but: {issues[0]}"
            trend = "stable"
        else:
            status = GoalStatus.BEHIND
            summary = f"Needs work: {'; '.join(issues)}"
            trend = "declining"

        # Milestone check
        milestone = None
        if workout and workout.workout_streak >= 7:
            milestone = f"7-day workout streak! Consistency is key for weight loss."
        elif nutrition and nutrition.macro_adherence_week >= 0.9:
            milestone = "90%+ nutrition adherence this week - excellent discipline!"

        recommendation = self._weight_loss_recommendation(issues, nutrition, workout)

        return GoalProgress(
            goal_type="Weight Loss",
            status=status,
            summary=summary,
            weekly_trend=trend,
            milestone=milestone,
            recommendation=recommendation
        )

    def _track_muscle_building(self, user, nutrition, workout) -> GoalProgress:
        """Track muscle building goal progress"""
        issues = []
        positives = []

        if nutrition:
            # Calories - need surplus for muscle building
            calorie_pct = nutrition.today_calories / nutrition.daily_calorie_goal if nutrition.daily_calorie_goal > 0 else 1
            if calorie_pct >= 0.95:
                positives.append("calorie surplus maintained")
            else:
                issues.append(f"under calories by {round((1 - calorie_pct) * nutrition.daily_calorie_goal)}kcal")

            # Protein - critical for muscle synthesis
            protein_pct = nutrition.today_protein / nutrition.daily_protein_goal if nutrition.daily_protein_goal > 0 else 1
            if protein_pct >= 0.9:
                positives.append(f"strong protein intake ({round(nutrition.today_protein)}g)")
            elif protein_pct >= 0.7:
                issues.append(f"protein slightly low ({round(nutrition.today_protein)}/{round(nutrition.daily_protein_goal)}g)")
            else:
                issues.append(f"protein too low - muscle growth will be limited")

        if workout:
            if workout.workouts_this_week >= 3:
                positives.append(f"{workout.workouts_this_week} strength sessions this week")
            else:
                issues.append("need more training frequency for muscle growth")

        if not issues:
            status = GoalStatus.ON_TRACK
            summary = f"Great muscle building setup - {', '.join(positives)}"
            trend = "improving"
        elif len(issues) <= 1:
            status = GoalStatus.NEEDS_ATTENTION
            summary = f"Good progress but: {issues[0]}"
            trend = "stable"
        else:
            status = GoalStatus.BEHIND
            summary = f"Muscle building compromised: {'; '.join(issues)}"
            trend = "declining"

        milestone = None
        if workout and workout.workout_streak >= 5:
            milestone = f"{workout.workout_streak}-day training streak - muscles are getting the stimulus they need!"

        recommendation = self._muscle_building_recommendation(issues, nutrition, workout)

        return GoalProgress(
            goal_type="Muscle Building",
            status=status,
            summary=summary,
            weekly_trend=trend,
            milestone=milestone,
            recommendation=recommendation
        )

    def _track_weight_gain(self, user, nutrition, workout) -> GoalProgress:
        """Track weight gain goal progress"""
        issues = []
        positives = []

        if nutrition:
            calorie_pct = nutrition.today_calories / nutrition.daily_calorie_goal if nutrition.daily_calorie_goal > 0 else 1
            if calorie_pct >= 1.0:
                positives.append("calorie surplus achieved")
            else:
                under = round(nutrition.daily_calorie_goal - nutrition.today_calories)
                issues.append(f"{under} calories short of surplus goal")

        if not issues:
            status = GoalStatus.ON_TRACK
            summary = f"On track - {', '.join(positives)}"
            trend = "improving"
        else:
            status = GoalStatus.NEEDS_ATTENTION
            summary = f"Calorie surplus needed: {issues[0]}"
            trend = "stable"

        return GoalProgress(
            goal_type="Weight Gain",
            status=status,
            summary=summary,
            weekly_trend=trend,
            milestone=None,
            recommendation="Focus on calorie-dense whole foods: nuts, avocado, whole grains, lean meats."
        )

    def _track_maintenance(self, user, nutrition, workout) -> GoalProgress:
        """Track maintenance goal progress"""
        if nutrition:
            calorie_pct = nutrition.today_calories / nutrition.daily_calorie_goal if nutrition.daily_calorie_goal > 0 else 1
            if 0.9 <= calorie_pct <= 1.1:
                status = GoalStatus.ON_TRACK
                summary = f"Calories balanced at {round(nutrition.today_calories)} kcal"
                trend = "stable"
                recommendation = "Keep up the balanced approach - consistency is everything for maintenance."
            elif calorie_pct > 1.1:
                status = GoalStatus.NEEDS_ATTENTION
                summary = f"Slightly over maintenance calories today"
                trend = "stable"
                recommendation = "Balance with a lighter meal or extra activity tomorrow."
            else:
                status = GoalStatus.NEEDS_ATTENTION
                summary = "Under maintenance calories - may cause unintended weight loss"
                trend = "stable"
                recommendation = "Add a snack to hit your maintenance target."
        else:
            status = GoalStatus.NEEDS_ATTENTION
            summary = "No nutrition data available"
            trend = "stable"
            recommendation = "Start logging meals to track maintenance progress."

        return GoalProgress(
            goal_type="Maintenance",
            status=status,
            summary=summary,
            weekly_trend=trend,
            milestone=None,
            recommendation=recommendation
        )

    # -------------------------------------------------------------------------
    # Recommendation helpers
    # -------------------------------------------------------------------------

    def _weight_loss_recommendation(self, issues: List[str], nutrition, workout) -> str:
        if not issues:
            return "Keep up the great work - consistency over weeks is what drives results."
        if "protein too low" in " ".join(issues):
            return "Prioritize protein at every meal to preserve muscle while losing fat."
        if "over calorie" in " ".join(issues):
            return "Focus on high-volume, low-calorie foods: vegetables, lean protein, broth-based soups."
        if "low workout" in " ".join(issues):
            return "Aim for 3-4 sessions per week - even 30-minute walks count toward your deficit."
        return "Small consistent improvements compound over time - focus on one thing at a time."

    def _muscle_building_recommendation(self, issues: List[str], nutrition, workout) -> str:
        if not issues:
            return "You're doing everything right - trust the process and stay consistent."
        if "protein" in " ".join(issues):
            return "Hit your protein goal every day - it's the single most important factor for muscle growth."
        if "calories" in " ".join(issues):
            return "You can't build muscle in a deficit - add calorie-dense foods like nuts, rice, and lean meats."
        if "frequency" in " ".join(issues):
            return "Each muscle group needs 2x/week stimulus for optimal growth - plan your split accordingly."
        return "Focus on progressive overload - add small weight or reps each session."

    def _default_progress(self) -> GoalProgress:
        return GoalProgress(
            goal_type="General Health",
            status=GoalStatus.ON_TRACK,
            summary="Keep logging consistently for better insights",
            weekly_trend="stable",
            milestone=None,
            recommendation="Log your meals and workouts daily for personalized goal tracking."
        )
