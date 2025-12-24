"""Main AI Agent Service using LangChain and Groq - Direct Service Integration"""
import uuid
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
from app.services.nutrition_service import NutritionService
from app.services.workout_service import WorkoutService
from app.services.medicine_service import MedicineService
from app.services.user_service import UserService
from app.schemas.nutrition import MealCreate
from app.schemas.workout import WorkoutCreate, ExerciseCreate
from app.schemas.medicine import MedicineCreate


class HealthAIAgent:
    """Intelligent Health AI Agent - Direct Service Integration"""
    
    def __init__(self):
        self.memory_manager = RedisMemoryManager()
        self.llm = self._setup_llm()
        self.current_db = None
        self.current_user_id = None
    
    def _setup_llm(self) -> ChatGroq:
        """Setup Groq LLM"""
        return ChatGroq(
            groq_api_key=ai_config.groq_api_key,
            model_name=ai_config.groq_model,
            temperature=0.1,
            max_tokens=1024,
            verbose=ai_config.langchain_verbose
        )
    
    def _create_tools(self, db: Session, user_id: str) -> List[Tool]:
        """Create LangChain tools that directly call services"""
        
        # Initialize services
        nutrition_service = NutritionService(db)
        workout_service = WorkoutService(db)
        medicine_service = MedicineService(db)
        user_service = UserService(db)
        
        def log_meal(input_text: str) -> str:
            """Log a meal from natural language description"""
            try:
                # Simple parsing - in Phase 2 we'll make this smarter
                lines = input_text.strip().split('\n')
                meal_description = lines[0] if lines else input_text
                
                # Extract meal type if mentioned
                meal_type = "snack"
                if any(word in meal_description.lower() for word in ["breakfast", "morning"]):
                    meal_type = "breakfast"
                elif any(word in meal_description.lower() for word in ["lunch", "noon"]):
                    meal_type = "lunch"
                elif any(word in meal_description.lower() for word in ["dinner", "evening"]):
                    meal_type = "dinner"
                
                # Basic calorie estimation (Phase 2 will be smarter)
                estimated_calories = 300  # Default estimate
                if "egg" in meal_description.lower():
                    estimated_calories += 70 * meal_description.lower().count("egg")
                if "chicken" in meal_description.lower():
                    estimated_calories += 200
                
                # Create meal
                meal_data = MealCreate(
                    name=meal_description,
                    meal_type=meal_type,
                    calories=estimated_calories,
                    protein=estimated_calories * 0.3 / 4,  # Rough estimate
                    carbs=estimated_calories * 0.4 / 4,
                    fat=estimated_calories * 0.3 / 9,
                    fiber=5.0,
                    sugar=10.0,
                    notes=f"Logged via AI Agent",
                    meal_date=datetime.utcnow().date()
                )
                
                meal = nutrition_service.create_meal(user_id, meal_data)
                return f"✅ Logged {meal_type}: {meal.name} (~{meal.calories} calories, {meal.protein:.1f}g protein)"
                
            except Exception as e:
                return f"❌ Failed to log meal: {str(e)}"
        
        def log_workout(input_text: str) -> str:
            """Log a workout from natural language description"""
            try:
                lines = input_text.strip().split('\n')
                workout_description = lines[0] if lines else input_text
                
                # Extract exercises mentioned
                exercises = []
                exercise_keywords = ["squat", "lunge", "deadlift", "press", "curl", "raise", "pull", "push"]
                for keyword in exercise_keywords:
                    if keyword in workout_description.lower():
                        exercises.append(keyword.title() + "s")
                
                # Determine workout type
                workout_type = "strength"
                if any(word in workout_description.lower() for word in ["cardio", "run", "bike", "swim"]):
                    workout_type = "cardio"
                elif any(word in workout_description.lower() for word in ["leg", "squat", "lunge"]):
                    workout_type = "strength"
                
                # Create exercises
                exercise_data = []
                for exercise_name in exercises[:6]:  # Max 6 exercises
                    exercise_data.append(ExerciseCreate(
                        name=exercise_name,
                        sets=3,
                        reps=10,
                        weight=0,
                        rest_seconds=60,
                        notes="Added via AI Agent"
                    ))
                
                # Create workout
                workout_data = WorkoutCreate(
                    name=workout_description,
                    workout_type=workout_type,
                    duration_minutes=60,
                    calories_burned=300,
                    notes=f"Logged via AI Agent",
                    date=datetime.utcnow().date(),
                    exercises=exercise_data
                )
                
                workout = workout_service.create_workout(user_id, workout_data)
                return f"✅ Logged {workout_type} workout: {workout.name} ({len(workout.exercises)} exercises, {workout.duration_minutes} min)"
                
            except Exception as e:
                return f"❌ Failed to log workout: {str(e)}"
        
        def add_medicine(input_text: str) -> str:
            """Add medicine/supplement with reminders"""
            try:
                lines = input_text.strip().split('\n')
                description = lines[0] if lines else input_text
                
                # Extract medicine name
                medicine_name = "Unknown Medicine"
                common_medicines = ["omega 3", "vitamin d", "ashwagandha", "protein", "creatine", "magnesium"]
                for med in common_medicines:
                    if med in description.lower():
                        medicine_name = med.title()
                        break
                
                # Extract timing
                timing = "anytime"
                if "after lunch" in description.lower():
                    timing = "after_meals"
                elif "after dinner" in description.lower():
                    timing = "after_meals"
                elif "before bed" in description.lower():
                    timing = "before_bed"
                elif "morning" in description.lower():
                    timing = "morning"
                
                # Create medicine
                medicine_data = MedicineCreate(
                    name=medicine_name,
                    dosage="As prescribed",
                    frequency="daily",
                    timing_with_meals=timing,
                    notes=f"Added via AI Agent: {description}",
                    start_date=datetime.utcnow().date(),
                    is_active=True
                )
                
                medicine = medicine_service.create_medicine(user_id, medicine_data)
                return f"✅ Added {medicine.name} - {medicine.dosage}, {medicine.frequency} ({timing})"
                
            except Exception as e:
                return f"❌ Failed to add medicine: {str(e)}"
        
        def get_daily_nutrition(input_text: str) -> str:
            """Get today's nutrition totals"""
            try:
                target_date = datetime.utcnow().date()
                daily_totals = nutrition_service.get_daily_macro_totals(user_id, target_date)
                
                return f"📊 Today's nutrition: {daily_totals.total_calories} calories, {daily_totals.total_protein:.1f}g protein, {daily_totals.total_carbs:.1f}g carbs, {daily_totals.total_fat:.1f}g fat ({daily_totals.meal_count} meals logged)"
                
            except Exception as e:
                return f"❌ Failed to get nutrition data: {str(e)}"
        
        def get_recent_workouts(input_text: str) -> str:
            """Get recent workout history"""
            try:
                workouts, _ = workout_service.get_workouts(user_id=user_id, limit=5, offset=0)
                
                if not workouts:
                    return "No recent workouts found. Ready to log your first workout?"
                
                workout_summary = "🏋️ Recent workouts:\n"
                for workout in workouts:
                    workout_summary += f"• {workout.name} ({workout.workout_type}) - {workout.date}\n"
                
                return workout_summary.strip()
                
            except Exception as e:
                return f"❌ Failed to get workout history: {str(e)}"
        
        def get_user_profile(input_text: str) -> str:
            """Get user profile and goals"""
            try:
                user = user_service.get_user_by_id(user_id)
                if not user:
                    return "❌ User profile not found"
                
                return f"👤 Profile: {user.name}, Goal: {user.goal}, Activity: {user.activity_level}"
                
            except Exception as e:
                return f"❌ Failed to get profile: {str(e)}"
        
        # Return LangChain tools
        return [
            Tool(
                name="log_meal",
                description="Log meals from natural language. Use when user describes food they ate.",
                func=log_meal
            ),
            Tool(
                name="log_workout", 
                description="Log workouts from natural language. Use when user describes exercises or workouts.",
                func=log_workout
            ),
            Tool(
                name="add_medicine",
                description="Add medicines or supplements with reminders. Use when user mentions taking supplements.",
                func=add_medicine
            ),
            Tool(
                name="get_daily_nutrition",
                description="Get today's nutrition totals and progress. Use when user asks about their daily intake.",
                func=get_daily_nutrition
            ),
            Tool(
                name="get_recent_workouts",
                description="Get recent workout history. Use when user asks about their workout history.",
                func=get_recent_workouts
            ),
            Tool(
                name="get_user_profile",
                description="Get user profile and goals. Use when you need context about the user.",
                func=get_user_profile
            )
        ]
    
    def _create_agent_prompt(self) -> PromptTemplate:
        """Create the agent prompt template"""
        template = """You are a helpful and intelligent health assistant. You can understand natural language and help users track their nutrition, workouts, and medicines.

You have access to these tools:
{tools}

Use the following format:

Question: the input question you must answer
Thought: you should always think about what to do
Action: the action to take, should be one of [{tool_names}]
Action Input: the input to the action
Observation: the result of the action
... (this Thought/Action/Action Input/Observation can repeat N times)
Thought: I now know the final answer
Final Answer: the final answer to the original input question

Guidelines:
1. When users describe meals, use log_meal to track them
2. When users describe workouts, use log_workout to track them  
3. When users mention medicines/supplements, use add_medicine
4. Be conversational and encouraging
5. Ask follow-up questions when helpful
6. Provide context about progress and goals

Question: {input}
{agent_scratchpad}"""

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
            # Update session activity
            self.memory_manager.update_session_activity(session_id)
            
            # Add user message to conversation history
            self.memory_manager.add_message_to_conversation(
                session_id, "user", message
            )
            
            # Create tools for this session
            tools = self._create_tools(db, user_id)
            
            # Setup agent
            prompt = self._create_agent_prompt()
            agent = create_react_agent(self.llm, tools, prompt)
            agent_executor = AgentExecutor(
                agent=agent,
                tools=tools,
                verbose=ai_config.langchain_verbose,
                max_iterations=3,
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