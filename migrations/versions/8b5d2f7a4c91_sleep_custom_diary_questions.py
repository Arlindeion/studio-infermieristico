"""Store child-specific free-response questions configured at diary creation."""

from alembic import op
import sqlalchemy as sa


revision = '8b5d2f7a4c91'
down_revision = '7a4c9e2b6d31'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        'sleep_program_child',
        sa.Column('self_assessment_custom_questions', sa.Text(), nullable=True),
    )


def downgrade():
    connection = op.get_bind()
    table = sa.table(
        'sleep_program_child', sa.column('id', sa.Integer()),
        sa.column('self_assessment_custom_questions', sa.Text()),
    )
    if connection.execute(sa.select(table.c.id).where(
        table.c.self_assessment_custom_questions.isnot(None)
    ).limit(1)).first():
        raise RuntimeError('Esistono domande personalizzate. Esportarle prima del downgrade.')
    op.drop_column('sleep_program_child', 'self_assessment_custom_questions')
