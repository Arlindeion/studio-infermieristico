"""Versioned public terms for the infant sleep consultation workflow."""
import json
import re
from copy import deepcopy
from pathlib import Path

SLEEP_TERMS_VERSION = '2026-12-22'
SLEEP_TERMS_UPDATED_LABEL = '22 dicembre 2026'
SLEEP_START_OPTIONS = {
    'early': 'Richiedo l’avvio prima della scadenza dei 14 giorni',
    'wait': 'Attendo la scadenza dei 14 giorni',
}
SLEEP_START_DECLARATION = (
    'Richiedo espressamente che la prestazione inizi prima della scadenza dei 14 giorni. '
    'Sono informato che, in caso di recesso dopo l’inizio, sarà dovuto un importo proporzionato '
    'alle prestazioni effettivamente fornite. Accetto che perderò il diritto di recesso '
    'quando il servizio sarà stato interamente eseguito.'
)
ARCHIVE_DIR = Path(__file__).resolve().parent / 'legal' / 'sleep-terms'


SLEEP_TERMS_SECTIONS = [
    {
        'title': '1. Natura e finalità della consulenza',
        'paragraphs': [
            'La consulenza sonno è un servizio personalizzato di ascolto, analisi, educazione e accompagnamento della famiglia nella gestione del sonno del bambino.',
            'Il percorso viene costruito sulla base delle informazioni fornite dalla famiglia, delle abitudini del bambino, delle esigenze familiari e degli obiettivi concordati.',
            'La consulenza non comporta la garanzia di uno specifico risultato, poiché l’andamento del sonno può dipendere da numerosi fattori individuali, familiari, ambientali e di salute.',
            'Qualora dalle informazioni raccolte emergano aspetti che richiedano una valutazione sanitaria o specialistica diversa da quella prevista dal servizio, potrà essere suggerito alla famiglia di rivolgersi al professionista competente.',
        ],
    },
    {
        'title': '2. Call iniziale, proposta e perfezionamento del servizio',
        'paragraphs': [
            'La richiesta effettuata attraverso il sito consente di prenotare una call preliminare gratuita, finalizzata a conoscere le esigenze della famiglia e a individuare la tipologia di consulenza più adatta.',
            'Al termine della call S.C. Studio Infermieristico può proporre la <strong>Consulenza mirata</strong> oppure il <strong>Percorso sonno di 60 giorni</strong>. Quando viene proposto il percorso, l’utente sceglie prima del pagamento tra <strong>Percorso sonno personalizzato</strong> e <strong>Percorso sonno con affiancamento</strong>.',
            'La prenotazione della consulenza o del percorso si considera perfezionata quando S.C. Studio Infermieristico ha formulato la proposta e il pagamento risulta confermato.',
            'La proposta privata resta valida per sette giorni. S.C. Studio Infermieristico può revocarla o sostituirla prima del pagamento; una nuova proposta richiede una nuova accettazione delle condizioni.',
        ],
    },
    {
        'key': 'payment',
        'title': '3. Formule, prezzi e modalità di pagamento',
        'paragraphs': [
            'I prezzi complessivi applicati sono quelli mostrati nella proposta privata al momento dell’acquisto:',
        ],
        'items': [
            '<strong>Consulenza mirata: 75 €</strong>;',
            '<strong>Percorso sonno personalizzato: 200 €</strong>;',
            '<strong>Percorso sonno con affiancamento: 320 €</strong>, di cui 200 € per il percorso e 120 € per il supporto WhatsApp.',
        ],
        'paragraphs_after': [
            'Per la Consulenza mirata da 75 € è previsto solo Nexi. Per il Percorso sonno personalizzato da 200 € e il Percorso sonno con affiancamento da 320 € sono previsti Nexi oppure PayPal, quando disponibile nel collegamento privato di pagamento. La conferma del servizio e l’invio del questionario seguono la verifica del pagamento.',
            'Per i percorsi da 200 € e 320 €, l’eventuale pagamento a rate è offerto da PayPal ed è soggetto alla disponibilità del servizio e all’approvazione di PayPal. Lo Studio non offre pagamenti per fasi concordate. Se il pagamento non viene completato o risulta soltanto autorizzato, il servizio resta in attesa di conferma.',
        ],
    },
    {
        'title': '4. Questionario e inizio dell’esecuzione del servizio',
        'paragraphs': [
            'Dopo la conferma del pagamento l’utente riceve immediatamente il collegamento personale al questionario, indipendentemente dalla scelta relativa all’avvio anticipato.',
            'L’attività professionale personalizzata può avere inizio con la ricezione del questionario compilato, ma soltanto nel rispetto della scelta espressa dall’utente sul periodo di recesso.',
            'Da quel momento possono iniziare la lettura e l’analisi delle informazioni fornite, la valutazione delle abitudini e delle difficoltà riportate, la preparazione del diario del sonno, la predisposizione di materiale e indicazioni personalizzate e le ulteriori attività previste dalla formula acquistata.',
            'Tali attività costituiscono parte integrante del servizio e rappresentano lavoro professionale già eseguito anche quando una call non si sia ancora svolta.',
        ],
    },
    {
        'title': '5. Avvio del servizio durante il periodo di recesso',
        'paragraphs': [
            'L’utente dispone di quattordici giorni dalla conclusione del contratto, coincidente con la conferma del pagamento, per esercitare il diritto di recesso senza dover indicare una motivazione.',
            'Prima del pagamento l’utente accetta le presenti condizioni. Al momento dell’invio del questionario, se il periodo di recesso non è ancora trascorso, sceglie tra «Richiedo l’avvio prima della scadenza dei 14 giorni» e «Attendo la scadenza dei 14 giorni». Nessuna opzione è preselezionata. La scelta è distinta dalle dichiarazioni privacy e registrata automaticamente insieme alla dichiarazione applicabile e alla data di invio.',
            '<strong>Se la richiesta facoltativa non viene selezionata, l’analisi del questionario e il lavoro professionale non iniziano prima che siano trascorsi quattordici giorni dalla conferma del pagamento.</strong>',
            'Se l’utente non richiede l’avvio anticipato e recede prima della scadenza dei quattordici giorni, riceve il rimborso integrale. Se richiede l’avvio anticipato, il lavoro può iniziare alla ricezione del questionario e, in caso di recesso successivo, può essere trattenuto esclusivamente il valore delle attività già eseguite.',
            'La richiesta di avvio anticipato comprende la presa d’atto dell’importo proporzionato eventualmente dovuto per le prestazioni già fornite e l’accettazione della perdita del diritto di recesso soltanto dopo la completa esecuzione del servizio. Il solo invio del questionario o del diario non equivale alla completa esecuzione di un percorso che comprende ulteriori call o supporto WhatsApp.',
            'Se i quattordici giorni sono già trascorsi, il modulo informa l’utente che il lavoro può iniziare con l’invio del questionario, senza richiedere un’autorizzazione anticipata non più necessaria.',
            'Il recesso può essere comunicato tramite la pagina «Recesso dal contratto» collegata dalle presenti condizioni oppure mediante dichiarazione esplicita a info@scstudioinfermieristico.it. Il modulo tipo di recesso è disponibile nella stessa pagina ed è facoltativo. La funzione online invia una ricevuta con data, ora e contenuto della dichiarazione.',
            'L’eventuale rimborso dovuto per il recesso è effettuato senza indebito ritardo e comunque entro quattordici giorni dalla comunicazione, utilizzando il mezzo di pagamento originario salvo diverso accordo espresso senza costi per l’utente. In caso di pagamento PayPal, il rimborso è riferito alla transazione originaria e il piano rateale è gestito da PayPal.',
        ],
    },
    {
        'title': '6. Consulenza mirata: spostamento e mancata presentazione',
        'paragraphs': [
            'Per una consulenza prevista il lunedì, lo spostamento senza costi deve essere richiesto entro le ore 18 del venerdì precedente. Per una consulenza prevista dal martedì al sabato, lo spostamento senza costi deve essere richiesto con almeno 24 ore di preavviso. Se la scadenza cade in un giorno festivo, la comunicazione deve arrivare entro le ore 18 dell’ultimo giorno lavorativo precedente.',
            'È consentito un solo spostamento. Una richiesta tardiva comporta un costo di riprogrammazione pari al 50% del prezzo della consulenza mirata; un ulteriore spostamento comporta la perdita della quota, salvo indisponibilità di S.C. Studio Infermieristico.',
            'In caso di mancata presentazione senza preventiva comunicazione, la quota versata non viene rimborsata. Il materiale personalizzato già predisposto viene comunque inviato tramite email e un eventuale nuovo appuntamento deve essere acquistato separatamente.',
        ],
    },
    {
        'title': '7. Annullamento o spostamento da parte dello Studio',
        'paragraphs': [
            'Qualora S.C. Studio Infermieristico sia impossibilitato a svolgere una consulenza nella data concordata, viene proposta una nuova data senza costi aggiuntivi.',
            'Se non è possibile individuare una nuova data compatibile con le esigenze dell’utente, viene rimborsata integralmente la parte del servizio non ancora eseguita.',
        ],
    },
    {
        'title': '8. Durata del percorso di 60 giorni',
        'paragraphs': [
            'Il Percorso sonno personalizzato e il Percorso sonno con affiancamento comprendono tre call e le attività indicate nella relativa offerta. Il secondo comprende inoltre il supporto WhatsApp per 60 giorni.',
            'La terza call deve essere effettuata entro e non oltre <strong>75 giorni dalla data di invio del questionario compilato</strong>. Il tempo impiegato dall’utente per compilare il questionario prima dell’invio non è imputabile a S.C. Studio Infermieristico.',
            'Decorso tale termine, qualora una o più call non siano state effettuate per cause non imputabili a S.C. Studio Infermieristico, il percorso si considera concluso. Le eventuali call richieste successivamente sono nuove consulenze mirate e sono soggette alle condizioni e alle tariffe applicabili in quel momento.',
        ],
    },
    {
        'title': '9. Interruzione anticipata del percorso personalizzato',
        'paragraphs': [
            'Quando ricorrono i presupposti per il rimborso della parte non ancora eseguita del Percorso sonno personalizzato da 200 €, si applicano i seguenti importi:',
            'Il recesso esercitato nei termini di legge è distinto dall’interruzione volontaria successiva e dai rimedi per prestazioni mancanti o non correttamente erogate dallo Studio. Per il recesso legale prevalgono le disposizioni inderogabili e il criterio dell’importo proporzionato alle prestazioni effettivamente fornite; le tabelle non escludono né limitano tali diritti.',
        ],
        'items': [
            'prima dell’inizio del lavoro professionale: <strong>rimborso di 200 €</strong>;',
            'diario del sonno elaborato ma prima call non ancora svolta: <strong>rimborso di 150 €</strong>; lo Studio trattiene 50 € per il lavoro già svolto sul diario;',
            'prima call svolta e diario consegnato: <strong>rimborso di 100 €</strong>;',
            'prima e seconda call svolte e diario consegnato: <strong>rimborso di 50 €</strong>;',
            'terza call svolta: <strong>nessun rimborso</strong>.',
        ],
        'paragraphs_after': [
            'Le attività considerate sono quelle effettivamente svolte e registrate nella pratica al momento della richiesta di interruzione.',
            'Quando la famiglia invia il questionario e l’avvio del lavoro è consentito, inizia la lavorazione del diario. La quota contrattuale attribuita a tale attività è di 50 €, con rimborso residuo di 150 € prima della prima call, ferme le disposizioni inderogabili sul recesso e sulle prestazioni effettivamente fornite. Se è stata scelta l’attesa dei quattordici giorni, il solo invio del questionario non autorizza il lavoro anticipato né la trattenuta della quota prima dell’avvio.',
        ],
    },
    {
        'title': '10. Rimborso del supporto WhatsApp',
        'paragraphs': [
            'Nel Percorso sonno con affiancamento, al supporto WhatsApp è attribuito un valore complessivo di 120 €. Il periodo decorre dalla data di attivazione comunicata all’utente.',
            'Quando ricorrono i presupposti per un rimborso, alla parte residua del percorso si aggiunge il seguente rimborso del supporto WhatsApp:',
        ],
        'items': [
            'supporto non ancora attivato: <strong>120 €</strong>;',
            'dal giorno 1 al giorno 15: <strong>90 €</strong>;',
            'dal giorno 16 al giorno 30: <strong>60 €</strong>;',
            'dal giorno 31 al giorno 45: <strong>30 €</strong>;',
            'dal giorno 46 al giorno 60: <strong>nessun rimborso</strong>.',
        ],
        'paragraphs_after': [
            'Il rimborso complessivo della formula con affiancamento è dato dalla somma della parte rimborsabile del percorso personalizzato e della parte rimborsabile del supporto WhatsApp.',
        ],
    },
    {
        'title': '11. Supporto WhatsApp',
        'paragraphs': [
            'Il supporto WhatsApp è incluso esclusivamente nel Percorso sonno con affiancamento, dura 60 giorni dalla sua attivazione ed è destinato al confronto sull’applicazione del percorso, agli aggiornamenti sull’andamento del sonno e ai chiarimenti coerenti con l’oggetto della consulenza.',
            'È disponibile dal lunedì al venerdì, con un massimo di tre confronti raggruppati a settimana e risposta entro il giorno lavorativo successivo.',
            'Il supporto WhatsApp non costituisce un servizio di emergenza e non sostituisce l’assistenza medica, pediatrica o i servizi di emergenza e urgenza quando necessari.',
        ],
    },
    {
        'title': '12. Informazioni fornite dalla famiglia',
        'paragraphs': [
            'La consulenza viene elaborata sulla base delle informazioni comunicate dalla famiglia. L’utente si impegna a fornire informazioni il più possibile complete, corrette e aggiornate e a comunicare eventuali elementi rilevanti che possano incidere sulla valutazione del sonno del bambino.',
            'Quando vengono fornite informazioni relative a un minore, il richiedente dichiara di essere genitore con responsabilità genitoriale o tutore legale e di essere legittimato a fornire tali dati e ad agire nell’interesse del bambino. In caso di responsabilità condivisa dichiara di avere informato e ottenuto il consenso dell’altro genitore; in caso di responsabilità esclusiva dichiara l’esistenza del relativo provvedimento.',
        ],
    },
    {
        'title': '13. Collaborazione e risultati del percorso',
        'paragraphs': [
            'La consulenza richiede la collaborazione della famiglia e l’applicazione delle indicazioni concordate secondo modalità compatibili con le esigenze del bambino e del nucleo familiare.',
            'S.C. Studio Infermieristico si impegna a fornire il servizio con professionalità e sulla base delle informazioni disponibili, ma non garantisce il raggiungimento di uno specifico risultato entro un determinato periodo di tempo.',
            'Eventuali cambiamenti del sonno possono essere influenzati da sviluppo, salute, alimentazione, ambiente, routine, eventi familiari e altri fattori non interamente prevedibili o controllabili.',
        ],
    },
    {
        'title': '14. Trattamento dei dati personali',
        'paragraphs': [
            'I dati personali e, quando necessari per la prestazione, i dati relativi alla salute comunicati nell’ambito della consulenza vengono trattati secondo quanto indicato nella Privacy Policy di S.C. Studio Infermieristico e nelle informative e dichiarazioni di consenso applicabili.',
            'L’accettazione delle presenti condizioni è distinta dalle dichiarazioni o dai consensi richiesti in materia di protezione dei dati personali.',
        ],
    },
    {
        'title': '15. Comunicazioni e conferma del contratto',
        'paragraphs': [
            'Le comunicazioni relative alla prenotazione, allo spostamento, alla cancellazione, all’esecuzione del percorso o a un eventuale rimborso vengono effettuate utilizzando i recapiti forniti dall’utente.',
            'Dopo la conferma del pagamento, l’utente riceve via email il riepilogo della formula acquistata, del prezzo, del metodo di pagamento e della versione delle condizioni accettata, insieme alla copia delle condizioni e al collegamento personale al questionario. La scelta sull’avvio viene registrata nel questionario e conservata nella pratica. Dopo l’invio del questionario, lo Studio invia per email un riepilogo con data, ora e testo della dichiarazione registrata.',
            'L’utente è responsabile della correttezza e dell’aggiornamento dei recapiti forniti.',
        ],
    },
    {
        'title': '16. Accettazione delle condizioni',
        'paragraphs': [
            'Prima di procedere al pagamento, l’utente deve dichiarare di avere letto e accettato le presenti Condizioni della consulenza sonno.',
            'La richiesta di avvio prima dei quattordici giorni è facoltativa ed espressa tramite l’opzione dedicata nel questionario; è sempre disponibile l’alternativa di attendere. Le opzioni non sono preselezionate e restano separate dalla privacy.',
            'Formula acquistata, prezzo, metodo di pagamento, versione delle condizioni e istante dell’accettazione sono conservati in una copia contrattuale non sovrascritta dalle modifiche successive. La scelta sull’avvio e il testo della dichiarazione sono registrati separatamente al momento dell’invio del questionario. Le copie delle versioni già accettate restano riferite ai rispettivi acquisti.',
        ],
    },
]


def sections_for_version(version):
    """Read a frozen release; never substitute current text for an unknown version."""
    version = version or SLEEP_TERMS_VERSION
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', version):
        raise ValueError('Versione condizioni non riconosciuta.')
    try:
        document = json.loads((ARCHIVE_DIR / f'{version}.json').read_text())
    except FileNotFoundError as error:
        raise ValueError('Copia delle condizioni non disponibile per questa versione.') from error
    if document['version'] != version:
        raise ValueError('Versione archivio condizioni incoerente.')
    return deepcopy(document['sections'])


def verify_current_archive():
    document = json.loads((ARCHIVE_DIR / f'{SLEEP_TERMS_VERSION}.json').read_text())
    if (sections_for_version(SLEEP_TERMS_VERSION) != SLEEP_TERMS_SECTIONS
            or document.get('start_options') != SLEEP_START_OPTIONS
            or document.get('start_declaration') != SLEEP_START_DECLARATION):
        raise ValueError('Aggiornare versione e copia archiviata prima di accettare nuovi acquisti.')
