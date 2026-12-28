"""Track follow-up goals for each child in a sleep program."""

from alembic import op
import sqlalchemy as sa


revision = '9b5e3a7d2c41'
down_revision = '8a4d2e6f1c90'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'sleep_followup_goal',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('program_child_id', sa.Integer(), nullable=False),
        sa.Column('description', sa.String(length=300), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('completed_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(
            ['program_child_id'], ['sleep_program_child.id'], ondelete='CASCADE',
            name='fk_sleep_followup_goal_program_child',
        ),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        'ix_sleep_followup_goal_program_child_id', 'sleep_followup_goal',
        ['program_child_id'], unique=False,
    )


def downgrade():
    connection = op.get_bind()
    table = sa.table('sleep_followup_goal', sa.column('id', sa.Integer()))
    if connection.execute(sa.select(table.c.id).limit(1)).first():
        raise RuntimeError('Esistono obiettivi di follow-up. Esportarli prima del downgrade.')
    op.drop_index('ix_sleep_followup_goal_program_child_id', table_name='sleep_followup_goal')
    op.drop_table('sleep_followup_goal')
