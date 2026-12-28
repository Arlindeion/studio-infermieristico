"""Keep a separate resumable diary draft for each family browser session."""

from alembic import op
import sqlalchemy as sa


revision = '8f1c6a3d9b20'
down_revision = '7c4e1b9a2d60'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('sleep_diary_draft') as batch_op:
        batch_op.drop_constraint('uq_sleep_diary_draft_date', type_='unique')
        batch_op.add_column(sa.Column(
            'editor_key', sa.String(length=64), nullable=False, server_default='',
        ))
        batch_op.create_unique_constraint(
            'uq_sleep_diary_draft_editor',
            ['sleep_diary_id', 'observed_on', 'editor_key'],
        )


def downgrade():
    with op.batch_alter_table('sleep_diary_draft') as batch_op:
        batch_op.drop_constraint('uq_sleep_diary_draft_editor', type_='unique')
        batch_op.drop_column('editor_key')
        batch_op.create_unique_constraint(
            'uq_sleep_diary_draft_date', ['sleep_diary_id', 'observed_on'],
        )
