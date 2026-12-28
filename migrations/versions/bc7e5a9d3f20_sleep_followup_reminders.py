"""Track email reminders for sleep follow-up calls."""

from alembic import op
import sqlalchemy as sa


revision = 'bc7e5a9d3f20'
down_revision = 'ab6f4d8c2e13'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        'sleep_followup_call',
        sa.Column('reminder_24h_sent_at', sa.DateTime(), nullable=True),
    )
    op.add_column(
        'sleep_followup_call',
        sa.Column('reminder_2h_sent_at', sa.DateTime(), nullable=True),
    )


def downgrade():
    connection = op.get_bind()
    table = sa.table(
        'sleep_followup_call',
        sa.column('id', sa.Integer()),
        sa.column('reminder_24h_sent_at', sa.DateTime()),
        sa.column('reminder_2h_sent_at', sa.DateTime()),
    )
    if connection.execute(sa.select(table.c.id).where(
        sa.or_(table.c.reminder_24h_sent_at.isnot(None), table.c.reminder_2h_sent_at.isnot(None))
    ).limit(1)).first():
        raise RuntimeError('Esistono promemoria inviati. Esportarne le date prima del downgrade.')
    op.drop_column('sleep_followup_call', 'reminder_2h_sent_at')
    op.drop_column('sleep_followup_call', 'reminder_24h_sent_at')
