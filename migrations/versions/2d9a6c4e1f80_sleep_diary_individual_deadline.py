"""Store each child diary deadline independently."""

from alembic import op
import sqlalchemy as sa

revision = '2d9a6c4e1f80'
down_revision = '8d7f3a2c6b10'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('sleep_diary') as batch_op:
        batch_op.add_column(sa.Column('due_on', sa.Date(), nullable=True))
        batch_op.create_index('ix_sleep_diary_due_on', ['due_on'], unique=False)
    op.execute(sa.text(
        'UPDATE sleep_diary SET due_on = '
        '(SELECT sleep_program.diary_due_on FROM sleep_program_child '
        'JOIN sleep_program ON sleep_program.id = sleep_program_child.sleep_program_id '
        'WHERE sleep_program_child.id = sleep_diary.program_child_id)'
    ))


def downgrade():
    with op.batch_alter_table('sleep_diary') as batch_op:
        batch_op.drop_index('ix_sleep_diary_due_on')
        batch_op.drop_column('due_on')
