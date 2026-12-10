"""Store invoice recipient details on appointments and course registrations."""
from alembic import op
import sqlalchemy as sa

revision = 'aa481b2601fc'
down_revision = 'b7e2d9c4a601'
branch_labels = None
depends_on = None

tables = ('appuntamento', 'iscrizione_corso')


def upgrade():
    for table in tables:
        op.add_column(table, sa.Column('billing_details', sa.JSON(none_as_null=True), nullable=True))


def downgrade():
    for table in tables:
        if op.get_bind().scalar(sa.select(sa.literal(1)).select_from(sa.table(table))
                                .where(sa.column('billing_details').is_not(None)).limit(1)):
            raise RuntimeError('Downgrade bloccato: sono presenti dati di fatturazione.')
    for table in tables:
        with op.batch_alter_table(table) as batch:
            batch.drop_column('billing_details')
