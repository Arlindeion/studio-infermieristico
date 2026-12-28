"""Remove family diary bearer links from existing operational email copies."""

from alembic import op
import sqlalchemy as sa

revision = '7c4e1b9a2d60'
down_revision = '6b9d2f4a1c80'
branch_labels = None
depends_on = None


def upgrade():
    email = sa.table(
        'email_operativa',
        sa.column('entita_tipo', sa.String(40)),
        sa.column('corpo', sa.Text()),
    )
    # SleepProgram is the entity used for family access-link emails. Keep the
    # delivery metadata but never read or reconstruct the original credential.
    op.execute(email.update().where(email.c.entita_tipo == 'SleepProgram').values(
        corpo=(
            'Il diario del sonno è attivo. Puoi aprirlo da questo link condiviso con chi '
            'partecipa alla compilazione in famiglia:\n\n'
            '[Link riservato: escluso dal registro]\n\n'
            'La compilazione non è quotidiana né obbligatoria. Gli orari possono essere '
            'indicativi; non occorre segnare ogni minuto.\n\nS.C. Studio Infermieristico'
        ),
    ))


def downgrade():
    # The removed bearer secret cannot and must not be reconstructed.
    pass
