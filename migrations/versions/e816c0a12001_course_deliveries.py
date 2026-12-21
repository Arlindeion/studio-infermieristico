"""Context for durable course notifications."""
from alembic import op
import sqlalchemy as sa

revision = 'e816c0a12001'
down_revision = 'd716c0a12001'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('course_recovery_invitation', sa.Column('reserved_at', sa.DateTime(), nullable=True))
    op.add_column('agenda_delivery', sa.Column('context', sa.JSON(none_as_null=True), nullable=True))


def downgrade():
    delivery = sa.table('agenda_delivery', sa.column('entity'), sa.column('state'))
    active = sa.select(delivery.c.state).where(
        delivery.c.entity == 'IscrizioneCorso',
        delivery.c.state.notin_(['done', 'obsolete', 'resolved']),
    ).limit(1)
    if op.get_bind().execute(active).first():
        raise RuntimeError('Verificare le notifiche dei corsi ancora aperte prima del downgrade.')
    invitations = sa.table('course_recovery_invitation', sa.column('reserved_at'),
                           sa.column('sent_at'), sa.column('hold_until'), sa.column('send_status'))
    uncertain = sa.select(invitations.c.reserved_at).where(
        invitations.c.reserved_at.isnot(None), invitations.c.sent_at.is_(None),
        invitations.c.hold_until > sa.func.current_timestamp(),
        invitations.c.send_status.notin_(['Rinunciato', 'Riserva liberata']),
    ).limit(1)
    if op.get_bind().execute(uncertain).first():
        raise RuntimeError('Verificare le riserve di recupero con invio incerto prima del downgrade.')
    with op.batch_alter_table('agenda_delivery') as batch:
        batch.drop_column('context')
    with op.batch_alter_table('course_recovery_invitation') as batch:
        batch.drop_column('reserved_at')
