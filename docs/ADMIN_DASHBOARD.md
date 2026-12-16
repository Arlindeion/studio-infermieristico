# Dashboard amministrativa: proiezioni di lettura

Patch 0011, successiva alle patch 0001–0010. Nessuna migrazione o modifica alle dipendenze.

## Responsabilità

- `admin_dashboard.py`: calcolo del periodo e del layout dell'agenda, metriche pazienti, posti attivi, riepilogo corsi e call. Nessuna dipendenza da Flask o dalle classi ORM concrete.
- `admin_dashboard_queries.py`: lettura degli appuntamenti con filtro, ordinamento e badge; sessione e modello espliciti.
- `app.py`: coordinamento delle query residue, rendering e autorizzazione. L'endpoint `/admin`, i nomi delle variabili Jinja e i controlli di accesso non cambiano.

## Contratti conservati

La settimana parte di lunedì; le date sono locali, la griglia copre le 07:00–22:00, altezza minima 1,8%. L'intervallo dei corsi settimanali include oggi e il settimo giorno successivo, come prima. La proiezione non modifica i dizionari restituiti dall'adattatore Calendar. I posti attivi escludono annullati, attesa, invitati, archiviati e stati SQL NULL; il fallback di partecipazione si usa solo con `posti is None`, non per zero. La logica di disponibilità utilizzata dalle transazioni di iscrizione resta invariata.

## Query evitate

- La panoramica ha già materializzato le iscrizioni dei corsi: evita una query aggiuntiva per ogni corso attivo o archiviato. Il riepilogo settimanale riusa la panoramica dei corsi futuri, evitando anche la query separata dei corsi della settimana e le relative query per corso.
- I quattro conteggi delle call sono calcolati dalla lista già materializzata. Le metriche pazienti caricano solo le anagrafiche attive e non anonimizzate, conservando il caricamento anticipato dei recapiti.
- Un evento presente sia negli errori aperti sia negli eventi recenti viene riferito una sola volta.
- Le query residue rimangono non paginate, per non alterare selettori, ricerca, conteggi, esportazioni o interazione corrente. Il costo complessivo dipende dal dataset e da Calendar.

## Collaudo

La panoramica legge le iscrizioni con una query e aggrega i posti riservati
dagli inviti D-159 con una seconda query. Il test copre 1, 10 e 40 edizioni.
I totali settimanali sono calcolati prima dei filtri. Le verifiche pendenti
dei recapiti contribuiscono al conteggio dei pazienti da verificare.

Prova locale con SQLite in memoria, Calendar disattivato, 40 corsi e 320
iscrizioni sintetiche. Dopo due richieste di riscaldamento, 30 misure con il
client Flask hanno dato mediana e p95 di 3,49 e 3,74 ms per la panoramica e
17,93 e 19,23 ms per /admin. L’ultima richiesta completa ha eseguito 35 query.
Il campione esclude browser, rete, autenticazione iniziale e carico concorrente.
