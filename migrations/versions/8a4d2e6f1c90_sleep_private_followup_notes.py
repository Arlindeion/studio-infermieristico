"""Store private admin notes for sleep follow-ups."""

from alembic import op
import sqlalchemy as sa


revision = '8a4d2e6f1c90'
down_revision = '7e3c8b1a9d20'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        'sleep_program_child',
        sa.Column('admin_followup_note', sa.Text(), nullable=True),
    )
    op.add_column(
        'sleep_program_child',
        sa.Column('admin_followup_note_updated_at', sa.DateTime(), nullable=True),
    )


def downgrade():
    connection = op.get_bind()
    table = sa.table(
        'sleep_program_child',
        sa.column('id', sa.Integer()),
        sa.column('admin_followup_note', sa.Text()),
    )
    if connection.execute(
        sa.select(table.c.id).where(table.c.admin_followup_note.isnot(None)).limit(1)
    ).first():
        raise RuntimeError('Esistono note private di follow-up. Esportarle prima del downgrade.')
    op.drop_column('sleep_program_child', 'admin_followup_note_updated_at')
    op.drop_column('sleep_program_child', 'admin_followup_note')
