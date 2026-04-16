"""
Proactive notification tasks - AI-driven health check-ins.
These run on schedule via Celery Beat and send contextual notifications.
"""
import logging
from datetime import datetime, date, timedelta
from typing import List

from celery_app import celery_app

logger = logging.getLogger(__name__)


def _get_db():
    """Get a DB session for use in Celery tasks"""
    from app.database import SessionLocal
    return SessionLocal()


def _get_all_active_user_ids(db) -> List[str]:
    """Get all users who have push tokens (opted in to notifications)"""
    from app.models.notification import PushSubscription
    subs = db.query(PushSubscription.user_id).filter(
        PushSubscription.is_active == True
    ).distinct().all()
    return [str(s.user_id) for s in subs]


# ---------------------------------------------------------------------------
# Task: Noon nutrition check
# ---------------------------------------------------------------------------

@celery_app.task(name="app.tasks.notifications.check_lunch_logged", bind=True, max_retries=2)
def check_lunch_logged(self):
    """
    Noon check: if user hasn't logged any meals today, send a gentle nudge.
    Only sends if user has push tokens (opted in).
    """
    db = _get_db()
    try:
        from app.services.notification_service import NotificationService
        from app.services.nutrition_service import NutritionService

        notification_service = NotificationService(db)
        user_ids = _get_all_active_user_ids(db)
        sent = 0

        for user_id in user_ids:
            try:
                nutrition_service = NutritionService(db)
                today = date.today()
                daily_totals = nutrition_service.get_daily_macro_totals(user_id, today)

                if daily_totals.meal_count == 0:
                    notification_service.send(
                        user_id=user_id,
                        title="Don't forget to log your meals 🍽️",
                        body="You haven't logged anything today. Tell me what you've eaten and I'll track it for you!",
                        notification_type="nutrition",
                        source="ai_agent",
                        action_url="/chat"
                    )
                    sent += 1

            except Exception as e:
                logger.error(f"Noon check failed for user {user_id}: {e}")

        logger.info(f"Noon nutrition check: sent {sent}/{len(user_ids)} nudges")
        return {"sent": sent, "total_users": len(user_ids)}

    except Exception as e:
        logger.error(f"check_lunch_logged task failed: {e}")
        raise self.retry(exc=e, countdown=300)
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Task: Evening nutrition check
# ---------------------------------------------------------------------------

@celery_app.task(name="app.tasks.notifications.check_evening_nutrition", bind=True, max_retries=2)
def check_evening_nutrition(self):
    """
    Evening check: analyze protein gap and calorie status.
    Sends personalized message based on user's goal and current intake.
    """
    db = _get_db()
    try:
        from app.services.notification_service import NotificationService
        from app.services.nutrition_service import NutritionService
        from app.services.analytics_service import AnalyticsService
        from app.services.user_service import UserService

        notification_service = NotificationService(db)
        user_ids = _get_all_active_user_ids(db)
        sent = 0

        for user_id in user_ids:
            try:
                nutrition_service = NutritionService(db)
                analytics_service = AnalyticsService(db)
                user_service = UserService(db)

                today = date.today()
                daily_totals = nutrition_service.get_daily_macro_totals(user_id, today)
                user = user_service.get_user_by_id(user_id)

                if not user:
                    continue

                # Get macro targets
                try:
                    targets = analytics_service.get_macro_targets(user_id)
                    protein_goal = targets.get("protein", 150)
                    calorie_goal = targets.get("calories", 2000)
                except Exception:
                    protein_goal = 150
                    calorie_goal = 2000

                protein_gap = protein_goal - daily_totals.total_protein
                calorie_pct = daily_totals.total_calories / calorie_goal if calorie_goal > 0 else 1

                # Build contextual message
                title = None
                body = None

                if protein_gap > 30:
                    title = f"You're {round(protein_gap)}g short on protein 💪"
                    body = f"You've had {round(daily_totals.total_protein)}g of your {round(protein_goal)}g protein goal. Add a high-protein snack before bed!"
                elif user.goal == "lose_weight" and calorie_pct > 1.1:
                    over = round(daily_totals.total_calories - calorie_goal)
                    title = f"You're {over} calories over today 📊"
                    body = "Keep dinner light - focus on vegetables and lean protein to balance out."
                elif user.goal in ["build_muscle", "gain_weight"] and calorie_pct < 0.8:
                    under = round(calorie_goal - daily_totals.total_calories)
                    title = f"You need {under} more calories today 🍽️"
                    body = "For muscle building, hitting your calorie goal is essential. Add a calorie-dense snack!"
                elif daily_totals.meal_count >= 3 and protein_gap <= 10:
                    title = "Great nutrition day! 🎉"
                    body = f"You've hit {round(daily_totals.total_protein)}g protein and {round(daily_totals.total_calories)} calories. Keep it up!"

                if title and body:
                    notification_service.send(
                        user_id=user_id,
                        title=title,
                        body=body,
                        notification_type="nutrition",
                        source="ai_agent",
                        action_url="/chat"
                    )
                    sent += 1

            except Exception as e:
                logger.error(f"Evening check failed for user {user_id}: {e}")

        logger.info(f"Evening nutrition check: sent {sent}/{len(user_ids)} notifications")
        return {"sent": sent, "total_users": len(user_ids)}

    except Exception as e:
        logger.error(f"check_evening_nutrition task failed: {e}")
        raise self.retry(exc=e, countdown=300)
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Task: Weekly progress summary
# ---------------------------------------------------------------------------

@celery_app.task(name="app.tasks.notifications.send_weekly_summary", bind=True, max_retries=2)
def send_weekly_summary(self):
    """
    Sunday evening: send personalized weekly progress summary.
    Uses goal tracker to generate the summary.
    """
    db = _get_db()
    try:
        from app.services.notification_service import NotificationService
        from app.services.workout_service import WorkoutService
        from app.services.user_service import UserService
        from app.ai_agent.intelligence.goal_tracker import GoalTracker
        from app.ai_agent.intelligence.context_manager import ContextManager

        notification_service = NotificationService(db)
        user_ids = _get_all_active_user_ids(db)
        sent = 0

        context_manager = ContextManager()
        goal_tracker = GoalTracker()

        for user_id in user_ids:
            try:
                context = context_manager.get_complete_context(user_id, "", db)
                progress = goal_tracker.analyze_progress(context)
                workout_ctx = context.get("workout")

                # Build summary
                workouts_this_week = workout_ctx.workout_streak if workout_ctx else 0
                streak = workout_ctx.workout_streak if workout_ctx else 0

                if progress.milestone:
                    title = f"🏆 {progress.milestone[:60]}"
                else:
                    title = "Your weekly health summary is ready 📊"

                body = f"{progress.summary} | {progress.recommendation[:100]}"

                if streak >= 5:
                    body = f"🔥 {streak}-day streak! " + body

                notification_service.send(
                    user_id=user_id,
                    title=title,
                    body=body,
                    notification_type="goal",
                    source="ai_agent",
                    action_url="/chat",
                    extra_data={"goal_status": progress.status.value, "trend": progress.weekly_trend}
                )
                sent += 1

            except Exception as e:
                logger.error(f"Weekly summary failed for user {user_id}: {e}")

        logger.info(f"Weekly summary: sent {sent}/{len(user_ids)} notifications")
        return {"sent": sent, "total_users": len(user_ids)}

    except Exception as e:
        logger.error(f"send_weekly_summary task failed: {e}")
        raise self.retry(exc=e, countdown=300)
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Task: Medicine reminders
# ---------------------------------------------------------------------------

@celery_app.task(name="app.tasks.notifications.send_medicine_reminders", bind=True, max_retries=2)
def send_medicine_reminders(self):
    """
    Every 15 minutes: check for medicine reminders due in the next 15 minutes.
    """
    db = _get_db()
    try:
        from app.services.notification_service import NotificationService
        from app.services.medicine_service import MedicineService
        from app.models.medicine import MedicineReminder

        notification_service = NotificationService(db)
        now = datetime.utcnow()
        window_end = now + timedelta(minutes=15)

        # Find reminders due in the next 15 minutes that haven't been sent
        due_reminders = db.query(MedicineReminder).filter(
            MedicineReminder.scheduled_time >= now,
            MedicineReminder.scheduled_time <= window_end,
            MedicineReminder.status == "pending"
        ).all()

        sent = 0
        for reminder in due_reminders:
            try:
                medicine = reminder.medicine
                user_id = str(medicine.user_id)

                notification_service.send(
                    user_id=user_id,
                    title=f"Time to take {medicine.name} 💊",
                    body=f"{medicine.dosage} - {medicine.timing_with_meals.replace('_', ' ')}",
                    notification_type="medicine",
                    source="medicine_reminder",
                    action_url="/medicines",
                    extra_data={"reminder_id": str(reminder.id), "medicine_id": str(medicine.id)}
                )
                sent += 1

            except Exception as e:
                logger.error(f"Medicine reminder failed for reminder {reminder.id}: {e}")

        logger.info(f"Medicine reminders: sent {sent}/{len(due_reminders)}")
        return {"sent": sent, "due": len(due_reminders)}

    except Exception as e:
        logger.error(f"send_medicine_reminders task failed: {e}")
        raise self.retry(exc=e, countdown=60)
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Task: Workout gap nudge
# ---------------------------------------------------------------------------

@celery_app.task(name="app.tasks.notifications.check_workout_gap", bind=True, max_retries=2)
def check_workout_gap(self):
    """
    Daily 10am: if user hasn't worked out in 3+ days, send a gentle nudge.
    """
    db = _get_db()
    try:
        from app.services.notification_service import NotificationService
        from app.services.workout_service import WorkoutService

        notification_service = NotificationService(db)
        user_ids = _get_all_active_user_ids(db)
        sent = 0

        for user_id in user_ids:
            try:
                workout_service = WorkoutService(db)
                workouts, _ = workout_service.get_workouts(user_id=user_id, limit=1, offset=0)

                if not workouts:
                    continue

                last_workout = workouts[0]
                days_since = (date.today() - last_workout.date).days

                if days_since == 3:
                    title = "Ready to get back at it? 💪"
                    body = f"It's been 3 days since your last workout. Even a 20-minute session keeps momentum going!"
                elif days_since == 5:
                    title = "Your muscles miss you 😄"
                    body = f"5 days since your last workout. A quick session today will help you get back on track."
                elif days_since >= 7:
                    title = "Let's restart your streak 🔥"
                    body = f"It's been {days_since} days - no judgment! Tell me what workout you want to do today."
                else:
                    continue

                notification_service.send(
                    user_id=user_id,
                    title=title,
                    body=body,
                    notification_type="workout",
                    source="ai_agent",
                    action_url="/chat"
                )
                sent += 1

            except Exception as e:
                logger.error(f"Workout gap check failed for user {user_id}: {e}")

        logger.info(f"Workout gap check: sent {sent}/{len(user_ids)} nudges")
        return {"sent": sent, "total_users": len(user_ids)}

    except Exception as e:
        logger.error(f"check_workout_gap task failed: {e}")
        raise self.retry(exc=e, countdown=300)
    finally:
        db.close()
