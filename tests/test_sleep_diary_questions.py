from sleep_diary_questions import (
    QUESTION_BY_ID,
    STANDARD_DIARY_MODELS,
    combine_question_ids,
)


def test_composite_models_use_only_fixed_questions_and_deduplicate_shared_fields():
    groups = [
        STANDARD_DIARY_MODELS['risvegli_notturni']['question_ids'],
        STANDARD_DIARY_MODELS['riduzione_poppate']['question_ids'],
    ]
    combined = combine_question_ids(*groups)

    assert len(combined) == len(set(combined))
    assert combined.count('night_feeding_notes') == 1
    assert set(combined) <= set(QUESTION_BY_ID)


def test_eight_standard_sleep_models_are_code_defined_and_valid():
    assert len(STANDARD_DIARY_MODELS) == 8
    for model in STANDARD_DIARY_MODELS.values():
        assert model['name']
        assert model['question_ids']
        assert set(model['question_ids']) <= set(QUESTION_BY_ID)
        assert isinstance(model['dependencies'], tuple)
        assert set(model['measure_ids']) <= {
            'completed_days', 'nap_count', 'average_nap_minutes',
            'night_event_count', 'average_awake_minutes',
        }
        for question_id in model['question_ids']:
            question = QUESTION_BY_ID[question_id]
            assert question['type'] in {'choice', 'text'}
            if question['type'] == 'choice':
                assert question['options']
