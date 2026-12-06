"""Optional edition-specific sleep meeting questionnaire deadline, in Rome local time."""
from alembic import op
import sqlalchemy as sa

revision = 'f4a2d9c61305'
down_revision = 'ce2711a90d04'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('corso', sa.Column('questionnaire_deadline', sa.DateTime(), nullable=True))


def downgrade():
    op.drop_column('corso', 'questionnaire_deadline')
