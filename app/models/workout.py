"""
Workout and exercise related models
"""
import uuid
from datetime import datetime, date
from sqlalchemy import Column, String, Integer, Float, DateTime, Date, ForeignKey, Text, Boolean, JSON
from sqlalchemy.dialects.postgresql import UUID, ARRAY
from sqlalchemy.orm import relationship

from app.database import Base


class Workout(Base):
    __tablename__ = "workouts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String(200), nullable=False)
    date = Column(Date, nullable=False, index=True)
    duration = Column(Integer, nullable=False)      # 1-600 minutes
    calories = Column(Integer, nullable=False)      # 1-2000
    notes = Column(Text, nullable=True)
    images = Column(ARRAY(String), nullable=True)  # Array of image URLs
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    user = relationship("User", back_populates="workouts")
    exercises = relationship("Exercise", back_populates="workout", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Workout(id={self.id}, name='{self.name}', duration={self.duration})>"


class Exercise(Base):
    __tablename__ = "exercises"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workout_id = Column(UUID(as_uuid=True), ForeignKey("workouts.id"), nullable=False)
    name = Column(String(100), nullable=False)
    rest_time = Column(Integer, nullable=True)      # 0-600 seconds
    notes = Column(Text, nullable=True)
    order_index = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    workout = relationship("Workout", back_populates="exercises")
    sets = relationship("Set", back_populates="exercise", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Exercise(id={self.id}, name='{self.name}')>"


class Set(Base):
    __tablename__ = "sets"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    exercise_id = Column(UUID(as_uuid=True), ForeignKey("exercises.id"), nullable=False)
    reps = Column(Integer, nullable=False)          # 1-1000
    weight = Column(Float, nullable=False)          # 0-1000 kg
    completed = Column(Boolean, nullable=False, default=False)
    order_index = Column(Integer, nullable=False, default=0)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    exercise = relationship("Exercise", back_populates="sets")

    def __repr__(self):
        return f"<Set(id={self.id}, reps={self.reps}, weight={self.weight})>"


class WorkoutPreset(Base):
    __tablename__ = "workout_presets"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    estimated_duration = Column(Integer, nullable=True)  # minutes
    estimated_calories = Column(Integer, nullable=True)
    category = Column(String(50), nullable=True)
    difficulty_level = Column(String(20), nullable=True)  # beginner, intermediate, advanced
    exercises_data = Column(JSON, nullable=False)  # Structured exercise data
    usage_count = Column(Integer, default=0)
    is_public = Column(Boolean, default=False)
    image_url = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    user = relationship("User")

    def __repr__(self):
        return f"<WorkoutPreset(id={self.id}, name='{self.name}', usage_count={self.usage_count})>"