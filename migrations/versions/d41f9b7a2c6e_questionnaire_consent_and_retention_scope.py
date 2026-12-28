"""Separate questionnaire consent evidence and per-child answer retention."""

from alembic import op
import json
import sqlalchemy as sa


revision = 'd41f9b7a2c6e'
down_revision = 'ca4e7b1d2096'
branch_labels = None
depends_on = None


HEALTH_CONSENT_TEXT = (
    'Ho letto l’informativa privacy e acconsento esplicitamente al trattamento '
    'dei dati personali e sanitari inseriti per contestualizzare la consulenza educativa.'
)
MARKETING_CONSENT_TEXT = (
    'Desidero ricevere aggiornamenti su corsi e servizi. '
    'Consenso facoltativo e revocabile.'
)


def upgrade():
    with op.batch_alter_table('questionario_sonno') as batch:
        batch.add_column(sa.Column('sleep_program_child_id', sa.Integer(), nullable=True))
        batch.add_column(sa.Column('delete_after', sa.Date(), nullable=True))
        batch.create_foreign_key(
            'fk_questionario_sonno_sleep_program_child',
            'sleep_program_child', ['sleep_program_child_id'], ['id'],
            ondelete='SET NULL',
        )
        batch.create_index(
            'ix_questionario_sonno_sleep_program_child_id', ['sleep_program_child_id'],
        )
        batch.create_index('ix_questionario_sonno_delete_after', ['delete_after'])

    connection = op.get_bind()
    question = sa.table(
        'questionario_sonno',
        sa.column('id', sa.Integer()),
        sa.column('call_sonno_id', sa.Integer()),
        sa.column('consenso_dati_sanitari', sa.Boolean()),
        sa.column('consenso_marketing', sa.Boolean()),
        sa.column('compilato_il', sa.DateTime()),
    )
    contract = sa.table(
        'sleep_contract_record',
        sa.column('sleep_call_id', sa.Integer()),
        sa.column('kind', sa.String(20)),
        sa.column('terms_version', sa.String(20)),
        sa.column('recorded_at', sa.DateTime()),
        sa.column('snapshot_json', sa.Text()),
        sa.column('pdf_content', sa.LargeBinary()),
    )
    for row in connection.execute(sa.select(
        question.c.call_sonno_id,
        question.c.consenso_dati_sanitari,
        question.c.consenso_marketing,
        question.c.compilato_il,
    )):
        if connection.execute(sa.select(contract.c.sleep_call_id).where(
            contract.c.sleep_call_id == row.call_sonno_id,
            contract.c.kind == 'privacy_consent',
        ).limit(1)).first():
            continue
        recorded_at = row.compilato_il
        snapshot = {
            'record_type': 'questionnaire_privacy_consent',
            'source': 'questionnaire_sonno',
            'recorded_at': recorded_at.isoformat() if recorded_at else None,
            'health_data_consent': bool(row.consenso_dati_sanitari),
            'health_data_consent_text': HEALTH_CONSENT_TEXT,
            'marketing_consent': bool(row.consenso_marketing),
            'marketing_consent_text': MARKETING_CONSENT_TEXT,
            'privacy_notice_url': '/privacy',
        }
        connection.execute(contract.insert().values(
            sleep_call_id=row.call_sonno_id,
            kind='privacy_consent',
            terms_version=None,
            recorded_at=recorded_at,
            snapshot_json=json.dumps(snapshot, ensure_ascii=False, sort_keys=True),
            pdf_content=None,
        ))

    child_scope = sa.text('''
        SELECT q.id AS questionnaire_id, pc.id AS child_id,
               d.delete_after AS diary_delete_after,
               p.delete_after AS program_delete_after
        FROM questionario_sonno q
        JOIN sleep_program p ON p.source_call_id = q.call_sonno_id
        JOIN sleep_program_child pc ON pc.sleep_program_id = p.id
        LEFT JOIN sleep_diary d ON d.program_child_id = pc.id
        ORDER BY q.id, pc.id
    ''')
    scopes = {}
    for row in connection.execute(child_scope):
        scopes.setdefault(row.questionnaire_id, []).append(row)
    for questionnaire_id, candidates in scopes.items():
        # A questionnaire describes one child. Leave multi-child practices
        # unassigned until an admin explicitly selects the matching child.
        if len(candidates) != 1:
            continue
        candidate = candidates[0]
        connection.execute(sa.text('''
            UPDATE questionario_sonno
            SET sleep_program_child_id = :child_id,
                delete_after = COALESCE(:diary_delete_after, :program_delete_after)
            WHERE id = :questionnaire_id
        '''), {
            'child_id': candidate.child_id,
            'diary_delete_after': candidate.diary_delete_after,
            'program_delete_after': candidate.program_delete_after,
            'questionnaire_id': questionnaire_id,
        })

    with op.batch_alter_table('questionario_sonno') as batch:
        batch.drop_column('consenso_dati_sanitari')
        batch.drop_column('consenso_marketing')


def downgrade():
    connection = op.get_bind()
    op.add_column(
        'questionario_sonno',
        sa.Column('consenso_dati_sanitari', sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        'questionario_sonno',
        sa.Column('consenso_marketing', sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    scoped_answers = connection.execute(sa.text('''
        SELECT id FROM questionario_sonno
        WHERE sleep_program_child_id IS NOT NULL OR delete_after IS NOT NULL
        LIMIT 1
    ''' )).first()
    if scoped_answers:
        raise RuntimeError(
            'Esistono questionari con perimetro individuale. Esportarli prima del downgrade.'
        )
    question = sa.table(
        'questionario_sonno', sa.column('call_sonno_id', sa.Integer()),
        sa.column('consenso_dati_sanitari', sa.Boolean()),
        sa.column('consenso_marketing', sa.Boolean()),
    )
    contract = sa.table(
        'sleep_contract_record', sa.column('sleep_call_id', sa.Integer()),
        sa.column('kind', sa.String(20)), sa.column('snapshot_json', sa.Text()),
    )
    for row in connection.execute(sa.select(
        contract.c.sleep_call_id, contract.c.snapshot_json,
    ).where(contract.c.kind == 'privacy_consent')):
        try:
            snapshot = json.loads(row.snapshot_json)
        except (TypeError, json.JSONDecodeError):
            continue
        connection.execute(question.update().where(
            question.c.call_sonno_id == row.sleep_call_id,
        ).values(
            consenso_dati_sanitari=bool(snapshot.get('health_data_consent')),
            consenso_marketing=bool(snapshot.get('marketing_consent')),
        ))
    # Consent rows remain available in sleep_contract_record after downgrade.
    with op.batch_alter_table('questionario_sonno') as batch:
        batch.drop_index('ix_questionario_sonno_delete_after')
        batch.drop_index('ix_questionario_sonno_sleep_program_child_id')
        batch.drop_column('delete_after')
        batch.drop_constraint(
            'fk_questionario_sonno_sleep_program_child', type_='foreignkey',
        )
        batch.drop_column('sleep_program_child_id')
