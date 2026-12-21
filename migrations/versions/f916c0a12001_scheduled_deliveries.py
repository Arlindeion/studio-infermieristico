"""Allow birth meeting identities in the durable delivery queue."""
from alembic import op
import sqlalchemy as sa

revision = 'f916c0a12001'
down_revision = 'e816c0a12001'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('agenda_delivery') as batch:
        batch.alter_column('entity', existing_type=sa.String(20), type_=sa.String(32), existing_nullable=False)


def downgrade():
    delivery = sa.table('agenda_delivery', sa.column('entity'))
    if op.get_bind().execute(sa.select(delivery.c.entity).where(sa.func.length(delivery.c.entity) > 20).limit(1)).first():
        raise RuntimeError('Conservare le notifiche degli incontri prima del downgrade.')
    with op.batch_alter_table('agenda_delivery') as batch:
        batch.alter_column('entity', existing_type=sa.String(32), type_=sa.String(20), existing_nullable=False)
