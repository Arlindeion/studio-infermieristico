"""Add the appointment visit mode."""

from alembic import op
import sqlalchemy as sa


revision = 'c3a9e5d7f102'
down_revision = 'b2e4f6a8c103'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        'appuntamento',
        sa.Column('modalita', sa.String(length=20), nullable=False, server_default='studio'),
    )


def downgrade():
    op.drop_column('appuntamento', 'modalita')
