"""Persist Dashboard Sonno alert preferences and read state."""

from alembic import op
import sqlalchemy as sa

revision = '71bcf0a2e934'
down_revision = 'f5d3c7a19b42'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('admin') as batch_op:
        batch_op.add_column(sa.Column('sleep_alert_preferences', sa.Text(), nullable=True))
        batch_op.add_column(sa.Column('sleep_alerts_read', sa.Text(), nullable=True))


def downgrade():
    connection = op.get_bind()
    row = connection.execute(sa.text(
        "SELECT count(*) FROM admin WHERE sleep_alert_preferences IS NOT NULL "
        "OR sleep_alerts_read IS NOT NULL"
    )).scalar_one()
    if row:
        raise RuntimeError(
            'Le preferenze e lo stato degli avvisi Sonno contengono dati; conservarli prima del downgrade.'
        )
    with op.batch_alter_table('admin') as batch_op:
        batch_op.drop_column('sleep_alerts_read')
        batch_op.drop_column('sleep_alert_preferences')
