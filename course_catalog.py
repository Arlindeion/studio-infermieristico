"""Full-site course offers effective 28 November 2026. Monetary values are cents."""
RECOVERY_VERSION = '2026-12-16-recovery'
VERSION = '2026-11-28'
UPDATED_LABEL = '28 novembre 2026'
WEANING_VERSION = '2026-12-13'
WEANING_UPDATED_LABEL = '13 dicembre 2026'
NAMES = {
    'disostruzione-pediatrica': 'Disostruzione pediatrica e tagli sicuri',
    'bls-d': 'BLS-D',
    'svezzamento': 'Laboratorio di svezzamento',
    'baby-first-aid': 'Baby First Aid',
    'incontro-sonno': 'Incontro sul sonno infantile',
}
CAPACITY = {'disostruzione-pediatrica': 20, 'bls-d': 6, 'svezzamento': 8, 'baby-first-aid': 20, 'incontro-sonno': 6}
NOTICE = 'Per un corso di lunedì, avvisa entro le 18:00 del venerdì precedente. Negli altri giorni avvisa almeno 24 ore prima. Se la scadenza cade in un festivo, avvisa entro le 18:00 dell’ultimo giorno lavorativo precedente.'
RECOVERY = 'Con il preavviso richiesto, l’acconto vale per l’edizione immediatamente successiva proposta dallo Studio. Se rinunci alla data di recupero o non partecipi, perdi l’acconto. Fuori termine o in caso di mancata presentazione perdi l’acconto. Il saldo della data a cui rinunci o non partecipi non è più dovuto; se recuperi, il saldo previsto si versa il giorno della nuova edizione.'
WEANING_PRICE_TEXT = 'Un adulto e un bambino: 25 €, acconto 12 €. Due adulti e un bambino: 35 €, acconto 17 €. Un adulto e due bambini: 40 €, acconto 20 €. Due adulti e due bambini: 50 €, acconto 25 €. Il saldo si versa in presenza.'
PRICES = {
    'disostruzione-pediatrica': 'Una persona paga 34 €, con 17 € di acconto e 17 € di saldo. Due persone insieme pagano 60 €, con 30 € di acconto e 30 € di saldo.',
    'bls-d': 'Ogni partecipante paga 65 €, con 30 € di acconto e 35 € di saldo. Una prenotazione di gruppo richiede i dati di tutti e un unico pagamento degli acconti.',
    'svezzamento': WEANING_PRICE_TEXT + ' Massimo otto bambini; gli adulti non consumano posti.',
    'baby-first-aid': 'Ogni adulto paga 20 €, con 10 € di acconto e 10 € di saldo. Per più adulti gli acconti si versano insieme.',
    'incontro-sonno': 'Una persona paga 20 €, con 10 € di acconto e 10 € di saldo. Una coppia paga 35 €, con 15 € di acconto e 20 € di saldo. Ogni prenotazione corrisponde a un questionario.',
}
CAPACITY_TEXT = {
    'disostruzione-pediatrica': 'Con 18 persone già prenotate il corso è ancora aperto. L’ultima prenotazione singola o di coppia porta il totale a 19 o 20 persone e chiude le iscrizioni online.',
    'bls-d': 'Massimo sei partecipanti per le iscrizioni online. Ogni adulto occupa un posto e compila i propri dati per il modulo Academy.',
    'svezzamento': 'Massimo otto bambini per edizione, anche per gli inserimenti dello studio. Gli adulti non consumano posti. Una famiglia con due bambini occupa due posti.',
    'baby-first-aid': 'Massimo venti adulti per le iscrizioni online. Ogni adulto occupa un posto, anche nelle prenotazioni di gruppo.',
    'incontro-sonno': 'Massimo sei prenotazioni, ciascuna con un questionario. Una persona o una coppia occupano un solo posto.',
}
POLICIES = {
    'disostruzione-pediatrica': (NOTICE, RECOVERY, 'Se una persona della coppia rinuncia in tempo, la prenotazione si divide in due quote singole. Ciascuno conserva 15 € di acconto e salda 19 € nel giorno in cui partecipa. Se la rinuncia è fuori termine o la persona è assente, chi partecipa salda 15 € e chi manca perde i propri 15 € di acconto.'),
    'bls-d': (NOTICE, RECOVERY, 'Il recupero riguarda individualmente il partecipante che rinuncia.'),
    'svezzamento': ('Per un laboratorio di lunedì avvisa entro sabato alle 12:00. Negli altri giorni avvisa almeno 48 ore prima dell’inizio.', RECOVERY,
        'Se diminuiscono gli adulti o i bambini, si ricalcolano quota e acconto della famiglia rimasta. L’eccedenza di acconto già versata diventa credito per l’edizione immediatamente successiva con il preavviso richiesto; fuori termine o in caso di mancata presentazione si perde. La rinuncia completa segue le condizioni di recupero, senza rimborsi automatici per le riduzioni.'),
    'baby-first-aid': ('Per un corso di lunedì avvisa entro venerdì alle 18:00. Negli altri giorni avvisa almeno 48 ore prima dell’inizio.', 'Con il preavviso richiesto, lo Studio rimborsa 10 € per ogni adulto che rinuncia. Le altre iscrizioni restano confermate. Fuori termine o in caso di mancata presentazione si perde l’acconto. Il saldo della persona che rinuncia o non si presenta non è più dovuto.'),
    'incontro-sonno': (NOTICE, 'La scadenza del questionario è comunicata per ciascuna edizione. Il termine proposto è tre giorni prima alle 18:00, modificabile da Selene. Per un incontro di sabato il termine proposto è mercoledì alle 18:00. Se lo restituisci entro la scadenza, Selene inizia a lavorare sulle risposte. Da quel momento, se rinunci, perdi l’acconto anche quando avvisi in tempo. Se il questionario manca o arriva tardi, il posto resta confermato e le tue domande non saranno trattate in quella edizione. In questo caso si applica la seguente regola di recupero.', RECOVERY),
}


def edition_key(edition):
    return 'svezzamento' if getattr(edition, 'weaning', False) else getattr(edition, 'tipo', None)


def uses_catalog_fees(details):
    version = details.get('condizioni_corso_versione')
    return version in (RECOVERY_VERSION, VERSION, '2026-12-12', WEANING_VERSION) or (version is None and bool(details.get('offer_quote')))


def catalog_quote(kind, people=1, *, children=1):
    if kind not in PRICES or type(people) is not int or not 1 <= people <= CAPACITY[kind]:
        return None
    if kind in ('disostruzione-pediatrica', 'svezzamento', 'incontro-sonno') and people > 2:
        return None
    if kind == 'bls-d':
        total, due = 6500 * people, 3000 * people
    elif kind == 'baby-first-aid':
        total, due = 2000 * people, 1000 * people
    elif kind == 'svezzamento':
        if type(children) is not int or children not in (1, 2):
            return None
        total, due = {(1, 1): (2500, 1200), (2, 1): (3500, 1700),
                      (1, 2): (4000, 2000), (2, 2): (5000, 2500)}[people, children]
    elif kind == 'incontro-sonno':
        total, due = (2000, 1000) if people == 1 else (3500, 1500)
    else:
        total, due = (3400, 1700) if people == 1 else (6000, 3000)
    return dict(total_cents=total, due_cents=due, balance_cents=total-due,
                due_percent=50 if due*2 == total else None)


def terms_document(kind):
    slug = {'disostruzione-pediatrica': 'disostruzione', 'bls-d': 'blsd'}.get(kind, kind)
    return dict(key=kind, slug=slug, title='Condizioni di iscrizione · ' + NAMES[kind],
                version=RECOVERY_VERSION if kind != 'baby-first-aid' else VERSION,
                updated_label='16 dicembre 2026' if kind != 'baby-first-aid' else UPDATED_LABEL, sections=(
                    ('Quota e conferma', (PRICES[kind], CAPACITY_TEXT[kind], 'Il posto è confermato dopo la verifica del pagamento Nexi. Il saldo si versa il giorno del corso.')),
                    ('Rinuncia e recupero', POLICIES[kind] + (() if kind == 'baby-first-aid' else ('Per la rinuncia completa avente diritto al recupero, lo Studio invia la conferma della disdetta e propone l’iscrizione all’edizione immediatamente successiva con un invito personale. La disdetta non produce una nuova iscrizione automatica. L’invito permette di confermare la stessa composizione e gli importi originari, senza un nuovo pagamento Nexi. Il posto è riservato per sette giorni dal primo invio riuscito dell’invito. Trascorso tale termine, la riserva decade. Il recupero dell’acconto rimane possibile esclusivamente nell’edizione proposta e nei limiti dei posti ancora disponibili. Il link non garantisce la disponibilità oltre la scadenza; se il corso risulta pieno, l’acconto non è trasferibile a ulteriori edizioni. È ammesso un solo recupero: una seconda disdetta comporta la perdita definitiva dell’acconto anche con preavviso rispettato.',))),
                    ('Contatti e annullamento dello Studio', ('Comunica la rinuncia a info@scstudioinfermieristico.it o al 380 631 7175. Se lo Studio annulla l’edizione, o propone una nuova sede o data che non accetti, hai diritto al rimborso integrale dell’acconto. Restano salvi i diritti inderogabili del consumatore.',)),
                ))
