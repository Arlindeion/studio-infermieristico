"""Administrative review of discrepant incoming patient contacts."""
from alembic import op
import sqlalchemy as sa

revision = 'a157c012d901'
down_revision = 'f4a2d9c61305'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('patient_contact_review',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('patient_id', sa.Integer(), sa.ForeignKey('persona.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('contact_type', sa.String(20), nullable=False),
        sa.Column('proposed_value', sa.String(254), nullable=False),
        sa.Column('normalized_value', sa.String(254), nullable=False),
        sa.Column('status', sa.String(20), nullable=False, server_default='pending'),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('resolved_at', sa.DateTime()),
        sa.Column('resolved_by_admin_id', sa.Integer(), sa.ForeignKey('admin.id', ondelete='SET NULL')),
        sa.CheckConstraint("contact_type IN ('telefono','email')", name='ck_contact_review_type'),
        sa.CheckConstraint("status IN ('pending','accepted','added','dismissed')", name='ck_contact_review_status'))
    op.create_index('ix_patient_contact_review_patient_id', 'patient_contact_review', ['patient_id'])
    op.create_index('uq_pending_patient_contact_review', 'patient_contact_review',
                    ['patient_id', 'contact_type', 'normalized_value'], unique=True,
                    sqlite_where=sa.text("status = 'pending'"), postgresql_where=sa.text("status = 'pending'"))


def downgrade():
    op.drop_table('patient_contact_review')
