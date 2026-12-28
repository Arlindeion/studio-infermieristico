"""Track retention for programs that do not have a family diary."""

from alembic import op
import sqlalchemy as sa


revision = 'ca4e7b1d2096'
down_revision = 'ab7d2c4e901f'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        'sleep_program',
        sa.Column('diary_enabled', sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column('sleep_program', sa.Column('closed_at', sa.DateTime(), nullable=True))
    op.add_column('sleep_program', sa.Column('delete_after', sa.Date(), nullable=True))
    op.create_index('ix_sleep_program_delete_after', 'sleep_program', ['delete_after'])
    op.execute(sa.text(
        "UPDATE sleep_program SET diary_enabled = true WHERE id IN ("
        "SELECT DISTINCT c.sleep_program_id FROM sleep_program_child c "
        "JOIN sleep_diary d ON d.program_child_id = c.id)"
    ))


def downgrade():
    connection = op.get_bind()
    table = sa.table(
        'sleep_program', sa.column('id', sa.Integer()),
        sa.column('diary_enabled', sa.Boolean()),
        sa.column('closed_at', sa.DateTime()),
        sa.column('delete_after', sa.Date()),
    )
    if connection.execute(sa.select(table.c.id).where(sa.or_(
        table.c.diary_enabled.is_(True),
        table.c.closed_at.isnot(None),
        table.c.delete_after.isnot(None),
    )).limit(1)).first():
        raise RuntimeError('Esistono stati o scadenze di conservazione dei percorsi. Esportarli prima del downgrade.')
    op.drop_index('ix_sleep_program_delete_after', table_name='sleep_program')
    op.drop_column('sleep_program', 'delete_after')
    op.drop_column('sleep_program', 'closed_at')
    op.drop_column('sleep_program', 'diary_enabled')
