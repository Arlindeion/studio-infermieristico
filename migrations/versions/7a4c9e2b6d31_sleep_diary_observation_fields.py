"""Add observation prompts inspired by the Nicole sleep diary."""

from alembic import op
import sqlalchemy as sa


revision = '7a4c9e2b6d31'
down_revision = '6f3a9d2c8b17'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('sleep_diary_day', sa.Column('last_feeding_time', sa.String(length=5), nullable=True))
    op.add_column('sleep_diary_day', sa.Column('helpful_methods', sa.Text(), nullable=True))
    op.add_column('sleep_diary_day', sa.Column('helpful_methods_other', sa.String(length=300), nullable=True))
    op.add_column('sleep_diary_day', sa.Column('pre_cry_cue', sa.Text(), nullable=True))
    op.add_column('sleep_diary_day', sa.Column('calming_help', sa.Text(), nullable=True))
    op.add_column('sleep_diary_day', sa.Column('handoff_notes', sa.Text(), nullable=True))
    op.add_column('sleep_diary_nap', sa.Column('attempt_started_at', sa.Time(), nullable=True))
    op.add_column(
        'sleep_diary_nap',
        sa.Column('attempt_time_approximate', sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column('sleep_diary_nap', sa.Column('sleep_experience', sa.String(length=40), nullable=True))


def downgrade():
    connection = op.get_bind()
    day_table = sa.table(
        'sleep_diary_day', sa.column('id', sa.Integer()),
        sa.column('last_feeding_time', sa.String()),
        sa.column('helpful_methods', sa.Text()),
        sa.column('helpful_methods_other', sa.String()),
        sa.column('pre_cry_cue', sa.Text()),
        sa.column('calming_help', sa.Text()),
        sa.column('handoff_notes', sa.Text()),
    )
    nap_table = sa.table(
        'sleep_diary_nap', sa.column('id', sa.Integer()),
        sa.column('attempt_started_at', sa.Time()),
        sa.column('sleep_experience', sa.String()),
        sa.column('attempt_time_approximate', sa.Boolean()),
    )
    has_day_data = connection.execute(sa.select(day_table.c.id).where(sa.or_(
        day_table.c.last_feeding_time.isnot(None), day_table.c.helpful_methods.isnot(None),
        day_table.c.helpful_methods_other.isnot(None), day_table.c.pre_cry_cue.isnot(None),
        day_table.c.calming_help.isnot(None), day_table.c.handoff_notes.isnot(None),
    )).limit(1)).first()
    has_nap_data = connection.execute(sa.select(nap_table.c.id).where(sa.or_(
        nap_table.c.attempt_started_at.isnot(None), nap_table.c.sleep_experience.isnot(None),
        nap_table.c.attempt_time_approximate.is_(True),
    )).limit(1)).first()
    if has_day_data or has_nap_data:
        raise RuntimeError('Esistono osservazioni aggiuntive del diario. Esportarle prima del downgrade.')
    op.drop_column('sleep_diary_nap', 'sleep_experience')
    op.drop_column('sleep_diary_nap', 'attempt_time_approximate')
    op.drop_column('sleep_diary_nap', 'attempt_started_at')
    op.drop_column('sleep_diary_day', 'handoff_notes')
    op.drop_column('sleep_diary_day', 'calming_help')
    op.drop_column('sleep_diary_day', 'pre_cry_cue')
    op.drop_column('sleep_diary_day', 'helpful_methods_other')
    op.drop_column('sleep_diary_day', 'helpful_methods')
    op.drop_column('sleep_diary_day', 'last_feeding_time')
