"""Add AI Agent tables

Revision ID: 003
Revises: 002
Create Date: 2024-12-23 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '003'
down_revision = '002'
branch_labels = None
depends_on = None


def upgrade():
    # Agent conversation sessions
    op.create_table('agent_sessions',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('session_start', sa.TIMESTAMP(), server_default=sa.text('now()'), nullable=True),
        sa.Column('session_end', sa.TIMESTAMP(), nullable=True),
        sa.Column('context', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('created_at', sa.TIMESTAMP(), server_default=sa.text('now()'), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_agent_sessions_user_id'), 'agent_sessions', ['user_id'], unique=False)
    op.create_index(op.f('ix_agent_sessions_session_start'), 'agent_sessions', ['session_start'], unique=False)

    # Agent memory and learning
    op.create_table('agent_memory',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('memory_type', sa.VARCHAR(length=50), nullable=True),
        sa.Column('memory_key', sa.VARCHAR(length=100), nullable=True),
        sa.Column('memory_value', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('confidence_score', sa.FLOAT(), server_default=sa.text('1.0'), nullable=True),
        sa.Column('created_at', sa.TIMESTAMP(), server_default=sa.text('now()'), nullable=True),
        sa.Column('updated_at', sa.TIMESTAMP(), server_default=sa.text('now()'), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_agent_memory_user_id'), 'agent_memory', ['user_id'], unique=False)
    op.create_index(op.f('ix_agent_memory_memory_type'), 'agent_memory', ['memory_type'], unique=False)
    op.create_index(op.f('ix_agent_memory_memory_key'), 'agent_memory', ['memory_key'], unique=False)

    # Agent tool usage tracking
    op.create_table('agent_tool_usage',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('session_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('tool_name', sa.VARCHAR(length=100), nullable=True),
        sa.Column('tool_input', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('tool_output', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('execution_time_ms', sa.INTEGER(), nullable=True),
        sa.Column('success', sa.BOOLEAN(), nullable=True),
        sa.Column('created_at', sa.TIMESTAMP(), server_default=sa.text('now()'), nullable=True),
        sa.ForeignKeyConstraint(['session_id'], ['agent_sessions.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_agent_tool_usage_user_id'), 'agent_tool_usage', ['user_id'], unique=False)
    op.create_index(op.f('ix_agent_tool_usage_tool_name'), 'agent_tool_usage', ['tool_name'], unique=False)
    op.create_index(op.f('ix_agent_tool_usage_created_at'), 'agent_tool_usage', ['created_at'], unique=False)


def downgrade():
    op.drop_index(op.f('ix_agent_tool_usage_created_at'), table_name='agent_tool_usage')
    op.drop_index(op.f('ix_agent_tool_usage_tool_name'), table_name='agent_tool_usage')
    op.drop_index(op.f('ix_agent_tool_usage_user_id'), table_name='agent_tool_usage')
    op.drop_table('agent_tool_usage')
    
    op.drop_index(op.f('ix_agent_memory_memory_key'), table_name='agent_memory')
    op.drop_index(op.f('ix_agent_memory_memory_type'), table_name='agent_memory')
    op.drop_index(op.f('ix_agent_memory_user_id'), table_name='agent_memory')
    op.drop_table('agent_memory')
    
    op.drop_index(op.f('ix_agent_sessions_session_start'), table_name='agent_sessions')
    op.drop_index(op.f('ix_agent_sessions_user_id'), table_name='agent_sessions')
    op.drop_table('agent_sessions')