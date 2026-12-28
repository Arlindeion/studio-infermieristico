"""Add optional family questions for the next sleep follow-up."""

from alembic import op
import sqlalchemy as sa


revision = '7e3c8b1a9d20'
down_revision = '6d2a9f4b7c10'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        'sleep_diary_day',
        sa.Column('questions_for_followup', sa.Text(), nullable=True),
    )


def downgrade():
    connection = op.get_bind()
    table = sa.table(
        'sleep_diary_day',
        sa.column('id', sa.Integer()),
        sa.column('questions_for_followup', sa.Text()),
    )
    if connection.execute(
        sa.select(table.c.id).where(table.c.questions_for_followup.isnot(None)).limit(1)
    ).first():
        raise RuntimeError('Esistono domande di follow-up. Esportarle prima del downgrade.')
    op.drop_column('sleep_diary_day', 'questions_for_followup')
