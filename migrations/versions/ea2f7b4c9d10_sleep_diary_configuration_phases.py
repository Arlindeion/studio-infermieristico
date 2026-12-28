"""Version per-child diary questions and guidance by effective date."""

from alembic import op
import sqlalchemy as sa

revision = 'ea2f7b4c9d10'
down_revision = 'd41f9b7a2c6e'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'sleep_diary_phase',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('program_child_id', sa.Integer(), nullable=False),
        sa.Column('effective_from', sa.Date(), nullable=False),
        sa.Column('period_start', sa.Date(), nullable=True),
        sa.Column('period_end', sa.Date(), nullable=True),
        sa.Column('status', sa.String(length=16), nullable=False),
        sa.Column('question_ids', sa.Text(), nullable=False),
        sa.Column('custom_questions', sa.Text(), nullable=False),
        sa.Column('night_detail_mode', sa.String(length=16), nullable=False),
        sa.Column('nap_end_enabled', sa.Boolean(), nullable=False),
        sa.Column('family_guidance', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('activated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['program_child_id'], ['sleep_program_child.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_sleep_diary_phase_program_child_id', 'sleep_diary_phase', ['program_child_id'])
    op.create_index('ix_sleep_diary_phase_effective_from', 'sleep_diary_phase', ['effective_from'])
    op.create_index('ix_sleep_diary_phase_status', 'sleep_diary_phase', ['status'])
    with op.batch_alter_table('sleep_diary_day') as batch_op:
        batch_op.add_column(sa.Column('phase_id', sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            'fk_sleep_diary_day_phase_id', 'sleep_diary_phase',
            ['phase_id'], ['id'], ondelete='SET NULL',
        )
        batch_op.create_index('ix_sleep_diary_day_phase_id', ['phase_id'])


def downgrade():
    bind = op.get_bind()
    count = bind.execute(sa.text("SELECT count(*) FROM sleep_diary_phase WHERE status != 'draft'")).scalar_one()
    if count:
        raise RuntimeError('Le fasi attive contengono la configurazione storica dei diari. Esportarle prima del downgrade.')
    with op.batch_alter_table('sleep_diary_day') as batch_op:
        batch_op.drop_index('ix_sleep_diary_day_phase_id')
        batch_op.drop_constraint('fk_sleep_diary_day_phase_id', type_='foreignkey')
        batch_op.drop_column('phase_id')
    op.drop_index('ix_sleep_diary_phase_status', table_name='sleep_diary_phase')
    op.drop_index('ix_sleep_diary_phase_effective_from', table_name='sleep_diary_phase')
    op.drop_index('ix_sleep_diary_phase_program_child_id', table_name='sleep_diary_phase')
    op.drop_table('sleep_diary_phase')
