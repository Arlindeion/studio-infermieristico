"""Add family sleep programs and child-specific diary lifecycle records."""

from alembic import op
import sqlalchemy as sa


revision = 'c18a7d4e2f90'
down_revision = 'b126c0a12001'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'sleep_program',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('family_persona_id', sa.Integer(), nullable=True),
        sa.Column('source_call_id', sa.Integer(), nullable=True),
        sa.Column('origin', sa.String(length=20), nullable=False, server_default='manual'),
        sa.Column('formula', sa.String(length=30), nullable=True),
        sa.Column('status', sa.String(length=30), nullable=False, server_default='draft'),
        sa.Column('started_on', sa.Date(), nullable=True),
        sa.Column('questionnaire_submitted_on', sa.Date(), nullable=True),
        sa.Column('diary_due_on', sa.Date(), nullable=True),
        sa.Column('whatsapp_started_on', sa.Date(), nullable=True),
        sa.Column('whatsapp_ends_on', sa.Date(), nullable=True),
        sa.Column('agreed_amount_cents', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ['family_persona_id'], ['persona.id'], ondelete='RESTRICT',
            name='fk_sleep_program_family_persona',
        ),
        sa.ForeignKeyConstraint(
            ['source_call_id'], ['call_sonno.id'], ondelete='RESTRICT',
            name='fk_sleep_program_source_call',
        ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('source_call_id', name='uq_sleep_program_source_call'),
    )
    op.create_index('ix_sleep_program_family_persona_id', 'sleep_program', ['family_persona_id'])
    op.create_index('ix_sleep_program_status', 'sleep_program', ['status'])
    op.create_index('ix_sleep_program_diary_due_on', 'sleep_program', ['diary_due_on'])

    op.create_table(
        'sleep_program_child',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('sleep_program_id', sa.Integer(), nullable=False),
        sa.Column('child_persona_id', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ['sleep_program_id'], ['sleep_program.id'], ondelete='CASCADE',
            name='fk_sleep_program_child_program',
        ),
        sa.ForeignKeyConstraint(
            ['child_persona_id'], ['persona.id'], ondelete='RESTRICT',
            name='fk_sleep_program_child_persona',
        ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('sleep_program_id', 'child_persona_id', name='uq_sleep_program_child'),
    )
    op.create_index('ix_sleep_program_child_sleep_program_id', 'sleep_program_child', ['sleep_program_id'])
    op.create_index('ix_sleep_program_child_child_persona_id', 'sleep_program_child', ['child_persona_id'])

    op.create_table(
        'sleep_diary',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('program_child_id', sa.Integer(), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False, server_default='draft'),
        sa.Column('activated_at', sa.DateTime(), nullable=True),
        sa.Column('suspended_at', sa.DateTime(), nullable=True),
        sa.Column('closed_at', sa.DateTime(), nullable=True),
        sa.Column('delete_after', sa.Date(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ['program_child_id'], ['sleep_program_child.id'], ondelete='CASCADE',
            name='fk_sleep_diary_program_child',
        ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('program_child_id', name='uq_sleep_diary_program_child'),
    )
    op.create_index('ix_sleep_diary_status', 'sleep_diary', ['status'])
    op.create_index('ix_sleep_diary_closed_at', 'sleep_diary', ['closed_at'])
    op.create_index('ix_sleep_diary_delete_after', 'sleep_diary', ['delete_after'])


def downgrade():
    connection = op.get_bind()
    for table_name in ('sleep_diary', 'sleep_program_child', 'sleep_program'):
        table = sa.table(table_name, sa.column('id', sa.Integer()))
        if connection.execute(sa.select(table.c.id).limit(1)).first():
            raise RuntimeError(f'La tabella {table_name} contiene dati. Esportarli prima del downgrade.')

    op.drop_index('ix_sleep_diary_delete_after', table_name='sleep_diary')
    op.drop_index('ix_sleep_diary_closed_at', table_name='sleep_diary')
    op.drop_index('ix_sleep_diary_status', table_name='sleep_diary')
    op.drop_table('sleep_diary')

    op.drop_index('ix_sleep_program_child_child_persona_id', table_name='sleep_program_child')
    op.drop_index('ix_sleep_program_child_sleep_program_id', table_name='sleep_program_child')
    op.drop_table('sleep_program_child')

    op.drop_index('ix_sleep_program_diary_due_on', table_name='sleep_program')
    op.drop_index('ix_sleep_program_status', table_name='sleep_program')
    op.drop_index('ix_sleep_program_family_persona_id', table_name='sleep_program')
    op.drop_table('sleep_program')
