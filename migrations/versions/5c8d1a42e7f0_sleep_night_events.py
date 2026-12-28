"""Add repeatable structured night waking events."""

from alembic import op
import sqlalchemy as sa


revision = '5c8d1a42e7f0'
down_revision = '2a7f4e9c1b63'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'sleep_diary_night_event',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('sleep_diary_day_id', sa.Integer(), nullable=False),
        sa.Column('woke_at', sa.Time(), nullable=True),
        sa.Column('woke_next_day', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('resettled_at', sa.Time(), nullable=True),
        sa.Column('resettled_next_day', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('caregiver_role', sa.String(length=40), nullable=True),
        sa.Column('comfort', sa.String(length=200), nullable=True),
        sa.Column('feeding', sa.String(length=20), nullable=True),
        sa.Column('feeding_minutes', sa.Integer(), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ['sleep_diary_day_id'], ['sleep_diary_day.id'], ondelete='CASCADE',
            name='fk_sleep_diary_night_event_day',
        ),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        'ix_sleep_diary_night_event_sleep_diary_day_id',
        'sleep_diary_night_event', ['sleep_diary_day_id'],
    )


def downgrade():
    connection = op.get_bind()
    table = sa.table('sleep_diary_night_event', sa.column('id', sa.Integer()))
    if connection.execute(sa.select(table.c.id).limit(1)).first():
        raise RuntimeError('La tabella sleep_diary_night_event contiene dati. Esportarli prima del downgrade.')
    op.drop_index('ix_sleep_diary_night_event_sleep_diary_day_id', table_name='sleep_diary_night_event')
    op.drop_table('sleep_diary_night_event')
