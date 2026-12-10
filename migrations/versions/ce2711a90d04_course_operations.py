"""Course meetings, Academy enrollment sheets and reminder delivery."""
from alembic import op
import sqlalchemy as sa

revision = 'ce2711a90d04'
down_revision = 'd143a6b9c201'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('corso', sa.Column('academy_type', sa.String(100)))
    op.add_column('corso', sa.Column('weaning', sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column('iscrizione_corso', sa.Column('academy_photo', sa.LargeBinary()))
    op.add_column('percorso_accompagnamento', sa.Column('reminder_emails', sa.JSON(none_as_null=True)))
    op.add_column('incontro_accompagnamento', sa.Column('end_time', sa.String(5)))
    op.create_table('course_reminder', sa.Column('delivery_key', sa.String(64), primary_key=True),
                    sa.Column('event_date', sa.Date(), nullable=False))


def downgrade():
    op.drop_table('course_reminder')
    for table, column in [('corso', 'academy_type'), ('corso', 'weaning'), ('iscrizione_corso', 'academy_photo'),
                          ('percorso_accompagnamento', 'reminder_emails'), ('incontro_accompagnamento', 'end_time')]:
        op.drop_column(table, column)
