"""Store unfinished diary setup forms."""
import sqlalchemy as sa
from alembic import op

revision = 'd4b6c8d90123'
down_revision = 'c3a9e5d7f102'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('sleep_setup_draft',
                    sa.Column('id', sa.String(48), primary_key=True),
                    sa.Column('fields', sa.JSON(), nullable=False),
                    sa.Column('updated_at', sa.DateTime(), nullable=False))


def downgrade():
    op.drop_table('sleep_setup_draft')
