"""Add configurable optional family self-assessments to sleep diaries."""

from alembic import op
import sqlalchemy as sa


revision = 'de9a7c2f5b41'
down_revision = 'cd8f6a1e4b30'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        'sleep_program_child',
        sa.Column('self_assessment_question_ids', sa.Text(), nullable=True),
    )
    op.add_column(
        'sleep_diary_day',
        sa.Column('self_assessment_answers', sa.Text(), nullable=True),
    )


def downgrade():
    connection = op.get_bind()
    child_table = sa.table(
        'sleep_program_child', sa.column('id', sa.Integer()),
        sa.column('self_assessment_question_ids', sa.Text()),
    )
    day_table = sa.table(
        'sleep_diary_day', sa.column('id', sa.Integer()),
        sa.column('self_assessment_answers', sa.Text()),
    )
    if connection.execute(sa.select(child_table.c.id).where(
        child_table.c.self_assessment_question_ids.isnot(None)
    ).limit(1)).first() or connection.execute(sa.select(day_table.c.id).where(
        day_table.c.self_assessment_answers.isnot(None)
    ).limit(1)).first():
        raise RuntimeError('Esistono domande o risposte di autovalutazione. Esportarle prima del downgrade.')
    op.drop_column('sleep_diary_day', 'self_assessment_answers')
    op.drop_column('sleep_program_child', 'self_assessment_question_ids')
