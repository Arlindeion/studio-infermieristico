"""Link sleep follow-up calls to Google Calendar."""

from alembic import op
import sqlalchemy as sa


revision = '91d4c7a2e8b0'
down_revision = '8b5d2f7a4c91'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('sleep_followup_call', sa.Column('google_event_id', sa.String(length=255), nullable=True))
    op.add_column(
        'sleep_followup_call',
        sa.Column('sincronizzazione', sa.String(length=30), server_default='da_sincronizzare', nullable=False),
    )
    op.add_column('sleep_followup_call', sa.Column('difformita_calendario', sa.Text(), nullable=True))
    op.create_index(
        'ix_sleep_followup_call_sincronizzazione',
        'sleep_followup_call', ['sincronizzazione'], unique=False,
    )


def downgrade():
    connection = op.get_bind()
    table = sa.table(
        'sleep_followup_call', sa.column('id', sa.Integer()),
        sa.column('google_event_id', sa.String()),
        sa.column('sincronizzazione', sa.String()),
        sa.column('difformita_calendario', sa.Text()),
    )
    if connection.execute(sa.select(table.c.id).where(sa.or_(
        table.c.google_event_id.isnot(None),
        table.c.difformita_calendario.isnot(None),
        table.c.sincronizzazione != 'da_sincronizzare',
    )).limit(1)).first():
        raise RuntimeError('Esistono riferimenti o stati Calendar. Esportarli prima del downgrade.')
    op.drop_index('ix_sleep_followup_call_sincronizzazione', table_name='sleep_followup_call')
    op.drop_column('sleep_followup_call', 'difformita_calendario')
    op.drop_column('sleep_followup_call', 'sincronizzazione')
    op.drop_column('sleep_followup_call', 'google_event_id')
