"""Add optional morning wake and out-of-bed observations to diary days."""

from alembic import op
import sqlalchemy as sa


revision = '6f3a9d2c8b17'
down_revision = '5e2a8c1d7b64'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('sleep_diary_day', sa.Column('morning_wake_time', sa.String(length=5), nullable=True))
    op.add_column('sleep_diary_day', sa.Column('morning_wake_precision', sa.String(length=16), nullable=True))
    op.add_column('sleep_diary_day', sa.Column('out_of_bed_time', sa.String(length=5), nullable=True))
    op.add_column('sleep_diary_day', sa.Column('out_of_bed_precision', sa.String(length=16), nullable=True))


def downgrade():
    connection = op.get_bind()
    table = sa.table(
        'sleep_diary_day', sa.column('id', sa.Integer()),
        sa.column('morning_wake_time', sa.String()),
        sa.column('morning_wake_precision', sa.String()),
        sa.column('out_of_bed_time', sa.String()),
        sa.column('out_of_bed_precision', sa.String()),
    )
    if connection.execute(sa.select(table.c.id).where(sa.or_(
        table.c.morning_wake_time.isnot(None), table.c.morning_wake_precision.isnot(None),
        table.c.out_of_bed_time.isnot(None), table.c.out_of_bed_precision.isnot(None),
    )).limit(1)).first():
        raise RuntimeError('Esistono osservazioni del mattino. Esportarle prima del downgrade.')
    op.drop_column('sleep_diary_day', 'out_of_bed_precision')
    op.drop_column('sleep_diary_day', 'out_of_bed_time')
    op.drop_column('sleep_diary_day', 'morning_wake_precision')
    op.drop_column('sleep_diary_day', 'morning_wake_time')
