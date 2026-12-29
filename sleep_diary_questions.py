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
        'options': ('Simile al solito', 'Tranquilla', 'Intensa', 'Nido o con altri caregiver', 'Diversa dal solito',
                    'Dentizione', 'Malattia', 'Altro'),
    },
    {
        'id': 'night_quality', 'group': 'Notte', 'label': 'Com’è andata la notte?',
        'type': 'choice', 'options': ('Bene', 'Faticosa'),
    },
    {
        'id': 'bedtime_actions', 'group': 'Routine serale e addormentamento',
        'label': 'Cosa avete fatto prima della nanna?', 'type': 'choice',
        'options': ('Bagnetto', 'Pigiamino', 'Massaggio', 'Poppata/biberon', 'Libro', 'Coccole', 'Luci basse', 'Suoni'),
    },
    {
        'id': 'settling_methods', 'group': 'Routine serale e addormentamento',
        'label': 'Come si è addormentato/a?', 'type': 'choice',
        'options': ('Seno', 'Biberon', 'Ciuccio', 'Braccio', 'Dondolato', 'Accarezzato',
                    'Genitore accanto', 'Lettino/culla', 'Lettone'),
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

DIARY_QUESTION_SECTIONS = (
    ('autovalutazione', 'Autovalutazione'),
    ('percorso', 'Domande specifiche del percorso'),
    ('giornata', 'Giornata'),
    ('notte', 'Notte'),
    ('osservazioni', 'Osservazioni e progressi'),
    ('routine', 'Routine serale e addormentamento'),
)
SECTION_BY_KEY = dict(DIARY_QUESTION_SECTIONS)
CREATION_CHOICE_OPTIONS = {
    'day_context': ('Normale', 'Intensa', 'Tranquilla', 'Nido/nonni', 'Dentizione', 'Malattia', 'Altro'),
}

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


def build_custom_questions(raw_text, participant_id, group='Domande scritte per questo diario'):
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
        'id': f'custom_{participant_id}_{hashlib.sha256(((group if group != "Domande scritte per questo diario" else "") + label.casefold()).encode("utf-8")).hexdigest()[:12]}',
        'group': group,
        'label': label,
        'type': 'text',
        'max_length': 1000,
    } for label in labels)


def build_creation_questions(form, participant_id):
    """Store section prompts and choice options in the existing child config JSON."""
    questions = list(build_section_custom_questions(
        form, participant_id, legacy_group='Domande specifiche del percorso',
    ))
    selected = set(form.getlist('self_assessment_question_ids'))
    for question in SELF_ASSESSMENT_QUESTIONS:
        if question['id'] not in selected or question['type'] != 'choice':
            continue
        question_id = question['id']
        available_options = CREATION_CHOICE_OPTIONS.get(question_id, question['options'])
        chosen = (form.getlist(f'choice_option_{question_id}')
                  if form.get(f'choice_config_{question_id}') == '1'
                  else list(available_options))
        extra = [line.strip() for line in form.get(f'choice_extra_{question_id}', '').splitlines() if line.strip()]
        if any(option not in (*question['options'], *available_options) for option in chosen):
            raise ValueError('Controlla le risposte selezionate per il diario.')
        options = list(dict.fromkeys(chosen + extra))
        if not options or len(options) > 20 or any(len(option) > 100 for option in options):
            raise ValueError(f'La domanda «{question["label"]}» richiede da 1 a 20 risposte, massimo 100 caratteri ciascuna.')
        if len({option.casefold() for option in options}) != len(options):
            raise ValueError(f'Rimuovi le risposte duplicate per «{question["label"]}».')
        questions.append({
            'id': question_id, 'group': question['group'], 'label': question['label'],
            'type': 'multi_choice', 'options': options,
        })
    return tuple(questions)


def build_section_custom_questions(form, participant_id, *, legacy_group='Domande scritte per questo diario'):
    questions = list(build_custom_questions(
        form.get('custom_question_text', ''), participant_id, legacy_group,
    ))
    for key, group in DIARY_QUESTION_SECTIONS:
        questions.extend(build_custom_questions(form.get(f'custom_{key}', ''), participant_id, group))
    if len(questions) > 60:
        raise ValueError('Puoi aggiungere al massimo 60 domande aperte, 10 per sezione.')
    return tuple(questions)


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
        if (isinstance(question_id, str) and question_id in QUESTION_BY_ID
                and QUESTION_BY_ID[question_id]['type'] == 'choice'
                and question.get('type') == 'multi_choice'
                and isinstance(question.get('options'), list)
                and 0 < len(question['options']) <= 20
                and all(isinstance(option, str) and 0 < len(option) <= 100 for option in question['options'])):
            valid.append({
                'id': question_id, 'group': QUESTION_BY_ID[question_id]['group'],
                'label': QUESTION_BY_ID[question_id]['label'],
                'type': 'multi_choice', 'options': tuple(question['options']),
            })
        elif (isinstance(question_id, str) and question_id.startswith('custom_')
                and isinstance(label, str) and label.strip()):
            valid.append({
                'id': question_id, 'group': question.get('group') if question.get('group') in SECTION_BY_KEY.values() else 'Domande scritte per questo diario',
                'label': label.strip()[:200], 'type': 'text', 'max_length': 1000,
            })
    return tuple(valid)


def selected_choice_values(raw_value):
    """Accept current multiple answers and legacy single-choice values."""
    if not isinstance(raw_value, str) or not raw_value:
        return ()
    try:
        values = json.loads(raw_value)
    except ValueError:
        return (raw_value,)
    return tuple(value for value in values if isinstance(value, str)) if isinstance(values, list) else (raw_value,)


def display_assessment_answer(raw_value):
    values = selected_choice_values(raw_value)
    return ' · '.join(values) if values else raw_value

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
