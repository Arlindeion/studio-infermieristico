"""Save reusable sleep diary question presets without family data."""

from alembic import op
import sqlalchemy as sa


revision = 'ef3b8c5a1d72'
down_revision = 'de9a7c2f5b41'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'sleep_diary_preset',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=80), nullable=False),
        sa.Column('question_ids', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name', name='uq_sleep_diary_preset_name'),
    )


def downgrade():
    connection = op.get_bind()
    table = sa.table('sleep_diary_preset', sa.column('id', sa.Integer()))
    if connection.execute(sa.select(table.c.id).limit(1)).first():
        raise RuntimeError('Esistono modelli di diario riutilizzabili. Esportarli prima del downgrade.')
    op.drop_table('sleep_diary_preset')
