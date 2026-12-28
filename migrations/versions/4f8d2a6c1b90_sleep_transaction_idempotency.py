"""Make admin sleep economy submissions idempotent."""

from alembic import op
import sqlalchemy as sa


revision = '4f8d2a6c1b90'
down_revision = '3e1a7c9d5b20'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('sleep_program_transaction') as batch_op:
        batch_op.add_column(sa.Column('idempotency_key', sa.String(length=80), nullable=True))
        batch_op.create_unique_constraint(
            'uq_sleep_program_transaction_idempotency_key', ['idempotency_key'],
        )


def downgrade():
    with op.batch_alter_table('sleep_program_transaction') as batch_op:
        batch_op.drop_constraint(
            'uq_sleep_program_transaction_idempotency_key', type_='unique',
        )
        batch_op.drop_column('idempotency_key')
