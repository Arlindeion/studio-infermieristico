"""Record approximate times and optional context markers in sleep diaries."""

from alembic import op
import sqlalchemy as sa


revision = '4d8b2f6a1c53'
down_revision = '3c7f1a9e5b24'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('sleep_diary_day', sa.Column('special_events', sa.Text(), nullable=True))
    op.add_column('sleep_diary_day', sa.Column('special_events_note', sa.String(length=500), nullable=True))
    for column in (
        'start_time_approximate', 'end_time_approximate',
    ):
        op.add_column(
            'sleep_diary_nap',
            sa.Column(column, sa.Boolean(), nullable=False, server_default=sa.false()),
        )
    for column in ('woke_time_approximate', 'resettled_time_approximate'):
        op.add_column(
            'sleep_diary_night_event',
            sa.Column(column, sa.Boolean(), nullable=False, server_default=sa.false()),
        )


def downgrade():
    connection = op.get_bind()
    night_table = sa.table(
        'sleep_diary_night_event', sa.column('id', sa.Integer()),
        sa.column('resettled_time_approximate', sa.Boolean()),
        sa.column('woke_time_approximate', sa.Boolean()),
    )
    nap_table = sa.table(
        'sleep_diary_nap', sa.column('id', sa.Integer()),
        sa.column('end_time_approximate', sa.Boolean()),
        sa.column('start_time_approximate', sa.Boolean()),
    )
    day_table = sa.table(
        'sleep_diary_day', sa.column('id', sa.Integer()),
        sa.column('special_events_note', sa.String()),
        sa.column('special_events', sa.Text()),
    )
    has_precision = connection.execute(sa.select(night_table.c.id).where(sa.or_(
        night_table.c.resettled_time_approximate.is_(True),
        night_table.c.woke_time_approximate.is_(True),
    )).limit(1)).first() or connection.execute(sa.select(nap_table.c.id).where(sa.or_(
        nap_table.c.end_time_approximate.is_(True),
        nap_table.c.start_time_approximate.is_(True),
    )).limit(1)).first()
    has_events = connection.execute(sa.select(day_table.c.id).where(sa.or_(
        day_table.c.special_events_note.isnot(None), day_table.c.special_events.isnot(None),
    )).limit(1)).first()
    if has_precision or has_events:
        raise RuntimeError('Esistono dati di precisione o eventi del diario. Esportarli prima del downgrade.')
    op.drop_column('sleep_diary_night_event', 'resettled_time_approximate')
    op.drop_column('sleep_diary_night_event', 'woke_time_approximate')
    op.drop_column('sleep_diary_nap', 'end_time_approximate')
    op.drop_column('sleep_diary_nap', 'start_time_approximate')
    op.drop_column('sleep_diary_day', 'special_events_note')
    op.drop_column('sleep_diary_day', 'special_events')
