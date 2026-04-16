"""
LangGraph-based stateful health agent (Phase 5 - Option B parallel implementation)

Graph flow:
  load_context → classify_intent → execute_action → check_completeness
                                                          ↙           ↘
                                                  ask_followup   generate_response
                      ↑ (pending followup detected)
                 resolve_followup ←── classify_intent
"""
import uuid
import json
from typing import Dict, Any, List, Optional, Literal
from datetime import datetime
from typing_extensions import TypedDict

from langchain_groq import ChatGroq
from langchain.schema import HumanMessage, AIMessage, SystemMessage
from langgraph.graph import StateGraph, END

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


# ---------------------------------------------------------------------------
# Graph State
# ---------------------------------------------------------------------------

class AgentState(TypedDict):
    """Shared state passed between all graph nodes"""
    messages: List[Dict[str, str]]          # conversation history
    user_id: str
    session_id: str
    user_input: str                          # current user message
    intent: Optional[str]                   # classified intent
    context: Optional[Dict[str, Any]]       # loaded user context
    action_result: Optional[str]            # result from tool execution
    pending_followup: Optional[Dict]        # waiting for user answer
    followup_resolved: bool                 # did we just resolve a followup?
    final_response: Optional[str]           # response to send back
    db: Any                                 # SQLAlchemy session (injected)


# ---------------------------------------------------------------------------
# Intent categories
# ---------------------------------------------------------------------------

INTENTS = {
    "log_meal": ["ate", "had", "eaten", "breakfast", "lunch", "dinner", "snack", "food", "meal"],
    "log_workout": ["workout", "exercise", "trained", "gym", "ran", "lifted", "squats", "leg day", "push", "pull"],
    "add_medicine": ["remind", "supplement", "medicine", "vitamin", "omega", "ashwagandha", "creatine", "take"],
    "get_progress": ["progress", "how am i doing", "goal", "summary", "week", "streak"],
    "get_suggestions": ["suggest", "tip", "advice", "what should", "recommend", "help me"],
    "get_nutrition": ["calories", "macros", "protein", "nutrition", "intake", "today"],
    "get_workouts": ["recent workout", "last workout", "workout history"],
    "general": []
}


class LangGraphHealthAgent:
    """Stateful health agent built with LangGraph"""

    def __init__(self):
        self.memory_manager = RedisMemoryManager()
        self.llm = ChatGroq(
            groq_api_key=ai_config.groq_api_key,
            model_name=ai_config.groq_model,
            temperature=ai_config.agent_temperature,
            max_tokens=ai_config.agent_max_tokens
        )
        self.food_parser = FoodIntelligenceParser()
        self.exercise_parser = ExerciseIntelligenceParser()
        self.medicine_parser = MedicineIntelligenceParser()
        self.context_manager = ContextManager()
        self.suggestion_engine = SuggestionEngine()
        self.goal_tracker = GoalTracker()

        self.graph = self._build_graph()

    # -----------------------------------------------------------------------
    # Graph construction
    # -----------------------------------------------------------------------

    def _build_graph(self) -> StateGraph:
        graph = StateGraph(AgentState)

        # Register nodes
        graph.add_node("load_context", self._node_load_context)
        graph.add_node("classify_intent", self._node_classify_intent)
        graph.add_node("resolve_followup", self._node_resolve_followup)
        graph.add_node("execute_action", self._node_execute_action)
        graph.add_node("check_completeness", self._node_check_completeness)
        graph.add_node("ask_followup", self._node_ask_followup)
        graph.add_node("generate_response", self._node_generate_response)

        # Entry point
        graph.set_entry_point("load_context")

        # Edges
        graph.add_edge("load_context", "classify_intent")

        # After classify: check if there's a pending followup to resolve
        graph.add_conditional_edges(
            "classify_intent",
            self._route_after_classify,
            {
                "resolve_followup": "resolve_followup",
                "execute_action": "execute_action",
                "generate_response": "generate_response"
            }
        )

        graph.add_edge("resolve_followup", "generate_response")
        graph.add_edge("execute_action", "check_completeness")

        graph.add_conditional_edges(
            "check_completeness",
            self._route_after_completeness,
            {
                "ask_followup": "ask_followup",
                "generate_response": "generate_response"
            }
        )

        graph.add_edge("ask_followup", END)
        graph.add_edge("generate_response", END)

        return graph.compile()

    # -----------------------------------------------------------------------
    # Routing functions
    # -----------------------------------------------------------------------

    def _route_after_classify(self, state: AgentState) -> Literal["resolve_followup", "execute_action", "generate_response"]:
        """Route based on whether there's a pending followup or a new action"""
        if state.get("pending_followup") and state.get("intent") == "followup_answer":
            return "resolve_followup"
        if state.get("intent") in ["log_meal", "log_workout", "add_medicine"]:
            return "execute_action"
        return "generate_response"

    def _route_after_completeness(self, state: AgentState) -> Literal["ask_followup", "generate_response"]:
        """Route based on whether we need more info"""
        if state.get("pending_followup"):
            return "ask_followup"
        return "generate_response"

    # -----------------------------------------------------------------------
    # Nodes
    # -----------------------------------------------------------------------

    def _node_load_context(self, state: AgentState) -> AgentState:
        """Load user context, pending followups, and DB learning memory"""
        try:
            pending = self.memory_manager.get_pending_followup(state["session_id"])
            if pending:
                state["pending_followup"] = pending

            context = self.context_manager.get_complete_context(
                state["user_id"], state["session_id"], state["db"]
            )
            state["context"] = context

            # Phase 4: auto-detect preference statements on every message
            learning = LearningMemoryService(state["db"], state["user_id"])
            learning.detect_and_save_preference(state["user_input"])

            # Analyze and save behavioral patterns
            nutrition_ctx = context.get("nutrition")
            workout_ctx = context.get("workout")
            if nutrition_ctx and workout_ctx:
                learning.analyze_and_save_patterns(nutrition_ctx, workout_ctx)

        except Exception:
            state["context"] = {}

        return state

    def _node_classify_intent(self, state: AgentState) -> AgentState:
        """Classify user intent from message"""
        user_input = state["user_input"].lower()

        # If there's a pending followup, check if this message is answering it
        if state.get("pending_followup"):
            pending = state["pending_followup"]
            missing = pending.get("missing_field", "")

            # Detect if user is answering the pending question
            is_answer = self._is_followup_answer(user_input, missing)
            if is_answer:
                state["intent"] = "followup_answer"
                return state

        # Classify fresh intent
        for intent, keywords in INTENTS.items():
            if any(kw in user_input for kw in keywords):
                state["intent"] = intent
                return state

        state["intent"] = "general"
        return state

    def _node_resolve_followup(self, state: AgentState) -> AgentState:
        """Resolve a pending followup by updating the previously logged entry"""
        pending = state["pending_followup"]
        user_input = state["user_input"]
        db = state["db"]
        user_id = state["user_id"]

        try:
            action_type = pending.get("action_type")

            if action_type == "workout_weight":
                result = self._resolve_workout_weight(pending, user_input, db, user_id)
            elif action_type == "medicine_dosage":
                result = self._resolve_medicine_dosage(pending, user_input, db, user_id)
            elif action_type == "meal_portion":
                result = self._resolve_meal_portion(pending, user_input, db, user_id)
            else:
                result = f"Got it - noted for next time!"

            state["action_result"] = result
            state["pending_followup"] = None
            state["followup_resolved"] = True

        except Exception as e:
            state["action_result"] = f"Couldn't update the entry: {str(e)}"
            state["pending_followup"] = None

        return state

    def _node_execute_action(self, state: AgentState) -> AgentState:
        """Execute the main action based on intent"""
        intent = state["intent"]
        user_input = state["user_input"]
        db = state["db"]
        user_id = state["user_id"]

        try:
            if intent == "log_meal":
                result, followup = self._action_log_meal(user_input, db, user_id)
            elif intent == "log_workout":
                result, followup = self._action_log_workout(user_input, db, user_id)
            elif intent == "add_medicine":
                result, followup = self._action_add_medicine(user_input, db, user_id)
            else:
                result, followup = "Action completed.", None

            state["action_result"] = result

            # Store followup in state (will be persisted in ask_followup node)
            if followup:
                state["pending_followup"] = followup

        except Exception as e:
            state["action_result"] = f"❌ Error: {str(e)}"

        return state

    def _node_check_completeness(self, state: AgentState) -> AgentState:
        """Check if the action result needs a followup question"""
        # pending_followup already set in execute_action if needed
        # Nothing extra to do here - routing handles the branching
        return state

    def _node_ask_followup(self, state: AgentState) -> AgentState:
        """Persist the pending followup and set the response as the question"""
        pending = state["pending_followup"]

        # Persist to Redis so next message can resolve it
        self.memory_manager.set_pending_followup(
            state["session_id"],
            question=pending["question"],
            context=pending
        )

        # Build response: action result + followup question
        action_result = state.get("action_result", "")
        question = pending["question"]

        state["final_response"] = f"{action_result}\n\n💬 {question}"
        return state

    def _node_generate_response(self, state: AgentState) -> AgentState:
        """Generate final natural language response using LLM"""
        context = state.get("context", {})
        action_result = state.get("action_result")
        intent = state.get("intent", "general")
        user_input = state["user_input"]
        followup_resolved = state.get("followup_resolved", False)

        # Build system context
        user_ctx = context.get("user")
        nutrition_ctx = context.get("nutrition")
        workout_ctx = context.get("workout")

        system_parts = [
            "You are a warm, knowledgeable health assistant for Vital Sync.",
            "Be concise, encouraging, and conversational. No bullet lists unless needed.",
        ]

        if user_ctx:
            system_parts.append(f"User: {user_ctx.name}, Goal: {user_ctx.goal}")
        if nutrition_ctx:
            system_parts.append(
                f"Today: {nutrition_ctx.today_calories:.0f}/{nutrition_ctx.daily_calorie_goal:.0f} cal, "
                f"{nutrition_ctx.today_protein:.0f}/{nutrition_ctx.daily_protein_goal:.0f}g protein"
            )
        if workout_ctx and workout_ctx.workout_streak > 0:
            system_parts.append(f"Workout streak: {workout_ctx.workout_streak} days")

        # Load persisted preferences: Redis (fast) + PostgreSQL (rich)
        redis_prefs = self.memory_manager.get_preferences_as_prompt_text(state["user_id"])
        try:
            learning = LearningMemoryService(state["db"], state["user_id"])
            db_memory = learning.get_full_memory_prompt_text()
        except Exception:
            db_memory = ""
        combined_memory = "\n\n".join(filter(None, [redis_prefs, db_memory]))
        if combined_memory:
            system_parts.append(combined_memory)

        system_prompt = "\n".join(system_parts)

        # Build user prompt
        if action_result and followup_resolved:
            user_prompt = (
                f"The user answered a follow-up question: '{user_input}'\n"
                f"Result: {action_result}\n"
                f"Give a brief, warm confirmation response."
            )
        elif action_result:
            user_prompt = (
                f"User said: '{user_input}'\n"
                f"Action taken: {action_result}\n"
                f"Give a brief, warm response confirming what was done. "
                f"Add one relevant health tip if appropriate."
            )
        elif intent in ["get_progress", "get_suggestions"]:
            # Generate insight response
            suggestions = self.suggestion_engine.generate_suggestions(context)
            progress = self.goal_tracker.analyze_progress(context)
            suggestions_text = self.suggestion_engine.format_for_agent(suggestions, max_suggestions=3)
            progress_text = self.goal_tracker.format_for_agent(progress)

            user_prompt = (
                f"User asked: '{user_input}'\n"
                f"Goal progress:\n{progress_text}\n"
                f"Suggestions:\n{suggestions_text}\n"
                f"Give a personalized, encouraging summary response."
            )
        else:
            # General conversation
            history = state.get("messages", [])[-4:]  # Last 4 messages for context
            history_text = "\n".join(
                f"{m['role'].title()}: {m['content']}" for m in history
            )
            user_prompt = (
                f"Conversation so far:\n{history_text}\n\n"
                f"User: {user_input}\n"
                f"Respond helpfully as a health assistant."
            )

        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt)
        ]

        response = self.llm.invoke(messages)
        state["final_response"] = response.content

        return state

    # -----------------------------------------------------------------------
    # Action helpers
    # -----------------------------------------------------------------------

    def _action_log_meal(self, user_input: str, db, user_id: str):
        """Parse and log a meal, return (result_str, followup_or_None)"""
        import asyncio
        nutrition_service = NutritionService(db)
        parsed = self.food_parser.parse_meal_description(user_input)

        meal_data = MealCreate(
            name=user_input[:200],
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

        meal = asyncio.run(nutrition_service.create_meal(user_id, meal_data))
        items = ", ".join(i.name for i in parsed.food_items) if parsed.food_items else user_input

        result = (
            f"✅ Logged {parsed.meal_type}: {items}\n"
            f"📊 {round(parsed.total_calories)} cal | "
            f"{round(parsed.total_protein, 1)}g protein | "
            f"{round(parsed.total_carbs, 1)}g carbs | "
            f"{round(parsed.total_fat, 1)}g fat"
        )

        # Check if portion info is missing
        followup = None
        if parsed.missing_info and parsed.confidence < 0.7:
            followup = {
                "action_type": "meal_portion",
                "meal_id": str(meal.id),
                "missing_field": "portion",
                "question": f"For better accuracy - roughly how much {parsed.food_items[0].name if parsed.food_items else 'food'} was that? (e.g. '200g' or '1 cup')"
            }

        return result, followup

    def _action_log_workout(self, user_input: str, db, user_id: str):
        """Parse and log a workout, return (result_str, followup_or_None)"""
        import asyncio
        workout_service = WorkoutService(db)
        parsed = self.exercise_parser.parse_workout_description(user_input)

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
            exercise_data.append(ExerciseCreate(
                name=ex.name,
                rest_time=ex.rest_seconds,
                notes=ex.form_notes,
                sets=sets
            ))

        workout_data = WorkoutCreate(
            name=user_input[:200],
            date=datetime.utcnow().date(),
            duration=parsed.estimated_duration,
            calories=parsed.estimated_calories,
            notes=f"Intensity: {parsed.intensity_level}. Logged via AI Agent.",
            exercises=exercise_data
        )

        workout = asyncio.run(workout_service.create_workout(user_id, workout_data))
        muscle_groups = ", ".join(mg.value for mg in parsed.primary_muscle_groups)

        result = (
            f"✅ Logged {parsed.workout_type.value} workout\n"
            f"💪 {len(parsed.exercises)} exercises | "
            f"~{parsed.estimated_duration} min | "
            f"~{parsed.estimated_calories} cal\n"
            f"🎯 Muscles: {muscle_groups}"
        )

        # Check if weight is missing for strength exercises
        followup = None
        strength_exercises = [
            ex for ex in parsed.exercises
            if ex.exercise_type in ["compound", "isolation"] and (ex.estimated_weight is None or ex.estimated_weight == 0)
        ]
        if strength_exercises:
            ex = strength_exercises[0]
            followup = {
                "action_type": "workout_weight",
                "workout_id": str(workout.id),
                "exercise_name": ex.name,
                "missing_field": "weight",
                "question": f"What weight did you use for {ex.name}? (e.g. '80kg' or 'bodyweight')"
            }

        return result, followup

    def _action_add_medicine(self, user_input: str, db, user_id: str):
        """Parse and add medicine(s), return (result_str, followup_or_None)"""
        import asyncio
        medicine_service = MedicineService(db)
        parsed = self.medicine_parser.parse_medicine_request(user_input)

        if not parsed.medicines:
            return "❌ Couldn't identify any medicines. Try: 'omega 3 1000mg after lunch'", None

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
            medicine = asyncio.run(medicine_service.create_medicine(user_id, medicine_data))
            results.append(f"✅ {medicine.name} - {dosage_str} ({med.timing.value.replace('_', ' ')})")

        result = "\n".join(results)
        if parsed.safety_alerts:
            result += f"\n⚠️ {parsed.safety_alerts[0]}"

        # Ask for dosage if missing
        followup = None
        missing_dosage = [m for m in parsed.medicines if m.dosage_amount is None]
        if missing_dosage:
            med = missing_dosage[0]
            common = self.medicine_parser.medicine_db.get_common_dosages(med.name)
            common_str = f" Common doses: {', '.join(common)}" if common else ""
            followup = {
                "action_type": "medicine_dosage",
                "medicine_name": med.name,
                "missing_field": "dosage",
                "question": f"What dosage of {med.name}?{common_str}"
            }

        return result, followup

    # -----------------------------------------------------------------------
    # Followup resolution helpers
    # -----------------------------------------------------------------------

    def _resolve_workout_weight(self, pending: Dict, user_input: str, db, user_id: str) -> str:
        """Update workout exercise sets with the provided weight and save to learning memory"""
        import re
        weight_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:kg|lbs?|pounds?)?', user_input)
        if not weight_match:
            return "Got it - I'll note that for next time."

        weight = float(weight_match.group(1))
        workout_id = pending.get("workout_id")
        exercise_name = pending.get("exercise_name", "exercise")

        try:
            from app.models.workout import Workout, Exercise, Set
            workout = db.query(Workout).filter(
                Workout.id == workout_id,
                Workout.user_id == user_id
            ).first()

            if workout:
                for exercise in workout.exercises:
                    if exercise_name.lower() in exercise.name.lower():
                        sets_count = len(exercise.sets)
                        reps = exercise.sets[0].reps if exercise.sets else 10
                        for s in exercise.sets:
                            s.weight = weight
                        db.commit()

                        # Phase 4: save to learning memory for future sessions
                        learning = LearningMemoryService(db, user_id)
                        learning.save_exercise_weight(exercise_name, weight, sets_count, reps)

                        return f"✅ Updated {exercise_name} to {weight}kg"
        except Exception:
            pass

        return f"Got it - {weight}kg noted for {exercise_name}."

    def _resolve_medicine_dosage(self, pending: Dict, user_input: str, db, user_id: str) -> str:
        """Update medicine dosage with the provided amount"""
        import re
        dosage_match = re.search(r'(\d+(?:\.\d+)?)\s*(mg|mcg|iu|g|ml)?', user_input, re.IGNORECASE)
        if not dosage_match:
            return "Got it - dosage noted."

        amount = dosage_match.group(1)
        unit = dosage_match.group(2) or "mg"
        medicine_name = pending.get("medicine_name", "medicine")
        dosage_str = f"{amount}{unit}"

        try:
            from app.models.medicine import Medicine
            medicine = db.query(Medicine).filter(
                Medicine.user_id == user_id,
                Medicine.name.ilike(f"%{medicine_name}%"),
                Medicine.is_active == True
            ).order_by(Medicine.created_at.desc()).first()

            if medicine:
                medicine.dosage = dosage_str
                db.commit()
                return f"✅ Updated {medicine_name} dosage to {dosage_str}"
        except Exception:
            pass

        return f"Got it - {medicine_name} {dosage_str} noted."

    def _resolve_meal_portion(self, pending: Dict, user_input: str, db, user_id: str) -> str:
        """Acknowledge meal portion info (re-parsing would require re-logging)"""
        return f"Thanks! I'll use that for better accuracy next time you log this meal."

    # -----------------------------------------------------------------------
    # Utility
    # -----------------------------------------------------------------------

    def _is_followup_answer(self, user_input: str, missing_field: str) -> bool:
        """Detect if user message is answering a pending followup"""
        import re

        if missing_field == "weight":
            return bool(re.search(r'\d+\s*(?:kg|lbs?|pounds?|bodyweight)', user_input))
        elif missing_field == "dosage":
            return bool(re.search(r'\d+\s*(?:mg|mcg|iu|g|ml|capsule|tablet)', user_input, re.IGNORECASE))
        elif missing_field == "portion":
            return bool(re.search(r'\d+\s*(?:g|grams?|kg|cup|tbsp|piece|slice)', user_input, re.IGNORECASE))

        # Generic: short numeric answer
        return bool(re.match(r'^\d+', user_input.strip()))

    # -----------------------------------------------------------------------
    # Public API (mirrors HealthAIAgent interface)
    # -----------------------------------------------------------------------

    async def create_session(self, user_id: str) -> str:
        session_id = str(uuid.uuid4())
        self.memory_manager.create_session(user_id, session_id)
        return session_id

    async def process_message(
        self,
        session_id: str,
        user_id: str,
        message: str,
        db
    ) -> Dict[str, Any]:
        try:
            self.memory_manager.update_session_activity(session_id)
            self.memory_manager.add_message_to_conversation(session_id, "user", message)

            # Build initial state
            history = self.memory_manager.get_conversation_history(session_id)
            pending = self.memory_manager.get_pending_followup(session_id)

            initial_state: AgentState = {
                "messages": [{"role": m["role"], "content": m["content"]} for m in history],
                "user_id": user_id,
                "session_id": session_id,
                "user_input": message,
                "intent": None,
                "context": None,
                "action_result": None,
                "pending_followup": pending,
                "followup_resolved": False,
                "final_response": None,
                "db": db
            }

            start_time = datetime.utcnow()
            final_state = await self.graph.ainvoke(initial_state)
            execution_time = int((datetime.utcnow() - start_time).total_seconds() * 1000)

            response = final_state.get("final_response") or "I'm not sure how to help with that."

            self.memory_manager.add_message_to_conversation(session_id, "assistant", response)

            return {
                "success": True,
                "response": response,
                "session_id": session_id,
                "execution_time_ms": execution_time,
                "intent": final_state.get("intent"),
                "followup_resolved": final_state.get("followup_resolved", False)
            }

        except Exception as e:
            error_response = f"I encountered an error: {str(e)}"
            self.memory_manager.add_message_to_conversation(session_id, "assistant", error_response)
            return {
                "success": False,
                "response": error_response,
                "session_id": session_id,
                "error": str(e)
            }

    async def get_conversation_history(self, session_id: str) -> List[Dict[str, Any]]:
        return self.memory_manager.get_conversation_history(session_id)

    async def end_session(self, session_id: str) -> bool:
        return self.memory_manager.delete_session(session_id)

    async def get_agent_stats(self) -> Dict[str, Any]:
        return self.memory_manager.get_session_stats()


# Global instance
langgraph_agent = LangGraphHealthAgent()
