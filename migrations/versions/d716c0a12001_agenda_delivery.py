"""Transactional delivery intents for appointments and sleep calls."""
from alembic import op
import sqlalchemy as sa

revision = 'd716c0a12001'
down_revision = 'c516c0a12001'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'agenda_delivery',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('batch', sa.String(32), nullable=False),
        sa.Column('entity', sa.String(20), nullable=False),
        sa.Column('entity_id', sa.Integer(), nullable=False),
        sa.Column('action', sa.String(24), nullable=False),
        sa.Column('fingerprint', sa.String(64), nullable=False),
        sa.Column('state', sa.String(16), nullable=False),
        sa.Column('attempts', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('available_at', sa.DateTime(), nullable=False),
        sa.UniqueConstraint('batch', 'action', name='uq_agenda_delivery_action'),
    )
    op.create_index('ix_agenda_delivery_due', 'agenda_delivery', ['state', 'available_at'])
    op.create_index('ix_agenda_delivery_entity', 'agenda_delivery', ['entity', 'entity_id'])


def downgrade():
    delivery = sa.table('agenda_delivery', sa.column('state'))
    pending = sa.select(delivery.c.state).where(
        delivery.c.state.notin_(['done', 'obsolete', 'resolved'])
    ).limit(1)
    if op.get_bind().execute(pending).first():
        raise RuntimeError('Verificare le notifiche agenda ancora aperte prima del downgrade.')
    op.drop_table('agenda_delivery')
