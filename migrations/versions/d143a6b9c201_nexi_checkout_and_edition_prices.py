"""Prepare shared Nexi checkout and optional edition prices."""
from alembic import op
import sqlalchemy as sa

revision = 'd143a6b9c201'
down_revision = 'aa481b2601fc'
branch_labels = None
depends_on = None


def upgrade():
    for table in ('corso', 'percorso_accompagnamento'):
        op.add_column(table, sa.Column('payment_price_cents', sa.Integer(), nullable=True))
        op.add_column(table, sa.Column('payment_due_percent', sa.Integer(), nullable=True))
    op.add_column('call_sonno', sa.Column('billing_details', sa.JSON(none_as_null=True), nullable=True))
    op.create_table('nexi_payment_attempt',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('kind', sa.String(10), nullable=False),
        sa.Column('environment', sa.String(12), nullable=False),
        sa.Column('sleep_call_id', sa.Integer(), sa.ForeignKey('call_sonno.id'), nullable=True),
        sa.Column('registration_id', sa.Integer(), sa.ForeignKey('iscrizione_corso.id'), nullable=True),
        sa.Column('active_purchase_key', sa.String(80), unique=True, nullable=True),
        sa.Column('order_id', sa.String(18), unique=True, nullable=False),
        sa.Column('access_token', sa.String(96), unique=True, nullable=False),
        sa.Column('amount_cents', sa.Integer(), nullable=False),
        sa.Column('currency', sa.String(3), nullable=False),
        sa.Column('purchase_digest', sa.String(64), nullable=False),
        sa.Column('status', sa.String(30), nullable=False),
        sa.Column('security_token_hash', sa.String(64), nullable=True),
        sa.Column('checkout_url', sa.Text(), nullable=True),
        sa.Column('operation_id', sa.String(120), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('expires_at', sa.DateTime(), nullable=False),
        sa.Column('verified_at', sa.DateTime(), nullable=True))


def downgrade():
    bind = op.get_bind()
    if bind.scalar(sa.select(sa.literal(1)).select_from(sa.table('nexi_payment_attempt')).limit(1)):
        raise RuntimeError('Downgrade bloccato: sono presenti tentativi Nexi.')
    for table in ('corso', 'percorso_accompagnamento', 'call_sonno'):
        field = 'billing_details' if table == 'call_sonno' else 'payment_price_cents'
        if bind.scalar(sa.select(sa.literal(1)).select_from(sa.table(table))
                       .where(sa.column(field).is_not(None)).limit(1)):
            raise RuntimeError('Downgrade bloccato: sono presenti dati di pagamento o fatturazione.')
    op.drop_table('nexi_payment_attempt')
    with op.batch_alter_table('call_sonno') as batch:
        batch.drop_column('billing_details')
    for table in ('corso', 'percorso_accompagnamento'):
        with op.batch_alter_table(table) as batch:
            batch.drop_column('payment_due_percent')
            batch.drop_column('payment_price_cents')
