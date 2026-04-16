"""
PostgreSQL-backed long-term learning memory for the AI agent.
Per-user storage of preferences, corrections, patterns, and exercise history.
"""
import re
from typing import Dict, List, Optional, Any
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import and_

from app.models.agent_memory import AgentMemory, AgentSession


# ---------------------------------------------------------------------------
# Memory type constants
# ---------------------------------------------------------------------------
TYPE_PREFERENCE = "preference"
TYPE_CORRECTION = "correction"
TYPE_PATTERN = "pattern"
TYPE_EXERCISE = "exercise"
TYPE_FEEDBACK = "feedback"


class LearningMemoryService:
    """
    Reads and writes per-user long-term memory to PostgreSQL.
    Works alongside Redis (short-term) - this is the persistent layer.
    """

    def __init__(self, db: Session, user_id: str):
        self.db = db
        self.user_id = user_id

    # -----------------------------------------------------------------------
    # Core read/write
    # -----------------------------------------------------------------------

    def save(self, memory_type: str, key: str, value: Any, confidence: float = 1.0) -> AgentMemory:
        """Upsert a memory entry - updates if key exists, inserts if new"""
        existing = self._get_one(memory_type, key)

        if existing:
            existing.memory_value = {"value": value}
            existing.confidence_score = confidence
            existing.reinforcement_count += 1
            existing.updated_at = datetime.utcnow()
            self.db.commit()
            return existing

        memory = AgentMemory(
            user_id=self.user_id,
            memory_type=memory_type,
            memory_key=key,
            memory_value={"value": value},
            confidence_score=confidence,
            reinforcement_count=1
        )
        self.db.add(memory)
        self.db.commit()
        self.db.refresh(memory)
        return memory

    def get(self, memory_type: str, key: str) -> Optional[Any]:
        """Get a single memory value by type and key"""
        entry = self._get_one(memory_type, key)
        if entry:
            return entry.memory_value.get("value")
        return None

    def get_all_by_type(self, memory_type: str) -> Dict[str, Any]:
        """Get all memories of a given type as {key: value}"""
        entries = self.db.query(AgentMemory).filter(
            and_(
                AgentMemory.user_id == self.user_id,
                AgentMemory.memory_type == memory_type
            )
        ).all()
        return {e.memory_key: e.memory_value.get("value") for e in entries}

    def delete(self, memory_type: str, key: str) -> bool:
        """Delete a specific memory entry"""
        entry = self._get_one(memory_type, key)
        if entry:
            self.db.delete(entry)
            self.db.commit()
            return True
        return False

    def _get_one(self, memory_type: str, key: str) -> Optional[AgentMemory]:
        return self.db.query(AgentMemory).filter(
            and_(
                AgentMemory.user_id == self.user_id,
                AgentMemory.memory_type == memory_type,
                AgentMemory.memory_key == key
            )
        ).first()

    # -----------------------------------------------------------------------
    # Preference learning
    # -----------------------------------------------------------------------

    def save_preference(self, key: str, value: Any) -> AgentMemory:
        """Save an explicit user preference (stated directly)"""
        return self.save(TYPE_PREFERENCE, key, value, confidence=1.0)

    def get_preferences(self) -> Dict[str, Any]:
        """Get all user preferences"""
        return self.get_all_by_type(TYPE_PREFERENCE)

    def get_preferences_as_prompt_text(self) -> str:
        """Format preferences for injection into agent system prompt"""
        prefs = self.get_preferences()
        if not prefs:
            return ""
        lines = ["User preferences (always apply these):"]
        for key, value in prefs.items():
            lines.append(f"- {key.replace('_', ' ')}: {value}")
        return "\n".join(lines)

    def detect_and_save_preference(self, user_message: str) -> Optional[str]:
        """
        Detect preference statements in user messages and auto-save them.
        Returns the saved preference description or None.
        """
        message_lower = user_message.lower()

        # Pattern: "I always use/eat/do X"
        always_match = re.search(
            r"i always (?:use|eat|have|do|take|add)\s+(.+?)(?:\s+for|\s+in|\s+when|$)",
            message_lower
        )
        if always_match:
            value = always_match.group(1).strip()
            key = self._infer_preference_key(value)
            self.save_preference(key, value)
            return f"Remembered: you always use {value}"

        # Pattern: "I prefer X"
        prefer_match = re.search(r"i prefer\s+(.+?)(?:\s+over|\s+to|\s+instead|$)", message_lower)
        if prefer_match:
            value = prefer_match.group(1).strip()
            key = self._infer_preference_key(value)
            self.save_preference(key, value)
            return f"Remembered: you prefer {value}"

        # Pattern: "I don't eat/like X"
        avoid_match = re.search(r"i (?:don't|dont|do not) (?:eat|like|have|use)\s+(.+?)(?:\.|$)", message_lower)
        if avoid_match:
            value = avoid_match.group(1).strip()
            self.save_preference(f"avoid_{value.replace(' ', '_')}", f"avoid {value}")
            return f"Remembered: you don't eat {value}"

        return None

    def _infer_preference_key(self, value: str) -> str:
        """Infer a structured key from a preference value"""
        value_lower = value.lower()
        if any(w in value_lower for w in ["oil", "butter", "fat"]):
            return "default_cooking_fat"
        elif any(w in value_lower for w in ["milk", "dairy", "cream"]):
            return "default_dairy"
        elif any(w in value_lower for w in ["protein", "shake", "powder"]):
            return "default_protein_source"
        elif any(w in value_lower for w in ["morning", "evening", "night"]):
            return "preferred_workout_time"
        else:
            return f"preference_{value[:30].replace(' ', '_')}"

    # -----------------------------------------------------------------------
    # Correction learning
    # -----------------------------------------------------------------------

    def save_correction(self, original: str, corrected: str, context: str = "") -> AgentMemory:
        """Save a user correction for future accuracy improvement"""
        key = f"correction_{original[:40].replace(' ', '_')}"
        value = {"original": original, "corrected": corrected, "context": context}
        return self.save(TYPE_CORRECTION, key, value, confidence=1.0)

    def detect_and_save_correction(self, user_message: str, last_agent_response: str) -> Optional[str]:
        """Detect correction patterns and save them"""
        message_lower = user_message.lower()

        correction_triggers = [
            "actually", "no it was", "that was", "i meant", "not that",
            "wrong", "incorrect", "that's not right", "correction"
        ]

        if any(trigger in message_lower for trigger in correction_triggers):
            self.save_correction(
                original=last_agent_response[:100],
                corrected=user_message,
                context="user_correction"
            )
            return "Got it - I'll remember that for next time."

        return None

    # -----------------------------------------------------------------------
    # Exercise weight memory
    # -----------------------------------------------------------------------

    def save_exercise_weight(self, exercise_name: str, weight_kg: float, sets: int = 3, reps: int = 10):
        """Save typical weight for an exercise"""
        key = exercise_name.lower().replace(" ", "_")
        value = {
            "weight_kg": weight_kg,
            "sets": sets,
            "reps": reps,
            "logged_at": datetime.utcnow().isoformat()
        }
        return self.save(TYPE_EXERCISE, key, value, confidence=1.0)

    def get_exercise_weight(self, exercise_name: str) -> Optional[Dict]:
        """Get typical weight for an exercise"""
        key = exercise_name.lower().replace(" ", "_")
        return self.get(TYPE_EXERCISE, key)

    def get_all_exercise_weights(self) -> Dict[str, Any]:
        """Get all saved exercise weights"""
        return self.get_all_by_type(TYPE_EXERCISE)

    def get_exercise_weights_as_prompt_text(self) -> str:
        """Format exercise weights for prompt injection"""
        weights = self.get_all_exercise_weights()
        if not weights:
            return ""
        lines = ["User's typical exercise weights:"]
        for exercise, data in weights.items():
            if isinstance(data, dict):
                lines.append(
                    f"- {exercise.replace('_', ' ')}: "
                    f"{data.get('sets', 3)}x{data.get('reps', 10)} @ {data.get('weight_kg', 0)}kg"
                )
        return "\n".join(lines)

    # -----------------------------------------------------------------------
    # Pattern recognition
    # -----------------------------------------------------------------------

    def save_pattern(self, pattern_key: str, pattern_data: Dict, confidence: float = 0.7):
        """Save a detected behavioral pattern"""
        return self.save(TYPE_PATTERN, pattern_key, pattern_data, confidence=confidence)

    def get_patterns(self) -> Dict[str, Any]:
        """Get all detected patterns"""
        return self.get_all_by_type(TYPE_PATTERN)

    def analyze_and_save_patterns(self, nutrition_context, workout_context) -> List[str]:
        """
        Analyze context data and save detected patterns.
        Returns list of detected pattern descriptions.
        """
        detected = []

        # Pattern: skips breakfast
        if (nutrition_context and
                nutrition_context.meals_logged_today == 0 and
                datetime.utcnow().hour >= 12):
            existing = self.get(TYPE_PATTERN, "skips_breakfast")
            count = (existing or {}).get("count", 0) + 1
            self.save_pattern("skips_breakfast", {"count": count, "description": "Often skips breakfast"}, confidence=min(count * 0.2, 0.9))
            if count >= 3:
                detected.append("skips breakfast regularly")

        # Pattern: consistent workout days
        if workout_context and workout_context.workouts_this_week >= 4:
            self.save_pattern("high_frequency_trainer", {
                "workouts_per_week": workout_context.workouts_this_week,
                "description": "Trains 4+ times per week"
            }, confidence=0.8)
            detected.append("high frequency trainer")

        # Pattern: workout streak
        if workout_context and workout_context.workout_streak >= 7:
            self.save_pattern("streak_maintainer", {
                "streak": workout_context.workout_streak,
                "description": f"Maintains {workout_context.workout_streak}+ day streaks"
            }, confidence=0.9)
            detected.append(f"{workout_context.workout_streak}-day streak maintainer")

        return detected

    def get_patterns_as_prompt_text(self) -> str:
        """Format patterns for prompt injection"""
        patterns = self.get_patterns()
        if not patterns:
            return ""
        lines = ["Detected user patterns:"]
        for key, data in patterns.items():
            if isinstance(data, dict) and "description" in data:
                lines.append(f"- {data['description']}")
        return "\n".join(lines)

    # -----------------------------------------------------------------------
    # Feedback
    # -----------------------------------------------------------------------

    def save_feedback(self, message_id: str, rating: str, comment: str = ""):
        """Save user feedback on agent response (thumbs up/down)"""
        return self.save(TYPE_FEEDBACK, message_id, {
            "rating": rating,
            "comment": comment,
            "timestamp": datetime.utcnow().isoformat()
        }, confidence=1.0)

    # -----------------------------------------------------------------------
    # Full context for prompt injection
    # -----------------------------------------------------------------------

    def get_full_memory_prompt_text(self) -> str:
        """
        Get all learned memory formatted for injection into agent system prompt.
        This is the main method called at session start.
        """
        sections = []

        prefs = self.get_preferences_as_prompt_text()
        if prefs:
            sections.append(prefs)

        weights = self.get_exercise_weights_as_prompt_text()
        if weights:
            sections.append(weights)

        patterns = self.get_patterns_as_prompt_text()
        if patterns:
            sections.append(patterns)

        return "\n\n".join(sections)


# ---------------------------------------------------------------------------
# Session tracking
# ---------------------------------------------------------------------------

class SessionTracker:
    """Tracks agent sessions in PostgreSQL for analytics"""

    def __init__(self, db: Session):
        self.db = db

    def start_session(self, user_id: str, session_id: str, agent_type: str = "react",
                      context_snapshot: Optional[Dict] = None) -> AgentSession:
        session = AgentSession(
            id=session_id,
            user_id=user_id,
            agent_type=agent_type,
            context_snapshot=context_snapshot
        )
        self.db.add(session)
        self.db.commit()
        return session

    def end_session(self, session_id: str, message_count: int):
        session = self.db.query(AgentSession).filter(AgentSession.id == session_id).first()
        if session:
            session.session_end = datetime.utcnow()
            session.message_count = message_count
            self.db.commit()

    def get_user_session_stats(self, user_id: str) -> Dict:
        sessions = self.db.query(AgentSession).filter(
            AgentSession.user_id == user_id
        ).all()

        total = len(sessions)
        total_messages = sum(s.message_count for s in sessions)
        avg_messages = total_messages / total if total > 0 else 0

        return {
            "total_sessions": total,
            "total_messages": int(total_messages),
            "avg_messages_per_session": round(avg_messages, 1)
        }
