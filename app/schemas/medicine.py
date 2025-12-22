"""
Medicine tracking Pydantic schemas
"""
from datetime import datetime, date, time
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, validator
from uuid import UUID

from app.models.medicine import (
    MedicineUnitEnum, 
    FrequencyEnum, 
    TimingEnum, 
    MealTypeEnum, 
    ReminderStatusEnum
)


class CustomFrequency(BaseModel):
    times: int = Field(..., ge=1, le=24, description="Number of times per interval")
    interval: str = Field(..., regex="^(hours|days|weeks)$", description="Interval type")


class MedicineBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=200, description="Medicine name")
    dosage: str = Field(..., min_length=1, max_length=50, description="Dosage amount")
    unit: MedicineUnitEnum = Field(..., description="Dosage unit")
    frequency: FrequencyEnum = Field(..., description="Frequency of medication")
    custom_frequency: Optional[CustomFrequency] = Field(None, description="Custom frequency if frequency is 'custom'")
    timing: TimingEnum = Field(..., description="When to take medicine relative to meals")
    meal_type: Optional[MealTypeEnum] = Field(None, description="Specific meal type if timing is meal-related")
    timing_offset: Optional[int] = Field(None, ge=0, le=120, description="Minutes before/after meal")
    reminder_times: List[str] = Field(..., min_items=1, max_items=8, description="Reminder times in HH:MM format")
    start_date: date = Field(..., description="Start date for medication")
    end_date: Optional[date] = Field(None, description="End date for medication")
    notes: Optional[str] = Field(None, max_length=1000, description="Additional notes")
    side_effects: Optional[List[str]] = Field(None, max_items=20, description="Known side effects")
    food_interactions: Optional[List[str]] = Field(None, max_items=20, description="Food interactions")
    image_url: Optional[str] = Field(None, max_length=500, description="Medicine image URL")
    color: Optional[str] = Field(None, regex="^#[0-9A-Fa-f]{6}$", description="Hex color code")
    shape: Optional[str] = Field(None, max_length=50, description="Medicine shape/form")

    @validator('reminder_times')
    def validate_reminder_times(cls, v):
        """Validate reminder times are in HH:MM format"""
        for time_str in v:
            try:
                time.fromisoformat(time_str)
            except ValueError:
                raise ValueError(f"Invalid time format: {time_str}. Use HH:MM format")
        return v

    @validator('end_date')
    def validate_end_date(cls, v, values):
        """Validate end date is after start date"""
        if v and 'start_date' in values and v <= values['start_date']:
            raise ValueError("End date must be after start date")
        return v

    @validator('custom_frequency')
    def validate_custom_frequency(cls, v, values):
        """Validate custom frequency is provided when frequency is custom"""
        if values.get('frequency') == FrequencyEnum.custom and not v:
            raise ValueError("Custom frequency is required when frequency is 'custom'")
        return v


class MedicineCreate(MedicineBase):
    pass


class MedicineUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    dosage: Optional[str] = Field(None, min_length=1, max_length=50)
    unit: Optional[MedicineUnitEnum] = None
    frequency: Optional[FrequencyEnum] = None
    custom_frequency: Optional[CustomFrequency] = None
    timing: Optional[TimingEnum] = None
    meal_type: Optional[MealTypeEnum] = None
    timing_offset: Optional[int] = Field(None, ge=0, le=120)
    reminder_times: Optional[List[str]] = Field(None, min_items=1, max_items=8)
    end_date: Optional[date] = None
    is_active: Optional[bool] = None
    notes: Optional[str] = Field(None, max_length=1000)
    side_effects: Optional[List[str]] = Field(None, max_items=20)
    food_interactions: Optional[List[str]] = Field(None, max_items=20)
    image_url: Optional[str] = Field(None, max_length=500)
    color: Optional[str] = Field(None, regex="^#[0-9A-Fa-f]{6}$")
    shape: Optional[str] = Field(None, max_length=50)

    @validator('reminder_times')
    def validate_reminder_times(cls, v):
        """Validate reminder times are in HH:MM format"""
        if v:
            for time_str in v:
                try:
                    time.fromisoformat(time_str)
                except ValueError:
                    raise ValueError(f"Invalid time format: {time_str}. Use HH:MM format")
        return v


class MedicineResponse(MedicineBase):
    id: UUID
    user_id: UUID
    is_active: bool
    created_at: datetime
    updated_at: datetime
    last_taken: Optional[datetime]
    missed_doses: int
    total_doses: int
    adherence_rate: Optional[float] = Field(None, description="Calculated adherence percentage")

    class Config:
        from_attributes = True

    @classmethod
    def from_orm(cls, medicine):
        """Create response from ORM model with calculated adherence rate"""
        data = {
            'id': medicine.id,
            'user_id': medicine.user_id,
            'name': medicine.name,
            'dosage': medicine.dosage,
            'unit': medicine.unit,
            'frequency': medicine.frequency,
            'custom_frequency': medicine.custom_frequency,
            'timing': medicine.timing,
            'meal_type': medicine.meal_type,
            'timing_offset': medicine.timing_offset,
            'reminder_times': medicine.reminder_times,
            'start_date': medicine.start_date,
            'end_date': medicine.end_date,
            'is_active': medicine.is_active,
            'notes': medicine.notes,
            'side_effects': medicine.side_effects,
            'food_interactions': medicine.food_interactions,
            'image_url': medicine.image_url,
            'color': medicine.color,
            'shape': medicine.shape,
            'created_at': medicine.created_at,
            'updated_at': medicine.updated_at,
            'last_taken': medicine.last_taken,
            'missed_doses': medicine.missed_doses,
            'total_doses': medicine.total_doses,
        }
        
        # Calculate adherence rate
        if medicine.total_doses > 0:
            taken_doses = medicine.total_doses - medicine.missed_doses
            data['adherence_rate'] = round((taken_doses / medicine.total_doses) * 100, 1)
        else:
            data['adherence_rate'] = None
            
        return cls(**data)


class MedicineListResponse(BaseModel):
    medicines: List[MedicineResponse]
    total: int
    has_more: bool


# Medicine Reminder Schemas
class MedicineReminderBase(BaseModel):
    scheduled_time: datetime
    reminder_time: time
    notes: Optional[str] = Field(None, max_length=1000)


class MedicineReminderCreate(MedicineReminderBase):
    medicine_id: UUID


class MedicineReminderUpdate(BaseModel):
    scheduled_time: Optional[datetime] = None
    reminder_time: Optional[time] = None
    notes: Optional[str] = Field(None, max_length=1000)
    snooze_until: Optional[datetime] = None


class MedicineReminderResponse(MedicineReminderBase):
    id: UUID
    medicine_id: UUID
    user_id: UUID
    status: ReminderStatusEnum
    taken_at: Optional[datetime]
    snooze_count: int
    snooze_until: Optional[datetime]
    created_at: datetime
    updated_at: datetime
    medicine_name: Optional[str] = Field(None, description="Medicine name for convenience")

    class Config:
        from_attributes = True


class MedicineReminderListResponse(BaseModel):
    reminders: List[MedicineReminderResponse]
    total: int
    has_more: bool


# Medicine Log Schemas
class MedicineLogBase(BaseModel):
    taken_at: datetime
    dosage_taken: Optional[str] = Field(None, max_length=50)
    status: ReminderStatusEnum
    side_effects_experienced: Optional[List[str]] = Field(None, max_items=20)
    effectiveness_rating: Optional[int] = Field(None, ge=1, le=5)
    notes: Optional[str] = Field(None, max_length=1000)


class MedicineLogCreate(MedicineLogBase):
    medicine_id: UUID
    reminder_id: Optional[UUID] = None
    scheduled_time: Optional[datetime] = None


class MedicineLogUpdate(BaseModel):
    dosage_taken: Optional[str] = Field(None, max_length=50)
    side_effects_experienced: Optional[List[str]] = Field(None, max_items=20)
    effectiveness_rating: Optional[int] = Field(None, ge=1, le=5)
    notes: Optional[str] = Field(None, max_length=1000)


class MedicineLogResponse(MedicineLogBase):
    id: UUID
    medicine_id: UUID
    user_id: UUID
    reminder_id: Optional[UUID]
    scheduled_time: Optional[datetime]
    created_at: datetime
    medicine_name: Optional[str] = Field(None, description="Medicine name for convenience")

    class Config:
        from_attributes = True


class MedicineLogListResponse(BaseModel):
    logs: List[MedicineLogResponse]
    total: int
    has_more: bool


# Action Schemas
class MarkReminderTakenRequest(BaseModel):
    taken_at: Optional[datetime] = Field(None, description="When medicine was taken, defaults to now")
    dosage_taken: Optional[str] = Field(None, max_length=50, description="Actual dosage if different")
    side_effects_experienced: Optional[List[str]] = Field(None, max_items=20)
    effectiveness_rating: Optional[int] = Field(None, ge=1, le=5)
    notes: Optional[str] = Field(None, max_length=1000)


class MarkReminderMissedRequest(BaseModel):
    notes: Optional[str] = Field(None, max_length=1000, description="Reason for missing")


class SnoozeReminderRequest(BaseModel):
    snooze_minutes: int = Field(..., ge=5, le=120, description="Minutes to snooze (5-120)")


# Statistics Schemas
class MedicineAdherenceStats(BaseModel):
    total_medicines: int
    active_medicines: int
    total_doses_scheduled: int
    doses_taken: int
    doses_missed: int
    overall_adherence_rate: float
    adherence_by_medicine: List[Dict[str, Any]]
    recent_activity: List[Dict[str, Any]]


class MedicineInteractionCheck(BaseModel):
    medicine_names: List[str] = Field(..., min_items=1, max_items=10)


class MedicineInteractionResult(BaseModel):
    interactions_found: bool
    interactions: List[Dict[str, Any]]
    warnings: List[str]
    recommendations: List[str]