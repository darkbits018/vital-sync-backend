"""Main AI Agent Service using LangChain and Groq - Phase 2 Intelligence Layer"""
import uuid
import asyncio
import json
import re
from typing import Dict, Any, List, Optional
from datetime import datetime, date
from sqlalchemy.orm import Session

from langchain.agents import AgentExecutor, create_react_agent
from langchain.tools import Tool
from langchain_groq import ChatGroq
from langchain.prompts import PromptTemplate

from .config import ai_config
from .memory.redis_memory import RedisMemoryManager
from .memory.learning_memory import LearningMemoryService, SessionTracker
from .intelligence.food_parser import FoodIntelligenceParser
from .intelligence.exercise_parser import ExerciseIntelligenceParser
from .intelligence.medicine_parser import MedicineIntelligenceParser
from .intelligence.context_manager import ContextManager
from .intelligence.suggestion_engine import SuggestionEngine
from .intelligence.goal_tracker import GoalTracker
from app.services.nutrition_service import NutritionService
from app.services.workout_service import WorkoutService
from app.services.medicine_service import MedicineService
from app.services.user_service import UserService
from app.schemas.nutrition import MealCreate
from app.schemas.workout import WorkoutCreate, ExerciseCreate, SetCreate
from app.schemas.medicine import MedicineCreate


class HealthAIAgent:
    """Intelligent Health AI Agent - Phase 2 with Intelligence Layer"""
    
    def __init__(self):
        self.memory_manager = RedisMemoryManager()
        self.llm = self._setup_llm()
        
        # Initialize intelligence parsers
        self.food_parser = FoodIntelligenceParser()
        self.exercise_parser = ExerciseIntelligenceParser()
        self.medicine_parser = MedicineIntelligenceParser()
        self.context_manager = ContextManager()
        self.suggestion_engine = SuggestionEngine()
        self.goal_tracker = GoalTracker()
        
        self.current_db = None
        self.current_user_id = None
    
    def _setup_llm(self) -> ChatGroq:
        """Setup Groq LLM"""
        return ChatGroq(
            groq_api_key=ai_config.groq_api_key,
            model_name=ai_config.groq_model,
            temperature=ai_config.agent_temperature,
            max_tokens=ai_config.agent_max_tokens,
            verbose=ai_config.langchain_verbose
        )
    
    def _create_tools(self, db: Session, user_id: str) -> List[Tool]:
        """Create LangChain tools wired to Phase 2 intelligence parsers"""

        nutrition_service = NutritionService(db)
        workout_service = WorkoutService(db)
        medicine_service = MedicineService(db)
        user_service = UserService(db)

        food_parser = self.food_parser
        exercise_parser = self.exercise_parser
        medicine_parser = self.medicine_parser
        memory_manager = self.memory_manager

        def _run(coro):
            """Run async coroutine from sync tool context"""
            try:
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    import concurrent.futures
                    with concurrent.futures.ThreadPoolExecutor() as pool:
                        return pool.submit(asyncio.run, coro).result()
                return loop.run_until_complete(coro)
            except RuntimeError:
                return asyncio.run(coro)

        def log_meal(input_text: str) -> str:
            """Log a meal using the intelligent food parser"""
            try:
                # Load user dietary restrictions for allergy checking (#4)
                user = user_service.get_user_by_id(user_id)
                dietary_restrictions = getattr(user, 'dietary_restrictions', []) or []

                parsed = food_parser.parse_meal_description(input_text)

                # Allergy / dietary restriction check (#4)
                restriction_alerts = []
                dairy_foods = ["milk", "cheese", "butter", "cream", "yogurt", "whey"]
                gluten_foods = ["bread", "pasta", "wheat", "flour", "oats"]
                nut_foods = ["peanut", "almond", "cashew", "walnut", "nut"]

                for item in parsed.food_items:
                    item_lower = item.name.lower()
                    if any(r in ["lactose intolerant", "dairy free", "vegan"] for r in dietary_restrictions):
                        if any(d in item_lower for d in dairy_foods):
                            restriction_alerts.append(f"⚠️ {item.name} contains dairy (you marked {dietary_restrictions[0]})")
                    if any(r in ["gluten free", "celiac"] for r in dietary_restrictions):
                        if any(g in item_lower for g in gluten_foods):
                            restriction_alerts.append(f"⚠️ {item.name} contains gluten (you marked {dietary_restrictions[0]})")
                    if any(r in ["nut allergy"] for r in dietary_restrictions):
                        if any(n in item_lower for n in nut_foods):
                            restriction_alerts.append(f"⚠️ {item.name} contains nuts (you marked nut allergy)")

                meal_data = MealCreate(
                    name=input_text[:200],
                    meal_type=parsed.meal_type,
                    calories=round(parsed.total_calories),
                    protein=round(parsed.total_protein, 1),
                    carbs=round(parsed.total_carbs, 1),
                    fat=round(parsed.total_fat, 1),
                    fiber=round(parsed.total_fiber, 1),
                    sugar=round(parsed.total_sugar, 1),
                    notes="Logged via AI Agent",
                    meal_date=datetime.utcnow().date()
                )

                meal = _run(nutrition_service.create_meal(user_id, meal_data))

                items_summary = ", ".join(item.name for item in parsed.food_items) if parsed.food_items else input_text
                response = (
                    f"✅ Logged {parsed.meal_type}: {items_summary}\n"
                    f"📊 {round(parsed.total_calories)} cal | "
                    f"{round(parsed.total_protein, 1)}g protein | "
                    f"{round(parsed.total_carbs, 1)}g carbs | "
                    f"{round(parsed.total_fat, 1)}g fat"
                )

                if restriction_alerts:
                    response += "\n" + "\n".join(restriction_alerts)

                if parsed.missing_info:
                    response += f"\n💬 For better accuracy: {parsed.missing_info[0].replace('_', ' ')}"

                return response

            except Exception as e:
                return f"❌ Failed to log meal: {str(e)}"

        def get_exercise_history(input_text: str) -> str:
            """Get history for a specific exercise to enable progressive overload suggestions (#2)"""
            try:
                exercise_name = input_text.strip().lower()

                # Query recent workouts and find matching exercises
                workouts, _ = _run(workout_service.get_workouts(user_id=user_id, limit=30, offset=0))

                history = []
                for workout in workouts:
                    for exercise in workout.exercises:
                        if exercise_name in exercise.name.lower() or exercise.name.lower() in exercise_name:
                            sets_summary = []
                            for s in exercise.sets:
                                if s.weight > 0:
                                    sets_summary.append(f"{s.reps} reps @ {s.weight}kg")
                                else:
                                    sets_summary.append(f"{s.reps} reps (bodyweight)")
                            history.append({
                                "date": str(workout.date),
                                "sets": sets_summary
                            })

                if not history:
                    return f"No previous history found for '{input_text}'. This will be your first logged session!"

                # Return last 3 sessions
                recent = history[:3]
                lines = [f"📈 History for {input_text}:"]
                for entry in recent:
                    lines.append(f"• {entry['date']}: {', '.join(entry['sets'])}")

                # Progressive overload suggestion
                if len(history) >= 2:
                    last_weights = []
                    for s in history[0]["sets"]:
                        if "@" in s:
                            try:
                                w = float(s.split("@")[1].replace("kg", "").strip())
                                last_weights.append(w)
                            except:
                                pass
                    if last_weights:
                        avg_weight = sum(last_weights) / len(last_weights)
                        suggested = avg_weight + 2.5
                        lines.append(f"💡 Last session avg: {avg_weight}kg → consider trying {suggested}kg today")

                return "\n".join(lines)

            except Exception as e:
                return f"❌ Failed to get exercise history: {str(e)}"

        def log_workout(input_text: str) -> str:
            """Log a workout using the intelligent exercise parser"""
            try:
                parsed = exercise_parser.parse_workout_description(input_text)

                exercise_data = []
                for ex in parsed.exercises:
                    sets = [
                        SetCreate(
                            reps=ex.estimated_reps if ex.estimated_reps > 0 else 1,
                            weight=ex.estimated_weight or 0.0,
                            completed=True
                        )
                        for _ in range(ex.estimated_sets)
                    ]
                    exercise_data.append(
                        ExerciseCreate(
                            name=ex.name,
                            rest_time=ex.rest_seconds,
                            notes=ex.form_notes,
                            sets=sets
                        )
                    )

                workout_data = WorkoutCreate(
                    name=input_text[:200],
                    date=datetime.utcnow().date(),
                    duration=parsed.estimated_duration,
                    calories=parsed.estimated_calories,
                    notes=f"Intensity: {parsed.intensity_level}. Logged via AI Agent.",
                    exercises=exercise_data
                )

                workout = _run(workout_service.create_workout(user_id, workout_data))

                muscle_groups = ", ".join(mg.value for mg in parsed.primary_muscle_groups)
                response = (
                    f"✅ Logged {parsed.workout_type.value} workout\n"
                    f"💪 {len(parsed.exercises)} exercises | "
                    f"~{parsed.estimated_duration} min | "
                    f"~{parsed.estimated_calories} cal\n"
                    f"🎯 Muscles: {muscle_groups}"
                )

                if parsed.follow_up_questions:
                    response += f"\n💬 {parsed.follow_up_questions[0]}"

                return response

            except Exception as e:
                return f"❌ Failed to log workout: {str(e)}"

        def add_medicine(input_text: str) -> str:
            """Add medicines/supplements using the intelligent medicine parser"""
            try:
                parsed = medicine_parser.parse_medicine_request(input_text)

                if not parsed.medicines:
                    return "❌ Couldn't identify any medicines. Try: 'omega 3 1000mg after lunch'"

                results = []
                for med in parsed.medicines:
                    dosage_str = f"{med.dosage_amount}{med.dosage_unit}" if med.dosage_amount else "As directed"

                    medicine_data = MedicineCreate(
                        name=med.name,
                        dosage=dosage_str,
                        frequency=med.frequency,
                        timing_with_meals=med.timing.value,
                        notes=med.instructions,
                        start_date=datetime.utcnow().date(),
                        is_active=True
                    )

                    medicine = _run(medicine_service.create_medicine(user_id, medicine_data))
                    results.append(f"✅ {medicine.name} - {dosage_str} ({med.timing.value.replace('_', ' ')})")

                response = "\n".join(results)

                if parsed.safety_alerts:
                    response += f"\n⚠️ {parsed.safety_alerts[0]}"

                if parsed.follow_up_questions:
                    response += f"\n💬 {parsed.follow_up_questions[0]}"

                return response

            except Exception as e:
                return f"❌ Failed to add medicine: {str(e)}"

        def save_preference(input_text: str) -> str:
            """Save a user preference to both Redis and PostgreSQL (#6 + Phase 4)"""
            try:
                if ":" in input_text:
                    key, value = input_text.split(":", 1)
                    key = key.strip().lower().replace(" ", "_")
                    value = value.strip()
                else:
                    return "❌ Format should be 'preference_name: value'"

                # Redis (fast, session-level)
                memory_manager.save_preference(user_id, key, value)

                # PostgreSQL (permanent, survives Redis flush)
                learning = LearningMemoryService(db, user_id)
                learning.save_preference(key, value)

                return f"✅ Remembered: {key.replace('_', ' ')} = {value}"

            except Exception as e:
                return f"❌ Failed to save preference: {str(e)}"

        def get_daily_nutrition(input_text: str) -> str:
            """Get today's nutrition totals with goal context"""
            try:
                target_date = datetime.utcnow().date()
                daily_totals = nutrition_service.get_daily_macro_totals(user_id, target_date)

                return (
                    f"📊 Today's nutrition ({daily_totals.meal_count} meals):\n"
                    f"🔥 {daily_totals.total_calories} cal | "
                    f"🥩 {daily_totals.total_protein:.1f}g protein | "
                    f"🍞 {daily_totals.total_carbs:.1f}g carbs | "
                    f"🥑 {daily_totals.total_fat:.1f}g fat"
                )

            except Exception as e:
                return f"❌ Failed to get nutrition data: {str(e)}"

        def get_recent_workouts(input_text: str) -> str:
            """Get recent workout history with patterns"""
            try:
                workouts, _ = _run(workout_service.get_workouts(user_id=user_id, limit=5, offset=0))

                if not workouts:
                    return "No recent workouts found. Ready to log your first workout?"

                lines = ["🏋️ Recent workouts:"]
                for w in workouts:
                    exercise_count = len(w.exercises) if hasattr(w, 'exercises') else 0
                    lines.append(f"• {w.date} - {w.name} ({exercise_count} exercises, {w.duration} min)")

                return "\n".join(lines)

            except Exception as e:
                return f"❌ Failed to get workout history: {str(e)}"

        def get_user_profile(input_text: str) -> str:
            """Get user profile, goals and physical stats"""
            try:
                user = user_service.get_user_by_id(user_id)
                if not user:
                    return "❌ User profile not found"

                restrictions = getattr(user, 'dietary_restrictions', []) or []
                restriction_str = f" | Restrictions: {', '.join(restrictions)}" if restrictions else ""

                return (
                    f"👤 {user.name} | Goal: {user.goal} | "
                    f"Activity: {user.activity_level} | "
                    f"Weight: {user.weight}kg | Height: {user.height}cm"
                    f"{restriction_str}"
                )

            except Exception as e:
                return f"❌ Failed to get profile: {str(e)}"

        def get_full_context(input_text: str) -> str:
            """Get complete user context for personalized responses"""
            try:
                context = self.context_manager.get_complete_context(user_id, "", db)
                nutrition = context["nutrition"]
                workout = context["workout"]
                user = context["user"]

                # Also load persisted preferences
                prefs_text = memory_manager.get_preferences_as_prompt_text(user_id)

                response = (
                    f"👤 {user.name} | Goal: {user.goal}\n"
                    f"🍽️ Today: {nutrition.today_calories:.0f}/{nutrition.daily_calorie_goal:.0f} cal, "
                    f"{nutrition.today_protein:.0f}/{nutrition.daily_protein_goal:.0f}g protein\n"
                    f"🏋️ Workouts this week: {workout.workouts_this_week} | "
                    f"Streak: {workout.workout_streak} days | "
                    f"Last: {workout.last_workout_date or 'N/A'}"
                )

                if prefs_text:
                    response += f"\n{prefs_text}"

                return response

            except Exception as e:
                return f"❌ Failed to get context: {str(e)}"

        def get_suggestions(input_text: str) -> str:
            """Generate proactive suggestions based on user's current status"""
            try:
                context = self.context_manager.get_complete_context(user_id, "", db)
                suggestions = self.suggestion_engine.generate_suggestions(context)

                if not suggestions:
                    return "Everything looks great - no specific suggestions right now!"

                return self.suggestion_engine.format_for_agent(suggestions, max_suggestions=4)

            except Exception as e:
                return f"❌ Failed to generate suggestions: {str(e)}"

        def get_goal_progress(input_text: str) -> str:
            """Analyze progress toward user's fitness goal with milestone detection"""
            try:
                context = self.context_manager.get_complete_context(user_id, "", db)
                progress = self.goal_tracker.analyze_progress(context)
                return self.goal_tracker.format_for_agent(progress)

            except Exception as e:
                return f"❌ Failed to analyze goal progress: {str(e)}"

        return [
            Tool(
                name="log_meal",
                description=(
                    "Log a meal from natural language. Use when user describes food they ate. "
                    "Checks dietary restrictions automatically. Input: full food description."
                ),
                func=log_meal
            ),
            Tool(
                name="get_exercise_history",
                description=(
                    "Get history for a specific exercise including past weights and sets. "
                    "ALWAYS call this before log_workout when user mentions a weighted exercise. "
                    "Input: exercise name (e.g. 'squats', 'bench press')."
                ),
                func=get_exercise_history
            ),
            Tool(
                name="log_workout",
                description=(
                    "Log a workout from natural language. Use after get_exercise_history for weighted exercises. "
                    "Input: full workout description."
                ),
                func=log_workout
            ),
            Tool(
                name="add_medicine",
                description=(
                    "Add medicines or supplements with reminders and safety checks. "
                    "Input: medicine name and timing (e.g. 'omega 3 1000mg after lunch')."
                ),
                func=add_medicine
            ),
            Tool(
                name="save_preference",
                description=(
                    "Save a user preference that will be remembered across all future sessions. "
                    "Use when user states a consistent habit or corrects the agent. "
                    "Input format: 'preference_name: value' (e.g. 'default_cooking_oil: olive oil')."
                ),
                func=save_preference
            ),
            Tool(
                name="get_daily_nutrition",
                description="Get today's nutrition totals and macro progress.",
                func=get_daily_nutrition
            ),
            Tool(
                name="get_recent_workouts",
                description="Get recent workout history.",
                func=get_recent_workouts
            ),
            Tool(
                name="get_user_profile",
                description="Get user profile, goals, physical stats and dietary restrictions.",
                func=get_user_profile
            ),
            Tool(
                name="get_full_context",
                description=(
                    "Get complete user context: today's nutrition vs goals, workout streak, "
                    "and persisted preferences. Use for progress summaries or personalized advice."
                ),
                func=get_full_context
            ),
            Tool(
                name="get_suggestions",
                description=(
                    "Generate proactive health suggestions based on user's current nutrition, "
                    "workout, and medicine status. Use when user asks 'what should I do?' or "
                    "'any suggestions?' or when you want to add helpful tips after logging."
                ),
                func=get_suggestions
            ),
            Tool(
                name="get_goal_progress",
                description=(
                    "Analyze user's progress toward their fitness goal with milestone detection. "
                    "Use when user asks about their progress, how they're doing, or for weekly reviews."
                ),
                func=get_goal_progress
            ),
        ]
    
    def _create_agent_prompt(self, preferences_text: str = "") -> PromptTemplate:
        """Create the agent prompt template with injected user preferences"""

        prefs_section = f"\n{preferences_text}\n" if preferences_text else ""

        template = f"""You are an intelligent health assistant for Vital Sync. You understand natural language and take real actions to help users track their health.
{prefs_section}
You have access to these tools:
{{tools}}

Use the following format EXACTLY:

Question: the input question you must answer
Thought: you should always think about what to do
Action: the action to take, should be one of [{{tool_names}}]
Action Input: the input to the action
Observation: the result of the action
... (this Thought/Action/Action Input/Observation can repeat N times)
Thought: I now know the final answer
Final Answer: the final answer to the original input question

Guidelines:
1. When users describe food they ate, ALWAYS use log_meal
2. For weighted exercises, ALWAYS call get_exercise_history FIRST, then log_workout
3. When users mention supplements or medicines, use add_medicine
4. When user states a consistent habit ("I always use X"), use save_preference
5. For progress questions, use get_full_context first
6. When user asks "what should I do?" or "any tips?", use get_suggestions
7. When user asks about their goal progress or weekly review, use get_goal_progress
8. Be warm, encouraging and conversational in your Final Answer
9. Include logged details (calories, macros, exercises) in your response
10. If tool returns a follow-up (💬), include it naturally in your response
11. If tool returns a safety alert (⚠️), always mention it clearly

Question: {{input}}
{{agent_scratchpad}}"""

        return PromptTemplate(
            template=template,
            input_variables=["input", "agent_scratchpad", "tools", "tool_names"]
        )
    
    async def create_session(self, user_id: str) -> str:
        """Create a new conversation session"""
        session_id = str(uuid.uuid4())
        self.memory_manager.create_session(user_id, session_id)
        return session_id
    
    async def process_message(
        self,
        session_id: str,
        user_id: str,
        message: str,
        db: Session
    ) -> Dict[str, Any]:
        """Process a user message and return agent response"""

        try:
            self.memory_manager.update_session_activity(session_id)
            self.memory_manager.add_message_to_conversation(session_id, "user", message)

            # Phase 4: DB-backed learning memory
            learning = LearningMemoryService(db, user_id)

            # Auto-detect and save preference statements
            learning.detect_and_save_preference(message)

            # Create tools for this session
            tools = self._create_tools(db, user_id)

            # Load persisted preferences: Redis (fast) + PostgreSQL (rich)
            redis_prefs = self.memory_manager.get_preferences_as_prompt_text(user_id)
            db_memory = learning.get_full_memory_prompt_text()
            preferences_text = "\n\n".join(filter(None, [redis_prefs, db_memory]))

            # Setup agent
            prompt = self._create_agent_prompt(preferences_text)
            agent = create_react_agent(self.llm, tools, prompt)
            agent_executor = AgentExecutor(
                agent=agent,
                tools=tools,
                verbose=ai_config.langchain_verbose,
                max_iterations=ai_config.max_iterations,
                handle_parsing_errors=True
            )
            
            # Execute agent
            start_time = datetime.utcnow()
            response = await agent_executor.ainvoke({"input": message})
            execution_time = int((datetime.utcnow() - start_time).total_seconds() * 1000)
            
            agent_response = response.get("output", "I'm sorry, I couldn't process that request.")
            
            # Add agent response to conversation history
            self.memory_manager.add_message_to_conversation(
                session_id, "assistant", agent_response
            )
            
            return {
                "success": True,
                "response": agent_response,
                "session_id": session_id,
                "execution_time_ms": execution_time
            }
            
        except Exception as e:
            error_response = f"I encountered an error: {str(e)}"
            
            self.memory_manager.add_message_to_conversation(
                session_id, "assistant", error_response
            )
            
            return {
                "success": False,
                "response": error_response,
                "session_id": session_id,
                "error": str(e)
            }
    
    async def get_conversation_history(self, session_id: str) -> List[Dict[str, Any]]:
        """Get conversation history for a session"""
        return self.memory_manager.get_conversation_history(session_id)
    
    async def end_session(self, session_id: str) -> bool:
        """End a conversation session"""
        return self.memory_manager.delete_session(session_id)
    
    async def get_agent_stats(self) -> Dict[str, Any]:
        """Get agent usage statistics"""
        return self.memory_manager.get_session_stats()


# Global agent instance
health_agent = HealthAIAgent()