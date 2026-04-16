"""Agent memory and learning models - per-user persistent storage"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Float, DateTime, ForeignKey, Text, Index
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship

from app.database import Base


class AgentMemory(Base):
    """
    Per-user persistent memory for the AI agent.
    Stores preferences, corrections, patterns, and learned behaviors.
    Each row is scoped to a single user - no cross-user data leakage.
    """
    __tablename__ = "agent_memory"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)

    # Type of memory:
    # 'preference'  - user stated habit ("I always use olive oil")
    # 'correction'  - user corrected the agent ("that was 150g not 100g")
    # 'pattern'     - detected behavioral pattern ("skips breakfast on weekdays")
    # 'exercise'    - typical weight for an exercise ("squats: usually 100kg")
    # 'feedback'    - explicit thumbs up/down on a response
    memory_type = Column(String(50), nullable=False, index=True)

    # Structured key for lookup (e.g. "default_cooking_oil", "squat_weight", "breakfast_habit")
    memory_key = Column(String(100), nullable=False)

    # Flexible JSON value
    memory_value = Column(JSONB, nullable=False)

    # How confident we are in this memory (1.0 = explicit user statement, 0.5 = inferred)
    confidence_score = Column(Float, default=1.0, nullable=False)

    # How many times this memory has been reinforced
    reinforcement_count = Column(Float, default=1, nullable=False)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    user = relationship("User", back_populates="agent_memories")

    # Composite index for fast per-user lookups by type+key
    __table_args__ = (
        Index("ix_agent_memory_user_type_key", "user_id", "memory_type", "memory_key"),
    )

    def __repr__(self):
        return f"<AgentMemory(user={self.user_id}, type={self.memory_type}, key={self.memory_key})>"


class AgentSession(Base):
    """Tracks agent conversation sessions for analytics and debugging"""
    __tablename__ = "agent_sessions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    session_start = Column(DateTime, default=datetime.utcnow, nullable=False)
    session_end = Column(DateTime, nullable=True)
    message_count = Column(Float, default=0, nullable=False)
    agent_type = Column(String(20), default="react", nullable=False)  # 'react' or 'langgraph'
    context_snapshot = Column(JSONB, nullable=True)  # snapshot of user context at session start
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    user = relationship("User", back_populates="agent_sessions")

    def __repr__(self):
        return f"<AgentSession(user={self.user_id}, start={self.session_start})>"
