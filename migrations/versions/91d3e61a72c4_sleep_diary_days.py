"""Add editable daily notes to each child sleep diary."""

from alembic import op
import sqlalchemy as sa


revision = '91d3e61a72c4'
down_revision = '83f2b1c67a10'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'sleep_diary_day',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('sleep_diary_id', sa.Integer(), nullable=False),
        sa.Column('observed_on', sa.Date(), nullable=False),
        sa.Column('nap_times', sa.Text(), nullable=True),
        sa.Column('mood', sa.String(length=200), nullable=True),
        sa.Column('night_wakes', sa.Text(), nullable=True),
        sa.Column('helpful_comfort', sa.Text(), nullable=True),
        sa.Column('compiler_role', sa.String(length=40), nullable=True),
        sa.Column('sleep_settler', sa.String(length=40), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ['sleep_diary_id'], ['sleep_diary.id'], ondelete='CASCADE',
            name='fk_sleep_diary_day_diary',
        ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('sleep_diary_id', 'observed_on', name='uq_sleep_diary_day_date'),
    )
    op.create_index('ix_sleep_diary_day_sleep_diary_id', 'sleep_diary_day', ['sleep_diary_id'])


def downgrade():
    connection = op.get_bind()
    table = sa.table('sleep_diary_day', sa.column('id', sa.Integer()))
    if connection.execute(sa.select(table.c.id).limit(1)).first():
        raise RuntimeError('La tabella sleep_diary_day contiene dati. Esportarli prima del downgrade.')
    op.drop_index('ix_sleep_diary_day_sleep_diary_id', table_name='sleep_diary_day')
    op.drop_table('sleep_diary_day')
