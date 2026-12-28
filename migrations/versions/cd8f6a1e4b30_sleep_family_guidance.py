"""Add draft and published follow-up guidance per child."""

from alembic import op
import sqlalchemy as sa


revision = 'cd8f6a1e4b30'
down_revision = 'bc7e5a9d3f20'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('sleep_program_child', sa.Column('family_guidance_draft', sa.Text(), nullable=True))
    op.add_column('sleep_program_child', sa.Column('family_guidance_published', sa.Text(), nullable=True))
    op.add_column('sleep_program_child', sa.Column('family_guidance_updated_at', sa.DateTime(), nullable=True))
    op.add_column('sleep_program_child', sa.Column('family_guidance_published_at', sa.DateTime(), nullable=True))


def downgrade():
    connection = op.get_bind()
    table = sa.table(
        'sleep_program_child',
        sa.column('id', sa.Integer()),
        sa.column('family_guidance_draft', sa.Text()),
        sa.column('family_guidance_published', sa.Text()),
    )
    if connection.execute(sa.select(table.c.id).where(
        sa.or_(table.c.family_guidance_draft.isnot(None), table.c.family_guidance_published.isnot(None))
    ).limit(1)).first():
        raise RuntimeError('Esistono indicazioni pubblicate alle famiglie. Esportarle prima del downgrade.')
    op.drop_column('sleep_program_child', 'family_guidance_published_at')
    op.drop_column('sleep_program_child', 'family_guidance_updated_at')
    op.drop_column('sleep_program_child', 'family_guidance_published')
    op.drop_column('sleep_program_child', 'family_guidance_draft')
