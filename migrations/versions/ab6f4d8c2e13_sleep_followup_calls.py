"""Track scheduled and completed sleep follow-up calls per child."""

from alembic import op
import sqlalchemy as sa


revision = 'ab6f4d8c2e13'
down_revision = '9b5e3a7d2c41'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'sleep_followup_call',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('program_child_id', sa.Integer(), nullable=False),
        sa.Column('scheduled_at', sa.DateTime(), nullable=False),
        sa.Column('duration_minutes', sa.Integer(), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.Column('completed_at', sa.DateTime(), nullable=True),
        sa.Column('note', sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ['program_child_id'], ['sleep_program_child.id'], ondelete='CASCADE',
            name='fk_sleep_followup_call_program_child',
        ),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        'ix_sleep_followup_call_program_child_id', 'sleep_followup_call',
        ['program_child_id'], unique=False,
    )
    op.create_index(
        'ix_sleep_followup_call_scheduled_at', 'sleep_followup_call', ['scheduled_at'], unique=False,
    )
    op.create_index(
        'ix_sleep_followup_call_status', 'sleep_followup_call', ['status'], unique=False,
    )


def downgrade():
    connection = op.get_bind()
    table = sa.table('sleep_followup_call', sa.column('id', sa.Integer()))
    if connection.execute(sa.select(table.c.id).limit(1)).first():
        raise RuntimeError('Esistono call di follow-up. Esportarle prima del downgrade.')
    op.drop_index('ix_sleep_followup_call_status', table_name='sleep_followup_call')
    op.drop_index('ix_sleep_followup_call_scheduled_at', table_name='sleep_followup_call')
    op.drop_index('ix_sleep_followup_call_program_child_id', table_name='sleep_followup_call')
    op.drop_table('sleep_followup_call')
