"""add_rewards_and_achievements_system

Revision ID: 002
Revises: 001
Create Date: 2024-12-22 10:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '002'
down_revision = '001'
branch_labels = None
depends_on = None


def upgrade():
    # Create enum types
    reward_type_enum = postgresql.ENUM('badge', 'points', 'discount', 'coupon', 'achievement', 'special', name='rewardtypeenum')
    reward_type_enum.create(op.get_bind())
    
    reward_status_enum = postgresql.ENUM('available', 'claimed', 'expired', 'locked', name='rewardstatusenum')
    reward_status_enum.create(op.get_bind())
    
    achievement_type_enum = postgresql.ENUM('milestone', 'streak', 'goal_completion', 'social', 'special', 'first_time', name='achievementtypeenum')
    achievement_type_enum.create(op.get_bind())
    
    achievement_category_enum = postgresql.ENUM('nutrition', 'workout', 'medicine', 'social', 'challenge', 'general', name='achievementcategoryenum')
    achievement_category_enum.create(op.get_bind())
    
    difficulty_enum = post