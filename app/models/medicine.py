"""
Medicine and health tracking related models
"""
import uuid
from datetime import datetime, date, time
from sqlalchemy import Column, String, Integer, Float, DateTime, Date, Time, ForeignKey, Text, Boolean, Enum, JSON
from sqlalchemy.dialects.postgresql import UUID, ARRAY
from sqlalchemy.orm import relationship
import enum

from app.database import Base


class MedicineUnitEnum(str, enum.Enum):
    mg = "mg"
    ml = "ml"
    tablets = "tablets"
    capsules = "capsules"
    drops = "drops"
    puffs = "puffs"
    units = "units"


class FrequencyEnum(str, enum.Enum):
    once_daily = "once_daily"
    twice_daily = "twice_daily"
    three_times_daily = "three_times_daily"
    four_times_daily = "four_times_daily"
    every_other_day = "every_other_day"
    weekly = "weekly"
    monthly = "monthly"
    as_needed = "as_needed"
    custom = "custom"


class TimingEnum(str, enum.Enum):
    before_meal = "before_meal"
    after_meal = "after_meal"
    with_meal = "with_meal"
    empty_stomach = "empty_stomach"
    anytime = "anytime"


class MealTypeEnum(str, enum.Enum):
    breakfast = "breakfast"
    lunch = "lunch"
    dinner = "dinner"
    any_meal = "any_meal"


class ReminderStatusEnum(str, enum.Enum):
    pending = "pending"
    taken = "taken"
    missed = "missed"
    skipped = "skipped"


class Medicine(Base):
    __tablename__ = "medicines"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String(200), nullable=False)
    dosage = Column(String(50), nullable=False)
    unit = Column(Enum(MedicineUnitEnum), nullable=False)
    frequency = Column(Enum(FrequencyEnum), nullable=False)
    custom_frequency = Column(JSON, nullable=True)  # {times: int, interval: str}
    timing = Column(Enum(TimingEnum), nullable=False)
    meal_type = Column(Enum(MealTypeEnum), nullable=True)
    timing_offset = Column(Integer, nullable=True)  # 0-120 minutes
    reminder_times = Column(ARRAY(String), nullable=False)  # Array of "HH:MM" strings
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=True)
    is_active = Column(Boolean, default=True)
    notes = Column(Text, nullable=True)
    side_effects = Column(ARRAY(String), nullable=True)  # Array of side effect strings
    food_interactions = Column(ARRAY(String), nullable=True)  # Array of food interaction strings
    image_url = Column(String, nullable=True)
    color = Column(String(7), nullable=True)  # Hex color for UI
    shape = Column(String(50), nullable=True)  # pill, capsule, liquid, etc.
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_taken = Column(DateTime, nullable=True)
    missed_doses = Column(Integer, default=0)
    total_doses = Column(Integer, default=0)

    # Relationships
    user = relationship("User", back_populates="medicines")
    reminders = relationship("MedicineReminder", back_populates="medicine", cascade="all, delete-orphan")
    logs = relationship("MedicineLog", back_populates="medicine")

    def __repr__(self):
        return f"<Medicine(id={self.id}, name='{self.name}', dosage='{self.dosage}')>"


class MedicineReminder(Base):
    __tablename__ = "medicine_reminders"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    medicine_id = Column(UUID(as_uuid=True), ForeignKey("medicines.id"), nullable=False)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    scheduled_time = Column(DateTime, nullable=False, index=True)
    reminder_time = Column(Time, nullable=False)  # Time of day for reminder
    status = Column(Enum(ReminderStatusEnum), default=ReminderStatusEnum.pending)
    taken_at = Column(DateTime, nullable=True)
    notes = Column(Text, nullable=True)
    snooze_count = Column(Integer, default=0)
    snooze_until = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    medicine = relationship("Medicine", back_populates="reminders")
    user = relationship("User")

    def __repr__(self):
        return f"<MedicineReminder(id={self.id}, scheduled_time={self.scheduled_time}, status={self.status})>"


class MedicineLog(Base):
    __tablename__ = "medicine_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    medicine_id = Column(UUID(as_uuid=True), ForeignKey("medicines.id"), nullable=False)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    reminder_id = Column(UUID(as_uuid=True), ForeignKey("medicine_reminders.id"), nullable=True)
    taken_at = Column(DateTime, nullable=False)
    scheduled_time = Column(DateTime, nullable=True)
    dosage_taken = Column(String(50), nullable=True)  # Actual dosage if different
    status = Column(Enum(ReminderStatusEnum), nullable=False)
    side_effects_experienced = Column(ARRAY(String), nullable=True)
    effectiveness_rating = Column(Integer, nullable=True)  # 1-5 scale
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    medicine = relationship("Medicine", back_populates="logs")
    user = relationship("User")
    reminder = relationship("MedicineReminder")

    def __repr__(self):
        return f"<MedicineLog(id={self.id}, taken_at={self.taken_at}, status={self.status})>"