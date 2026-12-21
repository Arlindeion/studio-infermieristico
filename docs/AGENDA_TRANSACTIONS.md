# Transazioni agenda ed effetti post-commit — patch 0006

Il protocollo dei lock è descritto in [coordinamento agenda](AGENDA_RESERVATION.md).

## Unità transazionale

`agenda_reservation.commit_agenda_change` è il proprietario del commit e del
rollback per creazioni e aggiornamenti coperti. Si riutilizza la stessa chiave
advisory di 0005. Per i record esistenti si acquisisce anche il lock di riga
PostgreSQL e si confronta uno snapshot dei valori ORM riletti. Lo snapshot
rimane esclusivamente in memoria, non nei log. Una modifica concorrente o
un record rimosso causano un conflitto, prima di applicare il callback.
Il controllo finale di disponibilità locale e le scritture correlate si
svolgono nella stessa transazione. Nessuna chiamata Calendar/SMTP nei callback.
Le sessioni devono essere pulite, senza scritture estranee già flushate.

Route aggiuntive coordinate: spostamento drag, modifica rapida settimana,
accettazione modifica Calendar, accettazione proposta slot, conferma e
annullamento call, modifica call, cambio stato appuntamento e modifica
appuntamento. La riattivazione di un appuntamento annullato verifica anche
la disponibilità locale. La modifica rapida che non cambia l'intervallo
conserva l'eccezione preesistente per non bloccare modifiche descrittive.
Le proposte sono rilette e controllate per scadenza/stato sotto lock.
Per gli endpoint JSON i conflitti sono 409 e il DB occupato è 503; nei form
admin il conflitto usa flash/redirect; la proposta non attuale rende 409.

## Recupero degli invii di appuntamenti e call

Per le prenotazioni pubbliche e le modifiche sopra elencate, oltre agli
annullamenti rapidi e da conflitto, la stessa transazione salva in
`agenda_delivery` un record per azione richiesta. Ogni modifica ha un
identificativo casuale. Il vincolo univoco impedisce di duplicare un’azione
dello stesso gruppo. La coda contiene riferimenti, orari tecnici, stato,
numero di tentativi e un’impronta HMAC. Non contiene messaggi o recapiti in
chiaro. La copia operativa delle email conserva le regole già esistenti.

Dopo il commit il processo prova a prendere in carico ogni azione con un
aggiornamento condizionale e conferma la presa in carico prima di contattare
il servizio. Il job `recover_agenda_deliveries` controlla ogni minuto fino
a 50 azioni scadute e 50 in attesa, solo in modalità completa.

- Un invio mai iniziato diventa recuperabile dopo un minuto. Se la pratica
  è cambiata, è archiviata, è stata anonimizzata o manca, l’azione diventa
  obsoleta. Una rotazione della chiave applicativa cambia anche l’impronta.
- Un rifiuto della connessione SMTP prima dell’invio ammette altri tre
  tentativi dopo 1, 5 e 15 minuti. Un timeout richiede verifica.
- Una presa in carico rimasta aperta per dieci minuti, un errore ambiguo,
  una richiesta più vecchia di un giorno o un conflitto Calendar durante
  il recupero generano un avviso in amministrazione. Il riallineamento
  automatico e le azioni amministrative di sincronizzazione singola o
  multipla saltano le pratiche con operazioni Calendar aperte.
- La manutenzione elimina le azioni concluse, obsolete o risolte dopo
  trenta giorni dalla creazione. Le verifiche aperte richiedono intervento.

## Limiti

La coda protegge la stessa azione da due processi concorrenti. Due richieste
HTTP distinte possono creare due gruppi. Lo stato può cambiare durante la
chiamata esterna. SMTP non garantisce la consegna esattamente una volta.
Le successive [estensioni per corsi e promemoria](COURSE_NOTIFICATIONS.md)
e per [Calendar di corsi e incontri](COURSE_CALENDAR.md) coprono i flussi
lì elencati. Gli altri invii diretti restano fuori. Calendar e Arzamed restano
esterni alla transazione SQL. La [procedura operativa](OPERATIONS.md#recupero-delle-notifiche-agenda)
richiede la verifica umana degli esiti incerti.

## Verifica

```sh
python -m pytest -q tests/test_agenda_reservation.py tests/test_agenda_delivery.py
python -m pytest -q tests/test_admin_week_agenda.py
python -m pytest -q tests/test_app.py
python -m pytest -q
node --test tests/js/*.test.js
git diff --check
```

La prima suite usa SQLite su file e connessioni indipendenti e PostgreSQL
opt-in tramite `AGENDA_TEST_DATABASE_URL` (solo DB usa-e-getta dedicato,
mai staging o produzione). Le prove dei controller usano mock delle
integrazioni. I test su PostgreSQL e la suite Flask sono gate obbligatori
prima del rollout. Vedere anche `docs/AGENDA_RESERVATION.md`.
