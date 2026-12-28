"""Add repeatable structured nap records to diary days."""

from alembic import op
import sqlalchemy as sa


revision = '2a7f4e9c1b63'
down_revision = '91d3e61a72c4'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'sleep_diary_nap',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('sleep_diary_day_id', sa.Integer(), nullable=False),
        sa.Column('started_at', sa.Time(), nullable=True),
        sa.Column('ended_at', sa.Time(), nullable=True),
        sa.Column('place', sa.String(length=80), nullable=True),
        sa.Column('caregiver_role', sa.String(length=40), nullable=True),
        sa.Column('helpful_strategy', sa.Text(), nullable=True),
        sa.Column('intermediate_wakes', sa.Text(), nullable=True),
        sa.Column('mood', sa.String(length=200), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ['sleep_diary_day_id'], ['sleep_diary_day.id'], ondelete='CASCADE',
            name='fk_sleep_diary_nap_day',
        ),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_sleep_diary_nap_sleep_diary_day_id', 'sleep_diary_nap', ['sleep_diary_day_id'])


def downgrade():
    connection = op.get_bind()
    table = sa.table('sleep_diary_nap', sa.column('id', sa.Integer()))
    if connection.execute(sa.select(table.c.id).limit(1)).first():
        raise RuntimeError('La tabella sleep_diary_nap contiene dati. Esportarli prima del downgrade.')
    op.drop_index('ix_sleep_diary_nap_sleep_diary_day_id', table_name='sleep_diary_nap')
    op.drop_table('sleep_diary_nap')
