# Gestione amministrativa dei corsi

Progetto confermato dal committente nel grill-me del 16 dicembre 2026.

## Navigazione approvata

Un’unica voce Corsi nella sidebar, con cinque sezioni interne. Gli accessi esistenti a nuova edizione, archivio e dettagli devono continuare a funzionare.

| Sezione | Funzioni |
|---|---|
| Edizioni e prenotazioni | Date, sedi, stato, iscritti, capienza, attesa, creazione e inserimento manuale |
| Rinunce e recuperi | Preavviso deciso da Selene, rinunce complete e parziali, crediti e inviti D-159 |
| Pagamenti | Acconti verificati, saldo residuo, incassi completi, rimborsi manuali Baby First Aid |
| Open day nascita | Posti famiglia, prenotazioni, attesa, presenze, esiti e iscrizioni in attesa di calendario |
| Percorsi nascita 9+1 | Appuntamenti, sedi, destinatari di calendario e promemoria |

## Capienze

Mantenere gli standard approvati. Disostruzione rimane aperta con 18 persone e chiude dopo l’ultima prenotazione a 19 o 20. BLS-D sei persone, Baby First Aid venti adulti, Incontro sonno sei prenotazioni/questionari. L’admin può aggiungere oltre il limite con conferma esplicita dei conteggi. Svezzamento massimo otto bambini, vincolo anche amministrativo. Per l’open day Selene imposta la capienza a ogni creazione. Una prenotazione vale un posto famiglia con o senza accompagnatore.

## Open day nascita

Il modulo raccoglie nome e cognome della futura mamma, telefono, email, presenza dell’accompagnatore, nome facoltativo dell’accompagnatore e data presunta del parto. Rispettare i consensi necessari per i dati della gravidanza. Nessuna raccolta di quote.

Con posti disponibili la prenotazione è confermata automaticamente e invia una conferma email. Con capienza esaurita entra nell’attesa per quella data. Selene contatta personalmente la famiglia e poi conferma nell’admin. La conferma manuale invia la stessa comunicazione e abilita il promemoria.

Promemoria alla famiglia 24 ore prima dell’inizio. Le email contengono i contatti dello studio e un link personale per annullare la prenotazione e liberare il posto. La rinuncia autonoma deve richiedere una conferma mutativa, evitando cancellazioni provocate dai lettori automatici dei link email. Il posto liberato torna disponibile; Selene gestisce l’attesa.

Selene registra separatamente presenza (presente/assente) ed esito (iscritta al percorso/da ricontattare/non interessata).

## Percorso 9+1

L’adesione al percorso e i pagamenti avvengono fuori dal sito. Quando marca iscritta una famiglia, Selene può associarla a un percorso che ha già le date. L’email entra nei destinatari dei promemoria dei dieci incontri.

Se le date mancano, salvare l’iscrizione in attesa di calendario e inviare soltanto la conferma di adesione. Quando vengono inserite le date, proporre le famiglie in attesa e consentire la selezione. Associazione idempotente senza duplicare email. Selene sceglie Associa e invia calendario oppure Associa soltanto. Promemoria due giorni prima di ogni incontro in entrambi i casi. Nove incontri includono la libreria, il decimo è in farmacia, sedi modificabili per data.

## Saldi e assenze

Accanto al saldo residuo del singolo partecipante mostrare soltanto No show e Saldato. Nessun incasso parziale. Saldato apre il popup con Contanti, POS e Bonifico e registra esattamente il residuo. Data e autore dell’operazione devono essere tracciati.

No show indica assenza senza preavviso. Si perde l’acconto e il saldo non è più dovuto. Le rinunce comunicate si trattano nella sezione dedicata. Per Disostruzione la coppia deve consentire la gestione individuale, inclusa la regola del presente che salda 15 EUR quando l’altro manca senza preavviso. Nello svezzamento i due pulsanti riguardano la famiglia intera; le riduzioni passano dalla sezione rinunce con il ricalcolo D-151. Nell’incontro sonno preservare l’unità economica singolo/coppia e il singolo questionario.

Selene può correggere Saldato o No show con motivazione obbligatoria. Conservare operazione originale e correzione. Correggere una registrazione di incasso non esegue un rimborso presso il provider.

## Rinunce e recuperi

Elenco unico filtrabile per corso ed edizione. Selene indica se il preavviso è rispettato, senza inserire la data della disdetta. Conservare condizioni e contabilità originarie. Baby First Aid mantiene rimborso manuale per singolo adulto e stati Da rimborsare/Rimborsato. Le riduzioni dello svezzamento seguono D-151.

Per le rinunce complete applicabili implementare D-159 secondo la specifica del 13 dicembre. Inviti selezionati dall’admin, riserva sette giorni dal primo invio riuscito, link usabile dopo la scadenza solo nella stessa edizione con posti disponibili, un solo recupero, nessun nuovo pagamento Nexi. Esclusi dall’invio e date a meno di sette giorni confluiscono in Da contattare. Le vecchie iscrizioni mantengono le condizioni originarie. Correggere anche la regressione già documentata del credito parziale seguito da rinuncia totale e ulteriore recupero.

## Vincoli e verifica

Sviluppo esclusivamente su codex/sito-completo. SQLAlchemy e migrazioni additive compatibili PostgreSQL. Riutilizzare quote, fatturazione, anagrafica Pazienti 2.0 e verifica recapiti esistenti. CSRF, accesso admin, protezione dei token personali, nessun dato sensibile negli URL o log. Salvataggi principali persistenti anche dopo errori email. Ordini storici e ricevute Nexi preservati.

Collaudo con dati sintetici e integrazioni simulate, compresi gare sull’ultimo posto, doppi invii, email fallite e correzioni concorrenti. Browser a 1440/390 px, tastiera, popup, label e overflow. Nessuna scrittura Calendar reale o attivazione di pagamenti compresa nel progetto.
