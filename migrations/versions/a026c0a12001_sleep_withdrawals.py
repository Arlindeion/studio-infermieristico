"""Persist sleep withdrawal declarations before sending acknowledgements."""
from alembic import op
import sqlalchemy as sa

revision = 'a026c0a12001'
down_revision = 'f916c0a12001'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('sleep_withdrawal',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('submission_key', sa.String(64), nullable=False, unique=True),
        sa.Column('access_token', sa.String(96), nullable=False, unique=True),
        sa.Column('requester_name', sa.String(180), nullable=False),
        sa.Column('requester_email', sa.String(255), nullable=False),
        sa.Column('contract_reference', sa.String(255), nullable=False),
        sa.Column('declaration', sa.Text(), nullable=False),
        sa.Column('submitted_at', sa.DateTime(), nullable=False),
        sa.Column('receipt_state', sa.String(20), nullable=False),
        sa.Column('alert_state', sa.String(20), nullable=False))


def downgrade():
    table = sa.table('sleep_withdrawal', sa.column('id'))
    if op.get_bind().execute(sa.select(table.c.id).limit(1)).first():
        raise RuntimeError('Conservare le dichiarazioni di recesso prima del downgrade.')
    op.drop_table('sleep_withdrawal')
