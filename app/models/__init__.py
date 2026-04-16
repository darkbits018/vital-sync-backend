"""
Database models for Vital Sync Backend
"""
from app.database import Base
from app.models.user import User, MacroTargets
from app.models.nutrition import Meal, MealPreset
from app.models.workout import Workout, Exercise, Set, WorkoutPreset
from app.models.social import Friend, FriendRequest, Group, GroupMember, GroupMessage
from app.models.challenge import Challenge, ChallengeGoal, ChallengeMember, ChallengeProgress
from app.models.medicine import Medicine, MedicineReminder, MedicineLog
from app.models.rewards import (
    Reward, UserReward, Achievement, UserAchievement,
    UserPoints, PointTransaction
)
from app.models.agent_memory import AgentMemory, AgentSession
from app.models.notification import Notification, PushSubscription

__all__ = [
    "Base",
    "User", "MacroTargets",
    "Meal", "MealPreset",
    "Workout", "Exercise", "Set", "WorkoutPreset",
    "Friend", "FriendRequest", "Group", "GroupMember", "GroupMessage",
    "Challenge", "ChallengeGoal", "ChallengeMember", "ChallengeProgress",
    "Medicine", "MedicineReminder", "MedicineLog",
    "Reward", "UserReward", "Achievement", "UserAchievement", "UserPoints", "PointTransaction",
    "AgentMemory", "AgentSession",
    "Notification", "PushSubscription",
]