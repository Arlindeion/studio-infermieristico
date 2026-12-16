# Coordinamento transazionale delle prenotazioni — patch 0005

## Coordinamento delle scritture

Le nuove prestazioni, le call e gli appuntamenti manuali verificano prima
Calendar. La transazione finale ripete il controllo sul database e salva
anche gli eventuali dati del paziente e del consenso. Se trova un conflitto
annulla la transazione senza inviare notifiche. Due intervalli adiacenti
sono ammessi. La ricerca considera anche le attività a cavallo di mezzanotte.

Su PostgreSQL il livello richiesto è READ COMMITTED. La transazione imposta
un limite di cinque secondi per ogni attesa di lock. Per una nuova prenotazione
acquisisce prima il lock condiviso dell’agenda, poi i lock esclusivi sugli
intervalli di 30 minuti in ordine crescente. Questo permette creazioni
contemporanee su orari indipendenti. Modifiche, manutenzione, corsi, incontri
e blocchi acquisiscono invece la stessa chiave agenda in modo esclusivo
prima dei lock di riga. SQLite acquisisce il lock di scrittura con un UPDATE
che non modifica righe. Le contese riconosciute richiedono un nuovo tentativo.

Per i nuovi impegni amministrativi la verifica protegge gli appuntamenti
individuali e le call. Rimane possibile gestire attività di gruppo parallele.
Il controllo riguarda le modifiche locali. Calendar e Arzamed non partecipano
alla transazione. Lo stato esterno può cambiare dopo una lettura e possono
esistere sovrapposizioni pregresse. Prima di un rilascio, aggiornare tutti i
processi insieme e verificare la riconciliazione con integrazioni simulate.

Il servizio richiede una sessione pulita, senza scritture estranee già
inviate al database. I callback non devono chiamare servizi esterni o
chiudere la transazione. Vedere [transazioni ed effetti](AGENDA_TRANSACTIONS.md).

## Operazioni coordinate nel ramo completo

| Operazione | Protezione locale |
|---|---|
| Nuovo appuntamento pubblico o manuale e nuova call | Lock condiviso, intervalli e controllo finale |
| Spostamento, modifica rapida, conferma, cambio stato, proposta e accettazione di modifiche Calendar | Lock esclusivo e confronto con la versione riletta |
| Annullamento rapido o da conflitto, chiusura periodica | Lock esclusivo prima della modifica |
| Creazione, rigenerazione e reinvio dell’offerta sonno | Lettura sotto lock, rifiuto delle call annullate, archiviate o anonimizzate. Resta consentita la revoca |
| Corso da azienda, creazione, modifica, duplicazione, percorso e incontri | Lock esclusivo e controllo degli impegni individuali |
| Fusione, rimozione e archiviazione di corsi o incontri | Lock esclusivo |
| Blocchi | Lock esclusivo, verifica delle prenotazioni alla creazione |

## Verifica locale

Nella venv del progetto:

```sh
python -m pytest -q tests/test_agenda_reservation.py
python -m pytest -q tests/test_app.py -k 'public_booking_rechecks or prenotazione or appuntamento_admin'
python -m pytest -q
node --test tests/js/*.test.js
git diff --check
```

La suite usa SQLite su file temporaneo e connessioni indipendenti, forzando
entrambe le richieste a osservare lo slot libero prima del salvataggio.
I test PostgreSQL sono opt-in. Impostare `AGENDA_TEST_DATABASE_URL` **solo**
con un database PostgreSQL usa-e-getta che consenta la creazione di schemi;
non usare database di produzione o staging, né il generico DATABASE_URL.
Ogni caso crea e rimuove un proprio schema generato casualmente.

```sh
# Dopo aver configurato AGENDA_TEST_DATABASE_URL in modo sicuro:
python -m pytest -q tests/test_agenda_reservation.py
```

La CI include anche le gare tra prenotazioni pubbliche in
`tests/test_booking_postgres.py`. I test non autorizzano il rilascio.
Il rollback del codice non annulla le prenotazioni già salvate.
