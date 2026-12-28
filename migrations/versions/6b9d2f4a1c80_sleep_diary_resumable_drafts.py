"""Persist resumable family diary drafts on the server."""

from alembic import op
import sqlalchemy as sa

revision = '6b9d2f4a1c80'
down_revision = '4f8d2a6c1b90'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'sleep_diary_draft',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('sleep_diary_id', sa.Integer(), nullable=False),
        sa.Column('observed_on', sa.Date(), nullable=False),
        sa.Column('payload', sa.Text(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['sleep_diary_id'], ['sleep_diary.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('sleep_diary_id', 'observed_on', name='uq_sleep_diary_draft_date'),
    )
    op.create_index('ix_sleep_diary_draft_sleep_diary_id', 'sleep_diary_draft', ['sleep_diary_id'])


def downgrade():
    op.drop_index('ix_sleep_diary_draft_sleep_diary_id', table_name='sleep_diary_draft')
    op.drop_table('sleep_diary_draft')
