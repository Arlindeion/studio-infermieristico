"""Track manual sleep payments, refunds, upgrades and declared source."""

from alembic import op
import sqlalchemy as sa


revision = '8d7f3a2c6b10'
down_revision = '71bcf0a2e934'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('call_sonno') as batch_op:
        batch_op.add_column(sa.Column('fonte_dichiarata', sa.String(length=80), nullable=True))
    with op.batch_alter_table('sleep_program') as batch_op:
        batch_op.add_column(sa.Column('fonte_dichiarata', sa.String(length=80), nullable=True))

    op.create_table(
        'sleep_program_transaction',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('sleep_program_id', sa.Integer(), nullable=True),
        sa.Column('call_sonno_id', sa.Integer(), nullable=True),
        sa.Column('kind', sa.String(length=16), nullable=False),
        sa.Column('category', sa.String(length=20), nullable=False),
        sa.Column('amount_cents', sa.Integer(), nullable=False),
        sa.Column('occurred_on', sa.Date(), nullable=False),
        sa.Column('method', sa.String(length=20), nullable=False),
        sa.Column('reference', sa.String(length=120), nullable=True),
        sa.Column('note', sa.String(length=300), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.CheckConstraint("kind IN ('incasso', 'rimborso')", name='ck_sleep_program_transaction_kind'),
        sa.CheckConstraint('amount_cents > 0', name='ck_sleep_program_transaction_positive_amount'),
        sa.CheckConstraint(
            '(sleep_program_id IS NOT NULL AND call_sonno_id IS NULL) OR '
            '(sleep_program_id IS NULL AND call_sonno_id IS NOT NULL)',
            name='ck_sleep_program_transaction_one_owner',
        ),
        sa.ForeignKeyConstraint(['sleep_program_id'], ['sleep_program.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['call_sonno_id'], ['call_sonno.id'], ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        'ix_sleep_program_transaction_program_date', 'sleep_program_transaction',
        ['sleep_program_id', 'occurred_on'],
    )
    op.create_index(
        'ix_sleep_program_transaction_call_date', 'sleep_program_transaction',
        ['call_sonno_id', 'occurred_on'],
    )

    op.create_table(
        'sleep_program_change',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('sleep_program_id', sa.Integer(), nullable=False),
        sa.Column('previous_formula', sa.String(length=30), nullable=True),
        sa.Column('formula', sa.String(length=30), nullable=False),
        sa.Column('previous_amount_cents', sa.Integer(), nullable=True),
        sa.Column('amount_cents', sa.Integer(), nullable=False),
        sa.Column('effective_on', sa.Date(), nullable=False),
        sa.Column('note', sa.String(length=300), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['sleep_program_id'], ['sleep_program.id'], ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        'ix_sleep_program_change_program_date', 'sleep_program_change',
        ['sleep_program_id', 'effective_on'],
    )


def downgrade():
    connection = op.get_bind()
    for table_name in ('sleep_program_transaction', 'sleep_program_change'):
        count = connection.execute(sa.text(f'SELECT count(*) FROM {table_name}')).scalar_one()
        if count:
            raise RuntimeError(f'{table_name} contiene dati economici da esportare prima del downgrade.')
    for table_name in ('call_sonno', 'sleep_program'):
        count = connection.execute(sa.text(
            f'SELECT count(*) FROM {table_name} WHERE fonte_dichiarata IS NOT NULL'
        )).scalar_one()
        if count:
            raise RuntimeError(f'{table_name} contiene provenienze da esportare prima del downgrade.')
    op.drop_index('ix_sleep_program_change_program_date', table_name='sleep_program_change')
    op.drop_table('sleep_program_change')
    op.drop_index('ix_sleep_program_transaction_program_date', table_name='sleep_program_transaction')
    op.drop_index('ix_sleep_program_transaction_call_date', table_name='sleep_program_transaction')
    op.drop_table('sleep_program_transaction')
    with op.batch_alter_table('sleep_program') as batch_op:
        batch_op.drop_column('fonte_dichiarata')
    with op.batch_alter_table('call_sonno') as batch_op:
        batch_op.drop_column('fonte_dichiarata')
