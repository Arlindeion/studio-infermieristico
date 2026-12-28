"""Persist one private administrative PDF per closed child diary."""

from alembic import op
import sqlalchemy as sa


revision = '6d2a9f4b7c10'
down_revision = '5c8d1a42e7f0'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'sleep_diary_archive',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('sleep_diary_id', sa.Integer(), nullable=False),
        sa.Column('pdf_content', sa.LargeBinary(), nullable=False),
        sa.Column('sha256', sa.String(length=64), nullable=False),
        sa.Column('generated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ['sleep_diary_id'], ['sleep_diary.id'], ondelete='CASCADE',
            name='fk_sleep_diary_archive_diary',
        ),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        'ix_sleep_diary_archive_sleep_diary_id',
        'sleep_diary_archive', ['sleep_diary_id'], unique=True,
    )


def downgrade():
    connection = op.get_bind()
    table = sa.table('sleep_diary_archive', sa.column('id', sa.Integer()))
    if connection.execute(sa.select(table.c.id).limit(1)).first():
        raise RuntimeError('La tabella sleep_diary_archive contiene PDF. Esportarli prima del downgrade.')
    op.drop_index('ix_sleep_diary_archive_sleep_diary_id', table_name='sleep_diary_archive')
    op.drop_table('sleep_diary_archive')
