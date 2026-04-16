"""add_agent_memory_tables

Revision ID: 003
Revises: 002
Create Date: 2025-01-01 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '003'
down_revision = '002'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'agent_memory',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('user_id', postgresql.UUID(as_uuid=True),
                  sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('memory_type', sa.String(50), nullable=False),
        sa.Column('memory_key', sa.String(100), nullable=False),
        sa.Column('memory_value', postgresql.JSONB(), nullable=False),
        sa.Column('confidence_score', sa.Float(), nullable=False, server_default='1.0'),
        sa.Column('reinforcement_count', sa.Float(), nullable=False, server_default='1'),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_agent_memory_user_id', 'agent_memory', ['user_id'])
    op.create_index('ix_agent_memory_user_type_key', 'agent_memory',
                    ['user_id', 'memory_type', 'memory_key'])

    op.create_table(
        'agent_sessions',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('user_id', postgresql.UUID(as_uuid=True),
                  sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('session_start', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('session_end', sa.DateTime(), nullable=True),
        sa.Column('message_count', sa.Float(), nullable=False, server_default='0'),
        sa.Column('agent_type', sa.String(20), nullable=False, server_default='react'),
        sa.Column('context_snapshot', postgresql.JSONB(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_agent_sessions_user_id', 'agent_sessions', ['user_id'])


def downgrade():
    op.drop_index('ix_agent_sessions_user_id', table_name='agent_sessions')
    op.drop_table('agent_sessions')
    op.drop_index('ix_agent_memory_user_type_key', table_name='agent_memory')
    op.drop_index('ix_agent_memory_user_id', table_name='agent_memory')
    op.drop_table('agent_memory')
