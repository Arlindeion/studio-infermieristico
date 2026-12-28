"""Store versioned, child-specific sleep plan PDFs."""

from alembic import op
import sqlalchemy as sa


revision = 'ab7d2c4e901f'
down_revision = '94c1e7a6d2b8'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'sleep_program_document',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('program_child_id', sa.Integer(), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('original_filename', sa.String(length=255), nullable=False),
        sa.Column('content_type', sa.String(length=80), nullable=False),
        sa.Column('sha256', sa.String(length=64), nullable=False),
        sa.Column('pdf_content', sa.LargeBinary(), nullable=False),
        sa.Column('recipient', sa.String(length=255), nullable=True),
        sa.Column('email_subject', sa.String(length=255), nullable=True),
        sa.Column('email_body', sa.Text(), nullable=True),
        sa.Column('email_status', sa.String(length=20), nullable=False),
        sa.Column('email_error', sa.Text(), nullable=True),
        sa.Column('sent_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['program_child_id'], ['sleep_program_child.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('program_child_id', 'version', name='uq_sleep_program_document_version'),
    )
    op.create_index(
        'ix_sleep_program_document_program_child_id', 'sleep_program_document', ['program_child_id'],
    )


def downgrade():
    connection = op.get_bind()
    table = sa.table('sleep_program_document', sa.column('id', sa.Integer()))
    if connection.execute(sa.select(table.c.id).limit(1)).first():
        raise RuntimeError('La tabella sleep_program_document contiene piani PDF. Esportarli prima del downgrade.')
    op.drop_index('ix_sleep_program_document_program_child_id', table_name='sleep_program_document')
    op.drop_table('sleep_program_document')
