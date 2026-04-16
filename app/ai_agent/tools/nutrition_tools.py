"""Nutrition tool descriptions and metadata"""

NUTRITION_TOOL_DESCRIPTIONS = {
    "log_meal": {
        "name": "log_meal",
        "description": (
            "Log a meal from natural language. Use when user describes food they ate. "
            "Checks dietary restrictions automatically. Input: full food description."
        ),
        "input_example": "2 egg omelette with 100g roasted chicken breast for breakfast",
        "output_example": "✅ Logged breakfast: eggs, chicken breast\n📊 355 cal | 43g protein | 1g carbs | 19g fat"
    },
    "get_daily_nutrition": {
        "name": "get_daily_nutrition",
        "description": "Get today's nutrition totals and macro progress.",
        "input_example": "today",
        "output_example": "📊 Today's nutrition (3 meals):\n🔥 1450 cal | 🥩 120g protein | 🍞 150g carbs | 🥑 45g fat"
    },
}
