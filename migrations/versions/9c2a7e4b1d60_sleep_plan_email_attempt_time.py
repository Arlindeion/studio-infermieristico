"""Track when an administrative sleep plan email attempt starts."""

from alembic import op
import sqlalchemy as sa


revision = '9c2a7e4b1d60'
down_revision = '8f1c6a3d9b20'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('sleep_program_document') as batch_op:
        batch_op.add_column(sa.Column('email_started_at', sa.DateTime(), nullable=True))


def downgrade():
    with op.batch_alter_table('sleep_program_document') as batch_op:
        batch_op.drop_column('email_started_at')
