"""Fixed, optional family self-assessment questions for sleep diaries."""

import json
import hashlib

SELF_ASSESSMENT_QUESTIONS = (
    {
        'id': 'settling', 'group': 'Autovalutazione', 'label': 'Com’è stato l’addormentamento?',
        'type': 'choice', 'options': ('Sereno', 'Con qualche difficoltà', 'Faticoso', 'Non lo so'),
    },
    {
        'id': 'naps', 'group': 'Autovalutazione', 'label': 'Come sono andati i riposini?',
        'type': 'choice', 'options': ('Sereni', 'Variabili', 'Faticosi', 'Oggi non ha dormito'),
    },
    {
        'id': 'night', 'group': 'Autovalutazione', 'label': 'Come descriveresti la notte?',
        'type': 'choice', 'options': ('Tranquilla', 'Con alcuni risvegli', 'Faticosa', 'Non ricordo'),
    },
    {
        'id': 'caregiver_rest', 'group': 'Autovalutazione', 'label': 'Come ti sei sentito/a rispetto al tuo riposo?',
        'type': 'choice', 'options': ('Ho riposato', 'In parte', 'Poco', 'Preferisco non rispondere'),
    },
    {
        'id': 'helpful', 'group': 'Autovalutazione', 'label': 'Che cosa ti è stato più utile?',
        'type': 'text', 'max_length': 500,
    },
    {
        'id': 'noticed_change', 'group': 'Autovalutazione', 'label': 'Hai notato un piccolo cambiamento?',
        'type': 'text', 'max_length': 500,
    },
    {
        'id': 'day_context', 'group': 'Giornata',
        'label': 'Com’è stata la giornata?', 'type': 'choice',
        'options': ('Simile al solito', 'Tranquilla', 'Intensa', 'Nido o con altri caregiver', 'Diversa dal solito'),
    },
    {
        'id': 'bedtime_routine', 'group': 'Routine serale e addormentamento',
        'label': 'Che cosa avete fatto prima della nanna?', 'type': 'text', 'max_length': 1000,
    },
    {
        'id': 'settling_support', 'group': 'Routine serale e addormentamento',
        'label': 'Come si è addormentato/a e chi era con lui/lei?', 'type': 'text', 'max_length': 1000,
    },
    {
        'id': 'night_waking_story', 'group': 'Notte',
        'label': 'Che cosa è successo ai risvegli e come si è riaddormentato/a?',
        'type': 'text', 'max_length': 1500,
    },
    {
        'id': 'night_feeding_notes', 'group': 'Notte',
        'label': 'Poppate, biberon o pasti durante la notte', 'type': 'text', 'max_length': 1000,
    },
    {
        'id': 'hardest_part', 'group': 'Osservazioni e progressi',
        'label': 'Qual è stato il momento più faticoso?', 'type': 'text', 'max_length': 1000,
    },
    {
        'id': 'helped_during_night', 'group': 'Osservazioni e progressi',
        'label': 'Che cosa ha aiutato durante la notte?', 'type': 'text', 'max_length': 1000,
    },
    {
        'id': 'long_waking', 'group': 'Domande specifiche del percorso',
        'label': 'Ci sono state veglie notturne lunghe (oltre un’ora)?', 'type': 'choice',
        'options': ('Sì', 'No', 'Non ricordo'),
    },
    {
        'id': 'movement_support', 'group': 'Domande specifiche del percorso',
        'label': 'È stato usato il movimento o la fitball per accompagnare il sonno?',
        'type': 'choice', 'options': ('Sì', 'No', 'Non applicabile', 'Non ricordo'),
    },
    {
        'id': 'settling_without_movement', 'group': 'Domande specifiche del percorso',
        'label': 'C’è stato un addormentamento senza movimento o fitball?',
        'type': 'choice', 'options': ('Sì', 'No', 'Non applicabile', 'Non ricordo'),
    },
    {
        'id': 'caregiver_fatigue_scale', 'group': 'Osservazioni e progressi',
        'label': 'Quanta fatica hai sentito oggi? (0 = poca, 10 = moltissima)',
        'type': 'choice', 'options': tuple(str(value) for value in range(11)) + ('Preferisco non rispondere',),
    },
    {
        'id': 'what_got_easier', 'group': 'Osservazioni e progressi',
        'label': 'Che cosa è diventato un po’ più semplice?', 'type': 'text', 'max_length': 1000,
    },
    {
        'id': 'summary_main_difficulty', 'group': 'Riepilogo finale',
        'label': 'Nel periodo osservato, che cosa ha pesato di più?',
        'type': 'text', 'max_length': 1000,
    },
    {
        'id': 'summary_observations', 'group': 'Riepilogo finale',
        'label': 'Qual è la fotografia complessiva del sonno in questo periodo?',
        'type': 'text', 'max_length': 1500,
    },
    {
        'id': 'summary_helpful_factors', 'group': 'Riepilogo finale',
        'label': 'Quali cose sembrano aiutare il sonno?',
        'type': 'text', 'max_length': 1000,
    },
    {
        'id': 'summary_hard_factors', 'group': 'Riepilogo finale',
        'label': 'Quali cose sembrano rendere il sonno più faticoso?',
        'type': 'text', 'max_length': 1000,
    },
    {
        'id': 'summary_consult_questions', 'group': 'Riepilogo finale',
        'label': 'Quali domande o dubbi vuoi portare in consulenza?',
        'type': 'text', 'max_length': 1000,
    },
    {
        'id': 'evening_routine_started_at', 'group': 'Routine serale e addormentamento',
        'label': 'A che ora è iniziata la routine serale?',
        'type': 'text', 'max_length': 200,
    },
    {
        'id': 'evening_put_down_at', 'group': 'Routine serale e addormentamento',
        'label': 'A che ora è stato messo/a a dormire?',
        'type': 'text', 'max_length': 200,
    },
    {
        'id': 'evening_fell_asleep_at', 'group': 'Routine serale e addormentamento',
        'label': 'A che ora si è addormentato/a?',
        'type': 'text', 'max_length': 200,
    },
)

QUESTION_BY_ID = {question['id']: question for question in SELF_ASSESSMENT_QUESTIONS}

# Composites remain defined in code, as requested; they are not an editable
# question catalogue. Common questions are merged by stable id when models are
# combined, so a night prompt can never be rendered twice.
STANDARD_DIARY_MODELS = {
    'diario_base': {
        'name': 'Diario base',
        'question_ids': ('day_context', 'bedtime_routine', 'settling_support', 'helpful', 'noticed_change'),
        'dependencies': (), 'measure_ids': ('completed_days',),
    },
    'risvegli_notturni': {
        'name': 'Risvegli notturni',
        'question_ids': ('night_waking_story', 'night_feeding_notes', 'long_waking', 'helped_during_night'),
        'dependencies': ('night_detail_mode:detailed',),
        'measure_ids': ('night_event_count', 'average_awake_minutes'),
    },
    'riduzione_poppate': {
        'name': 'Riduzione delle poppate',
        'question_ids': ('night_feeding_notes', 'settling_without_movement', 'helped_during_night'),
        'dependencies': ('night_detail_mode:detailed',), 'measure_ids': ('night_event_count',),
    },
    'pisolini_brevi': {
        'name': 'Pisolini brevi',
        'question_ids': ('day_context', 'naps', 'hardest_part', 'what_got_easier'),
        'dependencies': ('nap_end_enabled',), 'measure_ids': ('nap_count', 'average_nap_minutes'),
    },
    'addormentamento': {
        'name': 'Addormentamento',
        'question_ids': ('bedtime_routine', 'settling_support', 'movement_support', 'settling_without_movement'),
        'dependencies': ('night_detail_mode:detailed',), 'measure_ids': ('average_awake_minutes',),
    },
    'cambio_caregiver': {
        'name': 'Cambio caregiver',
        'question_ids': ('day_context', 'settling_support', 'helpful', 'caregiver_rest'),
        'dependencies': (), 'measure_ids': ('completed_days',),
    },
    'inserimento_nido': {
        'name': 'Inserimento al nido',
        'question_ids': ('day_context', 'naps', 'night', 'what_got_easier'),
        'dependencies': ('nap_end_enabled',),
        'measure_ids': ('completed_days', 'nap_count', 'average_nap_minutes'),
    },
    'diario_completo': {
        'name': 'Diario completo',
        'question_ids': tuple(question['id'] for question in SELF_ASSESSMENT_QUESTIONS),
        'dependencies': ('night_detail_mode:detailed', 'nap_end_enabled'),
        'measure_ids': (
            'completed_days', 'nap_count', 'average_nap_minutes',
            'night_event_count', 'average_awake_minutes',
        ),
    },
}


def combine_question_ids(*groups):
    """Return a stable first-seen union of fixed question identifiers."""
    result = []
    seen = set()
    for group in groups:
        for question_id in group:
            if question_id in QUESTION_BY_ID and question_id not in seen:
                seen.add(question_id)
                result.append(question_id)
    return tuple(result)


def build_custom_questions(raw_text, participant_id):
    """Create bounded, free-response prompts for one child-specific diary."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        return ()
    labels = [line.strip() for line in raw_text.splitlines() if line.strip()]
    if len(labels) > 10:
        raise ValueError('Puoi aggiungere al massimo 10 domande personalizzate.')
    if any(len(label) > 200 for label in labels):
        raise ValueError('Ogni domanda personalizzata può contenere al massimo 200 caratteri.')
    normalized = [label.casefold() for label in labels]
    if len(normalized) != len(set(normalized)):
        raise ValueError('Rimuovi le domande personalizzate duplicate.')
    return tuple({
        'id': f'custom_{participant_id}_{hashlib.sha256(label.casefold().encode("utf-8")).hexdigest()[:12]}',
        'group': 'Domande scritte per questo diario',
        'label': label,
        'type': 'text',
        'max_length': 1000,
    } for label in labels)


def read_custom_questions(raw_value):
    """Read stored custom prompts defensively for existing diaries."""
    try:
        questions = json.loads(raw_value or '[]')
    except (TypeError, ValueError):
        return ()
    if not isinstance(questions, list):
        return ()
    valid = []
    for question in questions:
        if not isinstance(question, dict):
            continue
        question_id = question.get('id')
        label = question.get('label')
        if (isinstance(question_id, str) and question_id.startswith('custom_')
                and isinstance(label, str) and label.strip()):
            valid.append({
                'id': question_id, 'group': 'Domande scritte per questo diario',
                'label': label.strip()[:200], 'type': 'text', 'max_length': 1000,
            })
    return tuple(valid)

SPECIAL_EVENTS = {
    'malessere': 'Malessere',
    'dentizione': 'Dentizione',
    'vaccinazione': 'Vaccinazione',
    'viaggio': 'Viaggio',
    'nido': 'Nido',
    'cambio_caregiver': 'Cambio caregiver',
    'uscita': 'Uscita',
    'routine_diversa': 'Routine diversa',
    'altro': 'Altro',
}

NAP_EXPERIENCES = {
    'serena_con_coccole': 'Serena con le coccole',
    'si_e_addormentata': 'Si è addormentato/a',
    'pianto_si_calma': 'Ha pianto e si è calmato/a',
    'difficile_consolare': 'Difficile da consolare',
    'tentativo_interrotto': 'Tentativo interrotto',
}

NAP_HELPFUL_METHODS = {
    'braccia': 'Braccia',
    'voce': 'Voce',
    'movimento': 'Movimento',
    'ciuccio': 'Ciuccio',
    'altro': 'Altro',
}
