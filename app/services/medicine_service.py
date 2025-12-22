"""
Medicine tracking service
"""
from datetime import datetime, date, time, timedelta
from typing import List, Optional, Tuple, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func
from uuid import UUID

from app.models.medicine import (
    Medicine, 
    MedicineReminder, 
    MedicineLog,
    ReminderStatusEnum,
    FrequencyEnum
)
from app.schemas.medicine import (
    MedicineCreate,
    MedicineUpdate,
    MedicineReminderCreate,
    MedicineReminderUpdate,
    MedicineLogCreate,
    MarkReminderTakenRequest,
    MarkReminderMissedRequest,
    SnoozeReminderRequest
)


class MedicineService:
    def __init__(self, db: Session):
        self.db = db

    async def get_medicines(
        self,
        user_id: str,
        is_active: Optional[bool] = None,
        limit: int = 50,
        offset: int = 0
    ) -> Tuple[List[Medicine], int]:
        """Get user's medicines with filtering and pagination"""
        query = self.db.query(Medicine).filter(Medicine.user_id == UUID(user_id))
        
        if is_active is not None:
            query = query.filter(Medicine.is_active == is_active)
        
        # Order by active status first, then by created date
        query = query.order_by(Medicine.is_active.desc(), Medicine.created_at.desc())
        
        total = query.count()
        medicines = query.offset(offset).limit(limit).all()
        
        return medicines, total

    async def create_medicine(self, user_id: str, medicine_data: MedicineCreate) -> Medicine:
        """Create a new medicine entry"""
        medicine = Medicine(
            user_id=UUID(user_id),
            **medicine_data.dict()
        )
        
        self.db.add(medicine)
        self.db.commit()
        self.db.refresh(medicine)
        
        # Create initial reminders
        await self._create_reminders_for_medicine(medicine)
        
        return medicine

    async def get_medicine_by_id(self, medicine_id: str, user_id: str) -> Optional[Medicine]:
        """Get specific medicine by ID"""
        return self.db.query(Medicine).filter(
            Medicine.id == UUID(medicine_id),
            Medicine.user_id == UUID(user_id)
        ).first()

    async def update_medicine(
        self, 
        medicine_id: str, 
        user_id: str, 
        update_data: MedicineUpdate
    ) -> Optional[Medicine]:
        """Update an existing medicine"""
        medicine = await self.get_medicine_by_id(medicine_id, user_id)
        
        if not medicine:
            return None
        
        update_dict = update_data.dict(exclude_unset=True)
        
        for field, value in update_dict.items():
            setattr(medicine, field, value)
        
        medicine.updated_at = datetime.utcnow()
        
        self.db.commit()
        self.db.refresh(medicine)
        
        # If reminder times changed, update reminders
        if 'reminder_times' in update_dict:
            await self._update_reminders_for_medicine(medicine)
        
        return medicine

    async def delete_medicine(self, medicine_id: str, user_id: str) -> bool:
        """Delete a medicine (soft delete by setting is_active to False)"""
        medicine = await self.get_medicine_by_id(medicine_id, user_id)
        
        if not medicine:
            return False
        
        medicine.is_active = False
        medicine.updated_at = datetime.utcnow()
        
        # Cancel pending reminders
        self.db.query(MedicineReminder).filter(
            MedicineReminder.medicine_id == UUID(medicine_id),
            MedicineReminder.status == ReminderStatusEnum.pending
        ).update({
            'status': ReminderStatusEnum.skipped,
            'updated_at': datetime.utcnow()
        })
        
        self.db.commit()
        return True

    # Reminder Management
    async def get_reminders(
        self,
        user_id: str,
        medicine_id: Optional[str] = None,
        status: Optional[ReminderStatusEnum] = None,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        limit: int = 50,
        offset: int = 0
    ) -> Tuple[List[MedicineReminder], int]:
        """Get medicine reminders with filtering"""
        query = self.db.query(MedicineReminder).filter(
            MedicineReminder.user_id == UUID(user_id)
        )
        
        if medicine_id:
            query = query.filter(MedicineReminder.medicine_id == UUID(medicine_id))
        
        if status:
            query = query.filter(MedicineReminder.status == status)
        
        if start_date:
            query = query.filter(func.date(MedicineReminder.scheduled_time) >= start_date)
        
        if end_date:
            query = query.filter(func.date(MedicineReminder.scheduled_time) <= end_date)
        
        query = query.order_by(MedicineReminder.scheduled_time.desc())
        
        total = query.count()
        reminders = query.offset(offset).limit(limit).all()
        
        return reminders, total

    async def get_upcoming_reminders(
        self,
        user_id: str,
        hours_ahead: int = 24
    ) -> List[MedicineReminder]:
        """Get upcoming reminders for the next X hours"""
        now = datetime.utcnow()
        future = now + timedelta(hours=hours_ahead)
        
        reminders = self.db.query(MedicineReminder).filter(
            MedicineReminder.user_id == UUID(user_id),
            MedicineReminder.status == ReminderStatusEnum.pending,
            MedicineReminder.scheduled_time >= now,
            MedicineReminder.scheduled_time <= future
        ).order_by(MedicineReminder.scheduled_time).all()
        
        return reminders

    async def mark_reminder_taken(
        self,
        reminder_id: str,
        user_id: str,
        request_data: MarkReminderTakenRequest
    ) -> Optional[MedicineReminder]:
        """Mark a reminder as taken"""
        reminder = self.db.query(MedicineReminder).filter(
            MedicineReminder.id == UUID(reminder_id),
            MedicineReminder.user_id == UUID(user_id)
        ).first()
        
        if not reminder:
            return None
        
        taken_at = request_data.taken_at or datetime.utcnow()
        
        # Update reminder
        reminder.status = ReminderStatusEnum.taken
        reminder.taken_at = taken_at
        if request_data.notes:
            reminder.notes = request_data.notes
        reminder.updated_at = datetime.utcnow()
        
        # Update medicine stats
        medicine = reminder.medicine
        medicine.last_taken = taken_at
        medicine.total_doses += 1
        medicine.updated_at = datetime.utcnow()
        
        # Create log entry
        log = MedicineLog(
            medicine_id=reminder.medicine_id,
            user_id=UUID(user_id),
            reminder_id=reminder.id,
            taken_at=taken_at,
            scheduled_time=reminder.scheduled_time,
            dosage_taken=request_data.dosage_taken,
            status=ReminderStatusEnum.taken,
            side_effects_experienced=request_data.side_effects_experienced,
            effectiveness_rating=request_data.effectiveness_rating,
            notes=request_data.notes
        )
        
        self.db.add(log)
        self.db.commit()
        self.db.refresh(reminder)
        
        return reminder

    async def mark_reminder_missed(
        self,
        reminder_id: str,
        user_id: str,
        request_data: MarkReminderMissedRequest
    ) -> Optional[MedicineReminder]:
        """Mark a reminder as missed"""
        reminder = self.db.query(MedicineReminder).filter(
            MedicineReminder.id == UUID(reminder_id),
            MedicineReminder.user_id == UUID(user_id)
        ).first()
        
        if not reminder:
            return None
        
        # Update reminder
        reminder.status = ReminderStatusEnum.missed
        if request_data.notes:
            reminder.notes = request_data.notes
        reminder.updated_at = datetime.utcnow()
        
        # Update medicine stats
        medicine = reminder.medicine
        medicine.missed_doses += 1
        medicine.total_doses += 1
        medicine.updated_at = datetime.utcnow()
        
        # Create log entry
        log = MedicineLog(
            medicine_id=reminder.medicine_id,
            user_id=UUID(user_id),
            reminder_id=reminder.id,
            taken_at=datetime.utcnow(),
            scheduled_time=reminder.scheduled_time,
            status=ReminderStatusEnum.missed,
            notes=request_data.notes
        )
        
        self.db.add(log)
        self.db.commit()
        self.db.refresh(reminder)
        
        return reminder

    async def snooze_reminder(
        self,
        reminder_id: str,
        user_id: str,
        request_data: SnoozeReminderRequest
    ) -> Optional[MedicineReminder]:
        """Snooze a reminder"""
        reminder = self.db.query(MedicineReminder).filter(
            MedicineReminder.id == UUID(reminder_id),
            MedicineReminder.user_id == UUID(user_id),
            MedicineReminder.status == ReminderStatusEnum.pending
        ).first()
        
        if not reminder:
            return None
        
        reminder.snooze_count += 1
        reminder.snooze_until = datetime.utcnow() + timedelta(minutes=request_data.snooze_minutes)
        reminder.updated_at = datetime.utcnow()
        
        self.db.commit()
        self.db.refresh(reminder)
        
        return reminder

    # Medicine Logs
    async def get_medicine_logs(
        self,
        user_id: str,
        medicine_id: Optional[str] = None,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        limit: int = 50,
        offset: int = 0
    ) -> Tuple[List[MedicineLog], int]:
        """Get medicine logs with filtering"""
        query = self.db.query(MedicineLog).filter(
            MedicineLog.user_id == UUID(user_id)
        )
        
        if medicine_id:
            query = query.filter(MedicineLog.medicine_id == UUID(medicine_id))
        
        if start_date:
            query = query.filter(func.date(MedicineLog.taken_at) >= start_date)
        
        if end_date:
            query = query.filter(func.date(MedicineLog.taken_at) <= end_date)
        
        query = query.order_by(MedicineLog.taken_at.desc())
        
        total = query.count()
        logs = query.offset(offset).limit(limit).all()
        
        return logs, total

    # Statistics
    async def get_adherence_stats(self, user_id: str, days: int = 30) -> Dict[str, Any]:
        """Get medicine adherence statistics"""
        start_date = datetime.utcnow() - timedelta(days=days)
        
        # Get all active medicines
        medicines = self.db.query(Medicine).filter(
            Medicine.user_id == UUID(user_id),
            Medicine.is_active == True
        ).all()
        
        total_medicines = len(medicines)
        
        # Get reminders in date range
        reminders = self.db.query(MedicineReminder).filter(
            MedicineReminder.user_id == UUID(user_id),
            MedicineReminder.scheduled_time >= start_date
        ).all()
        
        total_scheduled = len(reminders)
        taken = sum(1 for r in reminders if r.status == ReminderStatusEnum.taken)
        missed = sum(1 for r in reminders if r.status == ReminderStatusEnum.missed)
        
        overall_adherence = (taken / total_scheduled * 100) if total_scheduled > 0 else 0
        
        # Per-medicine adherence
        adherence_by_medicine = []
        for medicine in medicines:
            med_reminders = [r for r in reminders if r.medicine_id == medicine.id]
            med_total = len(med_reminders)
            med_taken = sum(1 for r in med_reminders if r.status == ReminderStatusEnum.taken)
            med_adherence = (med_taken / med_total * 100) if med_total > 0 else 0
            
            adherence_by_medicine.append({
                'medicine_id': str(medicine.id),
                'medicine_name': medicine.name,
                'total_scheduled': med_total,
                'taken': med_taken,
                'missed': med_total - med_taken,
                'adherence_rate': round(med_adherence, 1)
            })
        
        # Recent activity (last 7 days)
        recent_start = datetime.utcnow() - timedelta(days=7)
        recent_logs = self.db.query(MedicineLog).filter(
            MedicineLog.user_id == UUID(user_id),
            MedicineLog.taken_at >= recent_start
        ).order_by(MedicineLog.taken_at.desc()).limit(10).all()
        
        recent_activity = []
        for log in recent_logs:
            recent_activity.append({
                'medicine_name': log.medicine.name,
                'taken_at': log.taken_at.isoformat(),
                'status': log.status.value,
                'effectiveness_rating': log.effectiveness_rating
            })
        
        return {
            'total_medicines': total_medicines,
            'active_medicines': total_medicines,
            'total_doses_scheduled': total_scheduled,
            'doses_taken': taken,
            'doses_missed': missed,
            'overall_adherence_rate': round(overall_adherence, 1),
            'adherence_by_medicine': adherence_by_medicine,
            'recent_activity': recent_activity
        }

    # Helper Methods
    async def _create_reminders_for_medicine(self, medicine: Medicine) -> None:
        """Create reminders for a medicine based on its schedule"""
        # Create reminders for the next 30 days
        current_date = medicine.start_date
        end_date = medicine.end_date or (date.today() + timedelta(days=30))
        
        # Limit to 30 days from start
        max_date = medicine.start_date + timedelta(days=30)
        if end_date > max_date:
            end_date = max_date
        
        while current_date <= end_date:
            # Check if we should create reminders for this date based on frequency
            if self._should_create_reminder_for_date(medicine, current_date):
                for reminder_time_str in medicine.reminder_times:
                    reminder_time = time.fromisoformat(reminder_time_str)
                    scheduled_datetime = datetime.combine(current_date, reminder_time)
                    
                    # Only create future reminders
                    if scheduled_datetime > datetime.utcnow():
                        reminder = MedicineReminder(
                            medicine_id=medicine.id,
                            user_id=medicine.user_id,
                            scheduled_time=scheduled_datetime,
                            reminder_time=reminder_time,
                            status=ReminderStatusEnum.pending
                        )
                        self.db.add(reminder)
            
            current_date += timedelta(days=1)
        
        self.db.commit()

    async def _update_reminders_for_medicine(self, medicine: Medicine) -> None:
        """Update reminders when medicine schedule changes"""
        # Delete future pending reminders
        self.db.query(MedicineReminder).filter(
            MedicineReminder.medicine_id == medicine.id,
            MedicineReminder.status == ReminderStatusEnum.pending,
            MedicineReminder.scheduled_time > datetime.utcnow()
        ).delete()
        
        # Create new reminders
        await self._create_reminders_for_medicine(medicine)

    def _should_create_reminder_for_date(self, medicine: Medicine, check_date: date) -> bool:
        """Check if reminders should be created for a specific date based on frequency"""
        if medicine.frequency == FrequencyEnum.as_needed:
            return False
        
        if medicine.frequency == FrequencyEnum.every_other_day:
            days_diff = (check_date - medicine.start_date).days
            return days_diff % 2 == 0
        
        if medicine.frequency == FrequencyEnum.weekly:
            return check_date.weekday() == medicine.start_date.weekday()
        
        if medicine.frequency == FrequencyEnum.monthly:
            return check_date.day == medicine.start_date.day
        
        # For daily frequencies and custom, create reminders every day
        return True
