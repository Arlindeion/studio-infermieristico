"""Preserve accepted contracts and questionnaire start declarations."""
from alembic import op
import sqlalchemy as sa

revision = 'b126c0a12001'
down_revision = 'a026c0a12001'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('sleep_contract_record',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('sleep_call_id', sa.Integer(), sa.ForeignKey('call_sonno.id', ondelete='CASCADE'), nullable=False),
        sa.Column('kind', sa.String(20), nullable=False),
        sa.Column('terms_version', sa.String(20), nullable=True),
        sa.Column('recorded_at', sa.DateTime(), nullable=False),
        sa.Column('snapshot_json', sa.Text(), nullable=False),
        sa.Column('pdf_content', sa.LargeBinary(), nullable=True))
    op.create_index('ix_sleep_contract_record_sleep_call_id', 'sleep_contract_record', ['sleep_call_id'])


def downgrade():
    table = sa.table('sleep_contract_record', sa.column('id'))
    if op.get_bind().execute(sa.select(table.c.id).limit(1)).first():
        raise RuntimeError('Conservare le copie contrattuali prima del downgrade.')
    op.drop_table('sleep_contract_record')
