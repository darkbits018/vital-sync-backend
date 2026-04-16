"""Celery application configuration"""
import os
from celery import Celery
from celery.schedules import crontab

broker_url = os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/2")
result_backend = os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/2")

celery_app = Celery(
    "vital_sync",
    broker=broker_url,
    backend=result_backend,
    include=[
        "app.tasks.notifications",
        "app.tasks.analytics",
    ]
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    worker_prefetch_multiplier=1,

    # Scheduled tasks (beat schedule)
    beat_schedule={
        # Noon check - has user logged lunch?
        "noon-nutrition-check": {
            "task": "app.tasks.notifications.check_lunch_logged",
            "schedule": crontab(hour=12, minute=0),
        },
        # Evening protein gap check
        "evening-protein-check": {
            "task": "app.tasks.notifications.check_evening_nutrition",
            "schedule": crontab(hour=19, minute=0),
        },
        # Weekly progress summary (Sunday 8pm)
        "weekly-progress-summary": {
            "task": "app.tasks.notifications.send_weekly_summary",
            "schedule": crontab(hour=20, minute=0, day_of_week=0),
        },
        # Medicine reminders - check every 15 minutes
        "medicine-reminders": {
            "task": "app.tasks.notifications.send_medicine_reminders",
            "schedule": crontab(minute="*/15"),
        },
        # Workout nudge - 3+ days without workout
        "workout-nudge": {
            "task": "app.tasks.notifications.check_workout_gap",
            "schedule": crontab(hour=10, minute=0),
        },
    }
)
