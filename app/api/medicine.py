"""
Medicine tracking API endpoints
"""
from datetime import date
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from uuid import UUID

from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.models.medicine import ReminderStatusEnum
from app.services.medicine_service import MedicineService
from app.schemas.medicine import (
    MedicineCreate,
    MedicineUpdate,
    MedicineResponse,
    MedicineListResponse,
    MedicineReminderResponse,
    MedicineReminderListResponse,
    MedicineLogResponse,
    MedicineLogListResponse,
    MarkReminderTakenRequest,
    MarkReminderMissedRequest,
    SnoozeReminderRequest,
    MedicineAdherenceStats,
    MedicineInteractionCheck,
    MedicineInteractionResult
)

router = APIRouter(prefix="/medicines", tags=["Medicine Tracking"])


# Medicine Management
@router.get("", response_model=MedicineListResponse)
async def get_medicines(
    is_active: Optional[bool] = Query(None, description="Filter by active status"),
    limit: int = Query(50, ge=1, le=100, description="Maximum results"),
    offset: int = Query(0, ge=0, description="Results offset"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get user's medicines with filtering and pagination
    
    - **is_active**: Filter by active status (true/false/null for all)
    - **limit**: Maximum number of results (1-100)
    - **offset**: Number of results to skip
    
    Returns paginated list of user's medicines with adherence rates
    """
    service = MedicineService(db)
    
    medicines, total = await service.get_medicines(
        user_id=str(current_user.id),
        is_active=is_active,
        limit=limit,
        offset=offset
    )
    
    return MedicineListResponse(
        medicines=[MedicineResponse.from_orm(medicine) for medicine in medicines],
        total=total,
        has_more=offset + len(medicines) < total
    )


@router.post("", response_model=MedicineResponse, status_code=status.HTTP_201_CREATED)
async def create_medicine(
    medicine_data: MedicineCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Create a new medicine entry
    
    Creates medicine and automatically generates reminders based on the schedule.
    Validates reminder times format and frequency settings.
    """
    service = MedicineService(db)
    
    try:
        medicine = await service.create_medicine(str(current_user.id), medicine_data)
        return MedicineResponse.from_orm(medicine)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create medicine"
        )


@router.get("/{medicine_id}", response_model=MedicineResponse)
async def get_medicine(
    medicine_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get specific medicine by ID"""
    service = MedicineService(db)
    medicine = await service.get_medicine_by_id(medicine_id, str(current_user.id))
    
    if not medicine:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Medicine not found"
        )
    
    return MedicineResponse.from_orm(medicine)


@router.put("/{medicine_id}", response_model=MedicineResponse)
async def update_medicine(
    medicine_id: str,
    update_data: MedicineUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Update an existing medicine
    
    Updates medicine details and regenerates reminders if schedule changes.
    """
    service = MedicineService(db)
    
    try:
        medicine = await service.update_medicine(
            medicine_id, str(current_user.id), update_data
        )
        
        if not medicine:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Medicine not found"
            )
        
        return MedicineResponse.from_orm(medicine)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update medicine"
        )


@router.delete("/{medicine_id}")
async def delete_medicine(
    medicine_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Delete a medicine (soft delete)
    
    Sets medicine as inactive and cancels pending reminders.
    """
    service = MedicineService(db)
    success = await service.delete_medicine(medicine_id, str(current_user.id))
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Medicine not found"
        )
    
    return {"message": "Medicine deleted successfully"}


# Medicine Reminders
@router.get("/reminders/upcoming", response_model=List[MedicineReminderResponse])
async def get_upcoming_reminders(
    hours_ahead: int = Query(24, ge=1, le=168, description="Hours to look ahead (1-168)"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get upcoming medicine reminders
    
    - **hours_ahead**: Number of hours to look ahead (1-168, default 24)
    
    Returns reminders scheduled for the next X hours
    """
    service = MedicineService(db)
    reminders = await service.get_upcoming_reminders(str(current_user.id), hours_ahead)
    
    return [
        MedicineReminderResponse(
            **reminder.__dict__,
            medicine_name=reminder.medicine.name
        ) for reminder in reminders
    ]


@router.get("/reminders", response_model=MedicineReminderListResponse)
async def get_reminders(
    medicine_id: Optional[str] = Query(None, description="Filter by medicine ID"),
    status: Optional[ReminderStatusEnum] = Query(None, description="Filter by status"),
    start_date: Optional[date] = Query(None, description="Filter from date"),
    end_date: Optional[date] = Query(None, description="Filter to date"),
    limit: int = Query(50, ge=1, le=100, description="Maximum results"),
    offset: int = Query(0, ge=0, description="Results offset"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get medicine reminders with filtering and pagination
    
    - **medicine_id**: Filter by specific medicine
    - **status**: Filter by reminder status
    - **start_date**: Filter from date (YYYY-MM-DD)
    - **end_date**: Filter to date (YYYY-MM-DD)
    """
    service = MedicineService(db)
    
    reminders, total = await service.get_reminders(
        user_id=str(current_user.id),
        medicine_id=medicine_id,
        status=status,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
        offset=offset
    )
    
    return MedicineReminderListResponse(
        reminders=[
            MedicineReminderResponse(
                **reminder.__dict__,
                medicine_name=reminder.medicine.name
            ) for reminder in reminders
        ],
        total=total,
        has_more=offset + len(reminders) < total
    )


@router.post("/reminders/{reminder_id}/taken", response_model=MedicineReminderResponse)
async def mark_reminder_taken(
    reminder_id: str,
    request_data: MarkReminderTakenRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Mark a reminder as taken
    
    Records when medicine was taken and creates a log entry.
    Updates medicine adherence statistics.
    """
    service = MedicineService(db)
    
    try:
        reminder = await service.mark_reminder_taken(
            reminder_id, str(current_user.id), request_data
        )
        
        if not reminder:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Reminder not found"
            )
        
        return MedicineReminderResponse(
            **reminder.__dict__,
            medicine_name=reminder.medicine.name
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to mark reminder as taken"
        )


@router.post("/reminders/{reminder_id}/missed", response_model=MedicineReminderResponse)
async def mark_reminder_missed(
    reminder_id: str,
    request_data: MarkReminderMissedRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Mark a reminder as missed
    
    Records missed dose and updates adherence statistics.
    """
    service = MedicineService(db)
    
    try:
        reminder = await service.mark_reminder_missed(
            reminder_id, str(current_user.id), request_data
        )
        
        if not reminder:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Reminder not found"
            )
        
        return MedicineReminderResponse(
            **reminder.__dict__,
            medicine_name=reminder.medicine.name
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to mark reminder as missed"
        )


@router.post("/reminders/{reminder_id}/snooze", response_model=MedicineReminderResponse)
async def snooze_reminder(
    reminder_id: str,
    request_data: SnoozeReminderRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Snooze a reminder
    
    Delays the reminder by specified minutes (5-120).
    """
    service = MedicineService(db)
    
    try:
        reminder = await service.snooze_reminder(
            reminder_id, str(current_user.id), request_data
        )
        
        if not reminder:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Reminder not found or cannot be snoozed"
            )
        
        return MedicineReminderResponse(
            **reminder.__dict__,
            medicine_name=reminder.medicine.name
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to snooze reminder"
        )


# Medicine Logs
@router.get("/logs", response_model=MedicineLogListResponse)
async def get_medicine_logs(
    medicine_id: Optional[str] = Query(None, description="Filter by medicine ID"),
    start_date: Optional[date] = Query(None, description="Filter from date"),
    end_date: Optional[date] = Query(None, description="Filter to date"),
    limit: int = Query(50, ge=1, le=100, description="Maximum results"),
    offset: int = Query(0, ge=0, description="Results offset"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get medicine logs with filtering and pagination
    
    - **medicine_id**: Filter by specific medicine
    - **start_date**: Filter from date (YYYY-MM-DD)
    - **end_date**: Filter to date (YYYY-MM-DD)
    
    Returns history of medicine taking activities
    """
    service = MedicineService(db)
    
    logs, total = await service.get_medicine_logs(
        user_id=str(current_user.id),
        medicine_id=medicine_id,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
        offset=offset
    )
    
    return MedicineLogListResponse(
        logs=[
            MedicineLogResponse(
                **log.__dict__,
                medicine_name=log.medicine.name
            ) for log in logs
        ],
        total=total,
        has_more=offset + len(logs) < total
    )


# Statistics
@router.get("/stats/adherence", response_model=MedicineAdherenceStats)
async def get_adherence_stats(
    days: int = Query(30, ge=1, le=365, description="Number of days to analyze"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get medicine adherence statistics
    
    - **days**: Number of days to analyze (1-365, default 30)
    
    Returns comprehensive adherence statistics including:
    - Overall adherence rate
    - Per-medicine adherence rates
    - Recent activity summary
    """
    service = MedicineService(db)
    
    try:
        stats = await service.get_adherence_stats(str(current_user.id), days)
        return MedicineAdherenceStats(**stats)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to calculate adherence statistics"
        )


# Medicine Interactions (Placeholder for future implementation)
@router.post("/interactions/check", response_model=MedicineInteractionResult)
async def check_medicine_interactions(
    interaction_check: MedicineInteractionCheck,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Check for medicine interactions
    
    **Note**: This is a placeholder endpoint. In production, this would integrate
    with a drug interaction database API.
    
    - **medicine_names**: List of medicine names to check (1-10)
    
    Returns potential interactions and warnings
    """
    # Placeholder implementation
    # In production, integrate with drug interaction database
    
    return MedicineInteractionResult(
        interactions_found=False,
        interactions=[],
        warnings=[
            "This is a placeholder feature. Please consult with your healthcare provider for drug interaction information."
        ],
        recommendations=[
            "Always inform your doctor about all medications you are taking",
            "Read medication labels and patient information leaflets",
            "Use a reputable drug interaction checker or consult a pharmacist"
        ]
    )