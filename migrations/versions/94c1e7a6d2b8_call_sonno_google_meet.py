"""Store the per-call Google Meet link and conference request identifier."""

from alembic import op
import sqlalchemy as sa


revision = '94c1e7a6d2b8'
down_revision = '91d4c7a2e8b0'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('call_sonno', sa.Column('google_meet_url', sa.String(length=500), nullable=True))
    op.add_column('call_sonno', sa.Column('google_meet_request_id', sa.String(length=100), nullable=True))


def downgrade():
    op.drop_column('call_sonno', 'google_meet_request_id')
    op.drop_column('call_sonno', 'google_meet_url')
