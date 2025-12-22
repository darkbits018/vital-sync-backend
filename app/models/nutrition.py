"""
Nutrition and meal related models
"""
import uuid
from datetime import datetime, date
from sqlalchemy import Column, String, Integer, Float, DateTime, Date, Enum, ForeignKey, Text, Boolean
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
import enum

from app.database import Base


class MealTypeEnum(str, enum.Enum):
    breakfast = "breakfast"
    lunch = "lunch"
    dinner = "dinner"
    snack = "snack"


class Meal(Base):
    __tablename__ = "meals"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String(200), nullable=False)
    calories = Column(Integer, nullable=False)      # 1-5000
    protein = Column(Float, nullable=False)         # 0-200g
    carbs = Column(Float, nullable=False)           # 0-500g
    fat = Column(Float, nullable=False)             # 0-200g
    fiber = Column(Float, nullable=True)            # 0-100g
    sugar = Column(Float, nullable=True)            # 0-200g
    date = Column(Date, nullable=False, index=True)
    meal_type = Column(Enum(MealTypeEnum), nullable=False)
    image_url = Column(String, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    user = relationship("User", back_populates="meals")

    def __repr__(self):
        return f"<Meal(id={self.id}, name='{self.name}', calories={self.calories})>"


class MealPreset(Base):
    __tablename__ = "meal_presets"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String(200), nullable=False)
    calories = Column(Integer, nullable=False)
    protein = Column(Float, nullable=False)
    carbs = Column(Float, nullable=False)
    fat = Column(Float, nullable=False)
    fiber = Column(Float, nullable=True)
    sugar = Column(Float, nullable=True)
    meal_type = Column(Enum(MealTypeEnum), nullable=False)
    image_url = Column(String, nullable=True)
    notes = Column(Text, nullable=True)
    usage_count = Column(Integer, default=0)
    is_public = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    user = relationship("User")

    def __repr__(self):
        return f"<MealPreset(id={self.id}, name='{self.name}', usage_count={self.usage_count})>"