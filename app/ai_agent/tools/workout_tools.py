"""Workout tool descriptions and metadata"""

WORKOUT_TOOL_DESCRIPTIONS = {
    "get_exercise_history": {
        "name": "get_exercise_history",
        "description": (
            "Get history for a specific exercise including past weights and sets. "
            "ALWAYS call this before log_workout when user mentions a weighted exercise. "
            "Input: exercise name (e.g. 'squats', 'bench press')."
        ),
        "input_example": "squats",
        "output_example": "📈 History for squats:\n• 2024-01-10: 3 reps @ 100kg, 3 reps @ 100kg\n💡 Last session avg: 100kg → consider trying 102.5kg today"
    },
    "log_workout": {
        "name": "log_workout",
        "description": (
            "Log a workout from natural language. Use after get_exercise_history for weighted exercises. "
            "Input: full workout description."
        ),
        "input_example": "great leg day with weighted squats, lunges, hamstring curls and calf raises",
        "output_example": "✅ Logged strength workout\n💪 4 exercises | ~60 min | ~300 cal\n🎯 Muscles: legs"
    },
    "get_recent_workouts": {
        "name": "get_recent_workouts",
        "description": "Get recent workout history.",
        "input_example": "recent",
        "output_example": "🏋️ Recent workouts:\n• 2024-01-10 - Leg Day (4 exercises, 60 min)"
    },
}
