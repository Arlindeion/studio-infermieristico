"""Add revocable shared family access to a sleep program."""

from alembic import op
import sqlalchemy as sa


revision = '83f2b1c67a10'
down_revision = 'c18a7d4e2f90'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'sleep_family_access',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('sleep_program_id', sa.Integer(), nullable=False),
        sa.Column('token_hash', sa.String(length=64), nullable=False),
        sa.Column('issued_at', sa.DateTime(), nullable=False),
        sa.Column('revoked_at', sa.DateTime(), nullable=True),
        sa.Column('last_used_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(
            ['sleep_program_id'], ['sleep_program.id'], ondelete='CASCADE',
            name='fk_sleep_family_access_program',
        ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('sleep_program_id', name='uq_sleep_family_access_program'),
    )
    op.create_index(
        'ix_sleep_family_access_token_hash', 'sleep_family_access', ['token_hash'], unique=True,
    )
    op.create_index('ix_sleep_family_access_revoked_at', 'sleep_family_access', ['revoked_at'])


def downgrade():
    connection = op.get_bind()
    table = sa.table('sleep_family_access', sa.column('id', sa.Integer()))
    if connection.execute(sa.select(table.c.id).limit(1)).first():
        raise RuntimeError('La tabella sleep_family_access contiene dati. Esportarli prima del downgrade.')
    op.drop_index('ix_sleep_family_access_revoked_at', table_name='sleep_family_access')
    op.drop_index('ix_sleep_family_access_token_hash', table_name='sleep_family_access')
    op.drop_table('sleep_family_access')
