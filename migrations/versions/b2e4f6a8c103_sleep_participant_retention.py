"""Preserve a terminal participant state when sleep content is deleted."""

from alembic import op
import sqlalchemy as sa

revision = 'b2e4f6a8c103'
down_revision = 'a1d3f5b7c902'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('sleep_program_child', sa.Column('content_purged_at', sa.DateTime(), nullable=True))


def downgrade():
    participants = sa.table('sleep_program_child', sa.column('content_purged_at', sa.DateTime()))
    if op.get_bind().execute(sa.select(participants.c.content_purged_at).where(
        participants.c.content_purged_at.is_not(None),
    ).limit(1)).first():
        raise RuntimeError('La cancellazione dei contenuti è già registrata. Downgrade non sicuro.')
    op.drop_column('sleep_program_child', 'content_purged_at')
