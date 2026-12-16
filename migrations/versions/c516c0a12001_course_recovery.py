"""Distinct recovery invitations; historical registrations remain untouched."""
from alembic import op
import sqlalchemy as sa
revision = 'c516c0a12001'
down_revision = 'b416c0a12001'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('course_recovery_invitation',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('source_registration_id', sa.Integer(), sa.ForeignKey('iscrizione_corso.id'), nullable=False, unique=True),
        sa.Column('edition_id', sa.Integer(), sa.ForeignKey('corso.id'), nullable=False),
        sa.Column('token', sa.String(96), nullable=False, unique=True),
        sa.Column('seats', sa.Integer(), nullable=False),
        sa.Column('sent_at', sa.DateTime()),
        sa.Column('hold_until', sa.DateTime()),
        sa.Column('send_status', sa.String(30), nullable=False),
        sa.Column('completed_registration_id', sa.Integer(), sa.ForeignKey('iscrizione_corso.id'), unique=True))
    op.create_index('ix_course_recovery_invitation_edition_id', 'course_recovery_invitation', ['edition_id'])
    op.create_index('ix_course_recovery_invitation_hold_until', 'course_recovery_invitation', ['hold_until'])


def downgrade():
    op.drop_table('course_recovery_invitation')
