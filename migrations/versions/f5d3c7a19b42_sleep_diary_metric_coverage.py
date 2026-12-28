"""Track explicit complete, partial, unknown and zero diary sections."""

from alembic import op
import sqlalchemy as sa

revision = 'f5d3c7a19b42'
down_revision = 'ea2f7b4c9d10'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('sleep_diary_day') as batch_op:
        batch_op.add_column(sa.Column('nap_completeness', sa.String(length=16), nullable=True))
        batch_op.add_column(sa.Column('night_completeness', sa.String(length=16), nullable=True))
        batch_op.add_column(sa.Column('feeding_completeness', sa.String(length=16), nullable=True))


def downgrade():
    bind = op.get_bind()
    count = bind.execute(sa.text(
        "SELECT count(*) FROM sleep_diary_day WHERE nap_completeness IS NOT NULL "
        "OR night_completeness IS NOT NULL OR feeding_completeness IS NOT NULL"
    )).scalar_one()
    if count:
        raise RuntimeError('Le dichiarazioni di completezza sono necessarie ai denominatori. Esportarle prima del downgrade.')
    with op.batch_alter_table('sleep_diary_day') as batch_op:
        batch_op.drop_column('feeding_completeness')
        batch_op.drop_column('night_completeness')
        batch_op.drop_column('nap_completeness')
