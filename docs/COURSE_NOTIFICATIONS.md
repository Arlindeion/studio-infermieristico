# Recupero persistente delle notifiche dei corsi

## Flussi coperti

La transazione dell’iscrizione registra le azioni prima del commit. Il primo
invio resta immediato. Dopo un arresto, il job esistente recupera le azioni
mai iniziate. Ogni destinatario ha una chiave distinta, così il fallimento di
un’email non interrompe le successive.

| Flusso | Azioni registrate |
|---|---|
| Richiesta di ricontatto, iscrizione pubblica e lista d’attesa | Avviso allo studio quando previsto dal flusso |
| Open day pubblico, iscrizione manuale, conferma amministrativa | Conferma al partecipante |
| Acconto verificato da Nexi, anche per gruppi BLS-D | Conferme nella stessa transazione del pagamento verificato |
| Cambio stato ad annullato | Comunicazione al partecipante, se prevista dallo stato precedente |
| Spostamento di iscrizione | Nuova edizione e riferimento alla precedente, rispettando la scelta di non inviare |
| Modifica organizzativa dell’edizione | Avviso solo quando l’operatore seleziona l’invio |
| Annullamento di tutta l’edizione | Una comunicazione per ciascun partecipante confermato |
| Disdetta con condizioni D-159 | Conferma della rinuncia e indicazione del recupero, se spettante |
| Completamento del recupero | Conferma della nuova iscrizione |
| Invito personale D-159 | Invio persistente e riserva dei posti secondo D-163 |
| Promemoria di corsi, incontri, open day e questionari | Preparazione persistente con scadenza e chiave per destinatario |
| Adesione dopo open day | Conferma adesione e calendario, quando richiesti nel flusso |
| Modifica incontro del percorso nascita | Avvisi individuali ai destinatari previsti, rispettando le scelte di invio |

Le liste d’attesa conservano il contatto telefonico previsto. Le conferme
prive di indirizzo non generano un tentativo di invio, mantenendo l’avviso
amministrativo dei flussi esistenti.

## Validità e recupero

La coda riusa `agenda_delivery`. Il contesto aggiuntivo contiene soltanto
riferimenti tecnici e, per spostamenti o annullamenti, dati dell’edizione.
Non memorizza il corpo dell’email, i recapiti o il token dell’invito.
L’impronta dell’iscrizione considera anche l’edizione collegata e i dati
che determinano la comunicazione. Lo stato tecnico dell’invio Nexi è escluso
perché il suo aggiornamento non rende obsolete le altre notifiche.

Prima dell’invio il worker rilegge l’iscrizione. Modifiche successive,
anonimizzazione, rimozione o archiviazione rendono obsolete le azioni in
attesa. L’annullamento può essere comunicato anche quando proprio quella
transizione ha archiviato la pratica. Gli esiti incerti restano da verificare
in amministrazione. Un rifiuto iniziale della connessione SMTP riusa i tre
nuovi tentativi con attese di 1, 5 e 15 minuti. Un timeout non viene ripetuto
automaticamente. Valgono gli altri [limiti del protocollo](AGENDA_TRANSACTIONS.md).

## Inviti al recupero e riserva

La riserva nasce con la preparazione persistente del primo invito. Il campo
`reserved_at` distingue questo momento dalla conferma effettiva dell’invio,
registrata in `sent_at`. La scadenza è sette giorni dal primo tentativo e
non cambia con i reinvii. Le riserve pregresse restano valide usando i campi
storici già presenti.

Se l’invio ha esito incerto, la riserva rimane fino alla scadenza originale.
Il pulsante di invio non ripete le azioni ancora in corso o da verificare.
Dopo aver accertato che l’email non è partita, chiudere l’avviso nel registro
con una nota prima di chiedere un nuovo invio.

Se è necessario liberare i posti prima della scadenza, selezionare la pratica
in **Inviti di recupero** e usare **Libera le riserve selezionate dopo verifica**.
L’operazione richiede autenticazione e CSRF. Ferma gli invii pendenti o da
verificare e registra l’azione nell’audit. Viene respinta mentre un invio è
in corso o dopo il completamento del recupero. Non cancella la pratica e
non effettua un rimborso. Il link già ricevuto resta subordinato ai posti
disponibili, come dopo la scadenza della riserva. Un successivo reinvio da
questa pratica liberata richiede gestione manuale fuori dal pulsante di invio.

## Promemoria e comunicazioni del percorso nascita

La successiva D-164 estende il protocollo ai promemoria e alle comunicazioni
di adesione e modifica degli incontri. Ogni preparazione riserva una chiave
deterministica per evento, destinatario e operazione. Il vincolo univoco
coordina anche due processi concorrenti. I record storici di `CourseReminder`
continuano a impedire un nuovo invio. I nuovi record indicano una preparazione
persistente. L’esito effettivo è nella coda e nel registro delle email.

| Comunicazione | Finestra di preparazione | Termine per il recupero automatico |
|---|---|---|
| Appuntamento sanitario | Finestra esistente delle prossime 24 ore e 30 minuti | Inizio appuntamento |
| Call sonno 24 ore | Entro 24 ore, con più di 2 ore residue | Due ore prima della call |
| Call sonno 2 ore | Entro le ultime 2 ore | Inizio call |
| Corso e incontro del percorso nascita | Due giorni prima, dalle 09 locali nel job ordinario | Fine di quella giornata locale |
| Open day | Ultime 24 ore effettive | Inizio open day |
| Questionario sonno | Dalla scadenza prevista, per iscrizioni precedenti alla scadenza | Inizio corso |
| Adesione e calendario del percorso nascita | Salvataggio dell’esito e scelta di invio previste dal flusso | Verifica manuale oltre un giorno |
| Aggiornamento incontro | Modifica con le scelte di notifica previste dal flusso | Verifica manuale oltre un giorno |

Le scadenze locali sono convertite in UTC per la coda. Un promemoria scaduto
viene fermato anche quando l’operatore richiede una ripetizione. I cicli
successivi non ripetono un invio riuscito o dall’esito incerto. Un’azione
scartata come obsoleta prima di chiamare il servizio può essere preparata
nuovamente con i dati correnti, nella finestra prevista.

Gli indirizzi sono risolti dai dati correnti. La coda conserva un selettore
HMAC e riferimenti tecnici, senza aggiungere l’indirizzo o il corpo del messaggio
al contesto. La rimozione di un destinatario dai promemoria del percorso,
l’annullamento o l’archiviazione di un incontro e le variazioni di calendario
sono ricontrollati prima dell’invio. Le comunicazioni all’elenco del percorso
restano subordinate alla gestione autorizzata di quell’elenco da parte dello studio.

Per gli esiti incerti, nel registro si può scegliere **Segna risolto** oppure,
solo dopo aver accertato che l’email non è partita, **Riprova l’invio verificato**.
La nota è obbligatoria. La seconda azione richiede un nuovo tentativo al job
periodico e non invia immediatamente. Autorizzazione, CSRF, stato della coda,
validità e scadenza restano controllati. Due richieste sulla stessa verifica
non possono riaprire due volte il tentativo. Ripetere il salvataggio dell’esito
open day non sostituisce questa verifica.

## Migrazione e limiti residui

La revisione `e816c0a12001`, successiva a `d716c0a12001`, aggiunge `context`
alla coda e `reserved_at` agli inviti. Il downgrade si ferma in presenza di
notifiche dei corsi aperte o riserve ancora attive con invio incerto.
Eseguire backup, preflight, upgrade e verifica dello schema secondo
[OPERATIONS.md](OPERATIONS.md). La modifica locale non autorizza il rilascio.

La revisione `f916c0a12001`, dopo `e816c0a12001`, estende da 20 a 32 caratteri
il tipo di entità della coda per gli incontri. Preserva i record esistenti.
Il downgrade si ferma se restano evidenze che richiedono il tipo più lungo,
anche se concluse. Non cancellare notifiche per aggirare questa protezione.

La successiva [estensione Calendar](COURSE_CALENDAR.md) copre corsi e incontri.
Le email libere restano fuori dalla preparazione transazionale.
Il controllo dell’impronta precede la chiamata esterna. Non impedisce una
modifica della pratica durante l’invio. SMTP non fornisce consegna esattamente
una volta e due richieste distinte possono creare due comunicazioni distinte.
