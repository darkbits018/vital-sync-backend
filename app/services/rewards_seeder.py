"""
Rewards and Achievements Data Seeder
Populates the database with default achievements and rewards
"""
from sqlalchemy.orm import Session
from typing import List, Dict, Any
import uuid

from app.models.rewards import (
    Achievement, Reward, AchievementTypeEnum, AchievementCategoryEnum,
    DifficultyEnum, RewardTypeEnum
)


class RewardsSeeder:
    """Service for seeding default rewards and achievements"""
    
    def __init__(self, db: Session):
        self.db = db

    async def seed_default_achievements(self) -> List[Achievement]:
        """Create default achievements"""
        default_achievements = [
            # First Time Achievements
            {
                "name": "Welcome Aboard",
                "description": "Complete your profile setup and start your fitness journey",
                "achievement_type": AchievementTypeEnum.first_time,
                "category": AchievementCategoryEnum.general,
                "difficulty": DifficultyEnum.easy,
                "target_value": 1.0,
                "target_unit": "profile",
                "criteria": {"action": "profile_complete", "count": 1},
                "points_reward": 50,
                "color": "#4CAF50"
            },
            {
                "name": "First Meal",
                "description": "Log your first meal and start tracking your nutrition",
                "achievement_type": AchievementTypeEnum.first_time,
                "category": AchievementCategoryEnum.nutrition,
                "difficulty": DifficultyEnum.easy,
                "target_value": 1.0,
                "target_unit": "meal",
                "criteria": {"action": "meal_logged", "count": 1},
                "points_reward": 25,
                "color": "#FF9800"
            },
            {
                "name": "First Workout",
                "description": "Complete your first workout and begin your fitness journey",
                "achievement_type": AchievementTypeEnum.first_time,
                "category": AchievementCategoryEnum.workout,
                "difficulty": DifficultyEnum.easy,
                "target_value": 1.0,
                "target_unit": "workout",
                "criteria": {"action": "workout_completed", "count": 1},
                "points_reward": 25,
                "color": "#2196F3"
            },
            {
                "name": "Medicine Tracker",
                "description": "Add your first medicine and start tracking adherence",
                "achievement_type": AchievementTypeEnum.first_time,
                "category": AchievementCategoryEnum.medicine,
                "difficulty": DifficultyEnum.easy,
                "target_value": 1.0,
                "target_unit": "medicine",
                "criteria": {"action": "medicine_added", "count": 1},
                "points_reward": 25,
                "color": "#9C27B0"
            },
            {
                "name": "Social Butterfly",
                "description": "Add your first friend and start building your fitness community",
                "achievement_type": AchievementTypeEnum.first_time,
                "category": AchievementCategoryEnum.social,
                "difficulty": DifficultyEnum.easy,
                "target_value": 1.0,
                "target_unit": "friend",
                "criteria": {"action": "friend_added", "count": 1},
                "points_reward": 30,
                "color": "#E91E63"
            },
            
            # Milestone Achievements - Nutrition
            {
                "name": "Nutrition Novice",
                "description": "Log 10 meals and establish your nutrition tracking habit",
                "achievement_type": AchievementTypeEnum.milestone,
                "category": AchievementCategoryEnum.nutrition,
                "difficulty": DifficultyEnum.easy,
                "target_value": 10.0,
                "target_unit": "meals",
                "criteria": {"action": "meal_logged", "count": 10},
                "points_reward": 100,
                "color": "#FF9800"
            },
            {
                "name": "Nutrition Enthusiast",
                "description": "Log 50 meals and show your commitment to healthy eating",
                "achievement_type": AchievementTypeEnum.milestone,
                "category": AchievementCategoryEnum.nutrition,
                "difficulty": DifficultyEnum.medium,
                "target_value": 50.0,
                "target_unit": "meals",
                "criteria": {"action": "meal_logged", "count": 50},
                "points_reward": 250,
                "color": "#FF9800"
            },
            {
                "name": "Nutrition Master",
                "description": "Log 100 meals and become a nutrition tracking expert",
                "achievement_type": AchievementTypeEnum.milestone,
                "category": AchievementCategoryEnum.nutrition,
                "difficulty": DifficultyEnum.hard,
                "target_value": 100.0,
                "target_unit": "meals",
                "criteria": {"action": "meal_logged", "count": 100},
                "points_reward": 500,
                "color": "#FF9800"
            },
            
            # Milestone Achievements - Workout
            {
                "name": "Fitness Starter",
                "description": "Complete 5 workouts and build your exercise routine",
                "achievement_type": AchievementTypeEnum.milestone,
                "category": AchievementCategoryEnum.workout,
                "difficulty": DifficultyEnum.easy,
                "target_value": 5.0,
                "target_unit": "workouts",
                "criteria": {"action": "workout_completed", "count": 5},
                "points_reward": 100,
                "color": "#2196F3"
            },
            {
                "name": "Fitness Enthusiast",
                "description": "Complete 25 workouts and show your dedication to fitness",
                "achievement_type": AchievementTypeEnum.milestone,
                "category": AchievementCategoryEnum.workout,
                "difficulty": DifficultyEnum.medium,
                "target_value": 25.0,
                "target_unit": "workouts",
                "criteria": {"action": "workout_completed", "count": 25},
                "points_reward": 300,
                "color": "#2196F3"
            },
            {
                "name": "Fitness Champion",
                "description": "Complete 100 workouts and achieve fitness mastery",
                "achievement_type": AchievementTypeEnum.milestone,
                "category": AchievementCategoryEnum.workout,
                "difficulty": DifficultyEnum.hard,
                "target_value": 100.0,
                "target_unit": "workouts",
                "criteria": {"action": "workout_completed", "count": 100},
                "points_reward": 750,
                "color": "#2196F3"
            },
            
            # Streak Achievements
            {
                "name": "Week Warrior",
                "description": "Log meals for 7 consecutive days",
                "achievement_type": AchievementTypeEnum.streak,
                "category": AchievementCategoryEnum.nutrition,
                "difficulty": DifficultyEnum.medium,
                "target_value": 7.0,
                "target_unit": "days",
                "criteria": {"action": "daily_meal_streak", "count": 7},
                "points_reward": 200,
                "color": "#4CAF50"
            },
            {
                "name": "Consistency King",
                "description": "Log meals for 30 consecutive days",
                "achievement_type": AchievementTypeEnum.streak,
                "category": AchievementCategoryEnum.nutrition,
                "difficulty": DifficultyEnum.hard,
                "target_value": 30.0,
                "target_unit": "days",
                "criteria": {"action": "daily_meal_streak", "count": 30},
                "points_reward": 600,
                "color": "#4CAF50"
            },
            {
                "name": "Workout Streak",
                "description": "Complete workouts for 7 consecutive days",
                "achievement_type": AchievementTypeEnum.streak,
                "category": AchievementCategoryEnum.workout,
                "difficulty": DifficultyEnum.hard,
                "target_value": 7.0,
                "target_unit": "days",
                "criteria": {"action": "daily_workout_streak", "count": 7},
                "points_reward": 400,
                "color": "#4CAF50"
            },
            
            # Social Achievements
            {
                "name": "Friend Collector",
                "description": "Add 5 friends to your fitness network",
                "achievement_type": AchievementTypeEnum.milestone,
                "category": AchievementCategoryEnum.social,
                "difficulty": DifficultyEnum.medium,
                "target_value": 5.0,
                "target_unit": "friends",
                "criteria": {"action": "friend_added", "count": 5},
                "points_reward": 150,
                "color": "#E91E63"
            },
            {
                "name": "Group Leader",
                "description": "Create your first fitness group",
                "achievement_type": AchievementTypeEnum.first_time,
                "category": AchievementCategoryEnum.social,
                "difficulty": DifficultyEnum.medium,
                "target_value": 1.0,
                "target_unit": "group",
                "criteria": {"action": "group_created", "count": 1},
                "points_reward": 100,
                "color": "#E91E63"
            },
            {
                "name": "Challenge Accepted",
                "description": "Join your first fitness challenge",
                "achievement_type": AchievementTypeEnum.first_time,
                "category": AchievementCategoryEnum.challenge,
                "difficulty": DifficultyEnum.easy,
                "target_value": 1.0,
                "target_unit": "challenge",
                "criteria": {"action": "challenge_joined", "count": 1},
                "points_reward": 75,
                "color": "#FF5722"
            },
            
            # Medicine Achievements
            {
                "name": "Medication Adherence",
                "description": "Take medicines as prescribed for 7 consecutive days",
                "achievement_type": AchievementTypeEnum.streak,
                "category": AchievementCategoryEnum.medicine,
                "difficulty": DifficultyEnum.medium,
                "target_value": 7.0,
                "target_unit": "days",
                "criteria": {"action": "medicine_adherence_streak", "count": 7},
                "points_reward": 200,
                "color": "#9C27B0"
            },
            
            # Special Achievements
            {
                "name": "Early Bird",
                "description": "Log a workout before 7 AM",
                "achievement_type": AchievementTypeEnum.special,
                "category": AchievementCategoryEnum.workout,
                "difficulty": DifficultyEnum.medium,
                "target_value": 1.0,
                "target_unit": "workout",
                "criteria": {"action": "early_workout", "time_before": "07:00"},
                "points_reward": 100,
                "color": "#FFC107"
            },
            {
                "name": "Night Owl",
                "description": "Log a workout after 9 PM",
                "achievement_type": AchievementTypeEnum.special,
                "category": AchievementCategoryEnum.workout,
                "difficulty": DifficultyEnum.medium,
                "target_value": 1.0,
                "target_unit": "workout",
                "criteria": {"action": "late_workout", "time_after": "21:00"},
                "points_reward": 100,
                "color": "#3F51B5"
            }
        ]
        
        created_achievements = []
        for achievement_data in default_achievements:
            # Check if achievement already exists
            existing = self.db.query(Achievement).filter(
                Achievement.name == achievement_data["name"]
            ).first()
            
            if not existing:
                achievement = Achievement(**achievement_data)
                self.db.add(achievement)
                created_achievements.append(achievement)
        
        self.db.commit()
        return created_achievements

    async def seed_default_rewards(self) -> List[Reward]:
        """Create default rewards"""
        default_rewards = [
            # Badge Rewards
            {
                "name": "Bronze Badge",
                "description": "A bronze achievement badge for your profile",
                "reward_type": RewardTypeEnum.badge,
                "value": "bronze",
                "required_points": 100,
                "is_active": True
            },
            {
                "name": "Silver Badge",
                "description": "A silver achievement badge for your profile",
                "reward_type": RewardTypeEnum.badge,
                "value": "silver",
                "required_points": 500,
                "is_active": True
            },
            {
                "name": "Gold Badge",
                "description": "A gold achievement badge for your profile",
                "reward_type": RewardTypeEnum.badge,
                "value": "gold",
                "required_points": 1000,
                "is_active": True
            },
            
            # Points Rewards
            {
                "name": "Bonus Points Pack",
                "description": "Get 100 bonus points to spend on rewards",
                "reward_type": RewardTypeEnum.points,
                "value": "100",
                "required_points": 50,
                "is_active": True,
                "max_claims": 10
            },
            
            # Special Rewards
            {
                "name": "Profile Theme: Ocean",
                "description": "Unlock the beautiful ocean theme for your profile",
                "reward_type": RewardTypeEnum.special,
                "value": "theme_ocean",
                "required_points": 200,
                "is_active": True
            },
            {
                "name": "Profile Theme: Forest",
                "description": "Unlock the serene forest theme for your profile",
                "reward_type": RewardTypeEnum.special,
                "value": "theme_forest",
                "required_points": 200,
                "is_active": True
            },
            {
                "name": "Profile Theme: Sunset",
                "description": "Unlock the vibrant sunset theme for your profile",
                "reward_type": RewardTypeEnum.special,
                "value": "theme_sunset",
                "required_points": 300,
                "is_active": True
            },
            
            # Achievement-based Rewards
            {
                "name": "Nutrition Master Title",
                "description": "Display the 'Nutrition Master' title on your profile",
                "reward_type": RewardTypeEnum.achievement,
                "value": "title_nutrition_master",
                "is_active": True,
                "metadata": {"requires_achievement": "Nutrition Master"}
            },
            {
                "name": "Fitness Champion Title",
                "description": "Display the 'Fitness Champion' title on your profile",
                "reward_type": RewardTypeEnum.achievement,
                "value": "title_fitness_champion",
                "is_active": True,
                "metadata": {"requires_achievement": "Fitness Champion"}
            },
            
            # Discount Rewards (placeholder for future integrations)
            {
                "name": "10% Off Premium",
                "description": "Get 10% off your next premium subscription",
                "reward_type": RewardTypeEnum.discount,
                "value": "10",
                "required_points": 1000,
                "is_active": True,
                "max_claims": 1
            }
        ]
        
        created_rewards = []
        for reward_data in default_rewards:
            # Check if reward already exists
            existing = self.db.query(Reward).filter(
                Reward.name == reward_data["name"]
            ).first()
            
            if not existing:
                reward = Reward(**reward_data)
                self.db.add(reward)
                created_rewards.append(reward)
        
        self.db.commit()
        return created_rewards

    async def seed_all(self) -> Dict[str, Any]:
        """Seed all default data"""
        achievements = await self.seed_default_achievements()
        rewards = await self.seed_default_rewards()
        
        return {
            "achievements_created": len(achievements),
            "rewards_created": len(rewards),
            "total_items": len(achievements) + len(rewards)
        }