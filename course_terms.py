"""Versioned course terms shared by the public page and confirmation email."""

import blsd_terms
import workshop_terms
import choking_course_terms

ACTIVITY_TERMS = {
    'bls-d': ('blsd', blsd_terms),
    'laboratorio-infanzia': ('laboratori', workshop_terms),
    'disostruzione-pediatrica': ('disostruzione', choking_course_terms),
}

COURSE_TERMS_VERSION = '2026-11-19'
COURSE_TERMS_UPDATED_LABEL = '19 novembre 2026'
COURSE_PHOTO_CONSENT_TEXT = (
    'Mi iscrivo come partecipante principale e sono maggiorenne. Autorizzo lo Studio '
    'a fotografarmi durante le esercitazioni per documentarle a uso didattico interno. '
    'Il mio consenso riguarda solo me e non autorizza la pubblicazione delle foto.'
)
LAB_UPDATES_CONSENT_TEXT = (
    'Vorrei ricevere via email o WhatsApp le proposte dello Studio per i prossimi laboratori. '
    'Acconsento all’uso dei miei recapiti e, se la indico, dell’età del bambino per scegliere '
    'le proposte adatte. Posso revocare il consenso in qualsiasi momento.'
)
COURSE_TERMS_SECTIONS = (
    ('1. Iscrizione e conferma', (
        'Per il corso di disostruzione pediatrica e tagli sicuri con pagamento online, il modulo è seguito dal versamento su Nexi di un acconto pari al 50% della quota. Il posto è confermato automaticamente solo dopo la verifica del pagamento; viene inviata una email con i dettagli dell’iscrizione.',
        'Un pagamento non completato o soltanto autorizzato non conferma il posto. Le richieste di ricontatto e la lista d’attesa non richiedono pagamenti e non confermano un’iscrizione.',
        'Per corsi e laboratori con pagamento online, il modulo indica la quota totale, l’importo da versare su Nexi e l’eventuale saldo in presenza. Il posto è confermato dopo il pagamento verificato. Per open day gratuiti e richieste gestite senza pagamento online, l’invio del modulo è una richiesta: il posto viene confermato dallo studio con una successiva comunicazione.',
    )),
    ('2. Quota, acconto e saldo', (
        'Disostruzione pediatrica e tagli sicuri: singolo 34 €, di cui 17 € di acconto online e 17 € di saldo; coppia 60 € complessivi per due persone, di cui 30 € di acconto online e 30 € di saldo. Il saldo del restante 50% si versa in presenza il giorno del corso.',
        'Prima del pagamento sono indicati quota totale, acconto dovuto e saldo residuo. L’acconto è parte del prezzo del corso, non un costo aggiuntivo né una caparra confirmatoria.',
        'Per gli altri corsi e laboratori la quota e la parte da pagare online sono indicate per l’edizione scelta prima dell’acquisto; in assenza di tali informazioni il pagamento non è disponibile. Non sono previste rateizzazioni tramite il sito. L’ambiente Nexi di prova usa operazioni simulate, senza addebiti reali.',
    )),
    ('3. Rinuncia e comunicazioni', (
        'La rinuncia o richiesta di spostamento deve essere comunicata allo studio, tramite email a info@scstudioinfermieristico.it oppure telefono o WhatsApp al 380 631 7175, indicando nominativo e data prenotata.',
        'Si applica lo stesso preavviso della consulenza sonno: per un corso previsto il lunedì, entro le ore 18 del venerdì precedente; per gli altri giorni, almeno 24 ore prima dell’inizio. Se la scadenza cade in un giorno festivo, entro le ore 18 dell’ultimo giorno lavorativo precedente. Tutti gli orari sono riferiti al fuso italiano. In caso di rinuncia comunicata entro questi termini, non si applica la trattenuta per mancata presentazione: l’acconto eventualmente versato viene rimborsato, salvo che il partecipante scelga di trasferirlo a un’altra data concordata con lo studio. Non è dovuto il saldo.',
        'Per le iscrizioni senza anticipo la rinuncia non comporta costi. Restano salvi i diritti inderogabili del consumatore, compreso il diritto di recesso quando applicabile: queste condizioni non li escludono né li limitano.',
    )),
    ('4. Mancata presentazione senza avviso', (
        'Se il partecipante non si presenta e non comunica la rinuncia entro i termini del punto 3 per il corso di disostruzione, perde l’acconto già versato, pari al 50% della quota totale: 17 € per il singolo o 30 € per la coppia. Non viene richiesto il restante 50%.',
        'Se nessuno dei due partecipanti della coppia si presenta senza il preavviso richiesto, si perde l’acconto complessivo di 30 €. Se partecipa una sola persona, viene meno lo sconto coppia di 30 € a persona: si applica la quota singola di 34 €. L’acconto di 30 € già versato viene interamente detratto e il saldo da pagare in presenza è di 4 €. Non si applica un’ulteriore trattenuta per l’altra persona assente.',
        'La trattenuta riguarda soltanto l’acconto relativo a questa iscrizione e non autorizza ulteriori addebiti automatici. Restano salvi i diritti inderogabili previsti dalla legge. Per gli altri corsi con pagamento interamente in presenza non sono previste penali per mancata presentazione.',
    )),
    ('5. Spostamento a un’altra data', (
        'Entro i termini di preavviso del punto 3 il partecipante può chiedere di trasferire l’iscrizione a un’altra edizione. Lo spostamento richiede la disponibilità di posti e la conferma dello studio; se concordato, l’acconto segue la nuova iscrizione senza un secondo pagamento.',
        'Una semplice richiesta di spostamento non prenota automaticamente la nuova data. Se non si concorda un’alternativa e la rinuncia è stata comunicata entro i termini di preavviso, si applica il rimborso previsto al punto 3.',
    )),
    ('6. Modifica o annullamento da parte dello studio', (
        'Lo studio comunica eventuali modifiche di data, orario o sede, riprogrammazioni e annullamenti ai recapiti indicati nell’iscrizione.',
        'Se lo studio annulla il corso, oppure la nuova data o sede proposta non viene accettata, l’acconto è rimborsato integralmente e il saldo non è dovuto. Il trasferimento dell’acconto a una nuova data avviene soltanto con l’accordo del partecipante.',
    )),
    ('7. Condizioni specifiche e contatti', (
        'Il modulo di disostruzione pediatrica richiede una sola accettazione delle condizioni, incluse le modalità di pagamento e le regole di rinuncia. Non richiede una dichiarazione sullo stato di salute né dati dei bambini per iscriversi. L’eventuale età del bambino può essere indicata facoltativamente, con un consenso distinto, per ricevere proposte di futuri laboratori. Durante le esercitazioni si seguono le indicazioni della docente per la sicurezza dell’attività.',
        'Le dichiarazioni richieste nel modulo fanno parte delle condizioni del corso: natura informativa e pratica, requisiti per svolgere le esercitazioni in sicurezza ed eventuale rilascio o mancato rilascio di certificazioni.',
        'S.C. Studio Infermieristico — Via C. D’Agnese 43, 65015 Montesilvano (PE). Email: info@scstudioinfermieristico.it. Telefono e WhatsApp: 380 631 7175.',
    )),
)


def course_terms_document(course_type=None):
    activity = ACTIVITY_TERMS.get(course_type)
    if activity:
        slug, terms = activity
        return {'key': course_type, 'slug': slug, 'title': terms.TERMS_TITLE,
                'version': terms.TERMS_VERSION, 'updated_label': terms.TERMS_UPDATED_LABEL,
                'sections': terms.TERMS_SECTIONS}
    return {'key': 'general', 'slug': None, 'title': 'Condizioni di iscrizione ai corsi',
            'version': COURSE_TERMS_VERSION, 'updated_label': COURSE_TERMS_UPDATED_LABEL,
            'sections': COURSE_TERMS_SECTIONS}


def course_terms_text(course_type=None):
    document = course_terms_document(course_type)
    sections = [f'{document["title"]} — versione {document["version"]}']
    sections.extend(title + '\n' + '\n'.join(paragraphs) for title, paragraphs in document['sections'])
    return '\n\n'.join(sections)
