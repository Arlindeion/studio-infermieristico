"""Add opt-in family-visible sleep indicator selection per child."""

from alembic import op
import sqlalchemy as sa


revision = '3c7f1a9e5b24'
down_revision = 'ef3b8c5a1d72'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        'sleep_program_child',
        sa.Column('published_sleep_indicator_ids', sa.Text(), nullable=True),
    )
    op.add_column(
        'sleep_program_child',
        sa.Column('published_sleep_indicator_period_days', sa.Integer(), nullable=True),
    )


def downgrade():
    connection = op.get_bind()
    table = sa.table(
        'sleep_program_child', sa.column('id', sa.Integer()),
        sa.column('published_sleep_indicator_ids', sa.Text()),
        sa.column('published_sleep_indicator_period_days', sa.Integer()),
    )
    if connection.execute(sa.select(table.c.id).where(sa.or_(
        table.c.published_sleep_indicator_ids.isnot(None),
        table.c.published_sleep_indicator_period_days.isnot(None),
    )).limit(1)).first():
        raise RuntimeError('Esistono indicatori pubblicati. Esportarli prima del downgrade.')
    op.drop_column('sleep_program_child', 'published_sleep_indicator_period_days')
    op.drop_column('sleep_program_child', 'published_sleep_indicator_ids')
