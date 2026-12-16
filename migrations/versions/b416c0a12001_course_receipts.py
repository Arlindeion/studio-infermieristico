"""Append-only administrative course receipts and motivated corrections."""
from alembic import op
import sqlalchemy as sa
revision = 'b416c0a12001'
down_revision = 'a157c012d901'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('course_receipt',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('registration_id', sa.Integer(), sa.ForeignKey('iscrizione_corso.id'), nullable=False),
        sa.Column('action', sa.String(20), nullable=False),
        sa.Column('member', sa.String(10), nullable=False),
        sa.Column('amount_cents', sa.Integer(), nullable=False),
        sa.Column('method', sa.String(20)),
        sa.Column('actor', sa.String(100), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('corrects_id', sa.Integer(), sa.ForeignKey('course_receipt.id'), unique=True),
        sa.Column('reason', sa.Text()),
        sa.Column('before', sa.JSON(), nullable=False),
        sa.Column('after', sa.JSON(), nullable=False))
    op.create_index('ix_course_receipt_registration_id', 'course_receipt', ['registration_id'])


def downgrade():
    op.drop_table('course_receipt')
