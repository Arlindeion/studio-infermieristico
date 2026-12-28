"""Store private snapshots when a family changes a diary day."""

from alembic import op
import sqlalchemy as sa


revision = '5e2a8c1d7b64'
down_revision = '4d8b2f6a1c53'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'sleep_diary_revision',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('sleep_diary_day_id', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('compiler_role', sa.String(length=40), nullable=True),
        sa.Column('changed_sections', sa.Text(), nullable=False),
        sa.Column('snapshot', sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(
            ['sleep_diary_day_id'], ['sleep_diary_day.id'],
            ondelete='CASCADE',
        ),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        'ix_sleep_diary_revision_sleep_diary_day_id',
        'sleep_diary_revision', ['sleep_diary_day_id'], unique=False,
    )
    op.create_index(
        'ix_sleep_diary_revision_created_at',
        'sleep_diary_revision', ['created_at'], unique=False,
    )


def downgrade():
    connection = op.get_bind()
    table = sa.table('sleep_diary_revision', sa.column('id', sa.Integer()))
    if connection.execute(sa.select(table.c.id).limit(1)).first():
        raise RuntimeError('La tabella sleep_diary_revision contiene dati. Esportarli prima del downgrade.')
    op.drop_index('ix_sleep_diary_revision_created_at', table_name='sleep_diary_revision')
    op.drop_index('ix_sleep_diary_revision_sleep_diary_day_id', table_name='sleep_diary_revision')
    op.drop_table('sleep_diary_revision')
