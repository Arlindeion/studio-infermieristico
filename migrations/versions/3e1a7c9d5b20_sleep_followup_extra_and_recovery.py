"""Track extra follow-ups, manual payment links and recoveries."""
from alembic import op
import sqlalchemy as sa
revision = '3e1a7c9d5b20'
down_revision = '2d9a6c4e1f80'
branch_labels = None
depends_on = None

def upgrade():
    with op.batch_alter_table('sleep_followup_call') as batch_op:
        batch_op.add_column(sa.Column('quota_kind', sa.String(16), nullable=False, server_default='included'))
        batch_op.add_column(sa.Column('payment_link', sa.String(1000), nullable=True))
        batch_op.add_column(sa.Column('replaces_call_id', sa.Integer(), nullable=True))
        batch_op.create_foreign_key('fk_sleep_followup_replaces_call', 'sleep_followup_call', ['replaces_call_id'], ['id'], ondelete='SET NULL')
    with op.batch_alter_table('sleep_followup_call') as batch_op:
        batch_op.alter_column('quota_kind', server_default=None)

def downgrade():
    with op.batch_alter_table('sleep_followup_call') as batch_op:
        batch_op.drop_constraint('fk_sleep_followup_replaces_call', type_='foreignkey')
        batch_op.drop_column('replaces_call_id')
        batch_op.drop_column('payment_link')
        batch_op.drop_column('quota_kind')
