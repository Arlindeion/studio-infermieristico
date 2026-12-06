"""Enrollment declarations for an edition dedicated to complementary feeding."""
WEANING_DECLARATION = (
    'Dichiaro di aver comunicato allo Studio tutte le allergie alimentari di mio figlio di cui sono a conoscenza. '
    'Mi impegno a segnalare eventuali aggiornamenti prima del laboratorio e a sorvegliare mio figlio durante gli assaggi. '
    'Sono consapevole che, anche in assenza di allergie note, può verificarsi una prima reazione allergica.'
)
WEANING_METHODS = ('Tradizionale', 'Autosvezzamento', 'Misto', 'Altro')
MANUAL_PAYMENTS = ('Acconto saldato', 'Pagamento già effettuato', 'Pagamento il giorno del corso')


def weaning_details(form, accepted_at):
    age = form.get('age_months', '').strip()
    started = form.get('weaning_started')
    allergies = form.get('known_allergies')
    method = form.get('weaning_method') if started == 'Sì' else None
    other = form.get('other_method', '').strip() if method == 'Altro' else None
    foods = form.get('allergy_foods', '').strip() if allergies == 'Sì' else None
    if not age.isascii() or not age.isdecimal() or len(age) > 3:
        raise ValueError('Indica l’età del bambino in mesi.')
    if started not in ('Sì', 'No') or (started == 'Sì' and method not in WEANING_METHODS):
        raise ValueError('Indica se lo svezzamento è iniziato e il tipo scelto.')
    if method == 'Altro' and (not other or len(other) > 120):
        raise ValueError('Specifica il tipo di svezzamento.')
    if allergies not in ('Sì', 'No') or (allergies == 'Sì' and (not foods or len(foods) > 500)):
        raise ValueError('Indica se ci sono allergie note e, in caso affermativo, a quali alimenti.')
    if form.get('weaning_declaration') != 'on' or form.get('allergy_consent') != 'on':
        raise ValueError('Conferma il consenso per i dati sulle allergie e la dichiarazione sugli assaggi.')
    return dict(age_months=int(age), started=started, method=method, other=other, allergies=allergies,
                foods=foods, declaration=WEANING_DECLARATION, accepted_at=accepted_at.isoformat(),
                allergy_consent=True)
