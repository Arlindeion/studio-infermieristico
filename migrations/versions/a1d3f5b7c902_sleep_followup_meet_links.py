"""Store the per-follow-up Google Meet link and conference request id."""

from alembic import op
import sqlalchemy as sa


revision = 'a1d3f5b7c902'
down_revision = '9c2a7e4b1d60'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('sleep_followup_call') as batch_op:
        batch_op.add_column(sa.Column('google_meet_url', sa.String(length=500), nullable=True))
        batch_op.add_column(sa.Column('google_meet_request_id', sa.String(length=100), nullable=True))


def downgrade():
    with op.batch_alter_table('sleep_followup_call') as batch_op:
        batch_op.drop_column('google_meet_request_id')
        batch_op.drop_column('google_meet_url')
