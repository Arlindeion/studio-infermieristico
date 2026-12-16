# Dashboard read-only e manutenzione appuntamenti — patch 0007

## Ambito e comportamento

- Richiede le patch 0001–0006; il lock dell'agenda è quello già introdotto in 0005/0006.
- GET/HEAD `/admin`, ricerca globale Calendar e storico Calendar del paziente non effettuano più le scritture operative precedentemente incluse nella consultazione. Le normali sessioni, cache e log tecnici restano consentiti.
- La chiusura automatica degli appuntamenti confermati trascorsi passa a un job separato ogni 5 minuti. Sono esclusi gli archiviati, i non confermati e le righe con date/orari non validi. L'estremo finale è confrontato con la stessa regola temporale già adottata (fine strettamente precedente all'istante corrente).
- Il job acquisisce il lock condiviso, seleziona e blocca le righe candidate e salva stato e audit nella stessa transazione. L'audit `stato_automatico` ha `admin_id=NULL`: non attribuire un'azione dello scheduler a un amministratore. Il processo è ripetibile e non chiama SMTP o Calendar. Nessuna migrazione.
- La riconciliazione Calendar resta nel job orario già esistente e nell'azione POST amministrativa esplicita. Il banner legge l'ultimo errore in memoria (informazione per processo, non stato distribuito). Prima del primo controllo non equivale a una verifica riuscita. Non cambiano i parametri del job orario.
- Nelle ricerche Calendar, `Registra verifica Calendar` avvia una nuova lettura tramite POST autenticato e protetto da CSRF; le anomalie, gli eventi orfani e l'esito di lettura vengono registrati solo in tale azione, non nel GET. La pagina continua a mostrare indisponibilità e risultati parziali anche senza registrazione. Non vengono modificati eventi remoti né creati collegamenti paziente automaticamente. I pulsanti sono un cambiamento UI intenzionale.

## Collaudo e rollout

```bash
python -m pytest -q tests/test_appointment_maintenance.py
python -m pytest -q tests/test_admin_calendar_patient_links.py tests/test_admin_week_agenda.py
python -m pytest -q
node --test tests/js/*.test.js
git diff --check
```

Il comando manuale muta il **database locale selezionato**: prima controllare ambiente, destinazione e backup, e non lanciarlo contro il database operativo senza autorizzazione. Disabilitare lo scheduler quando si usa il comando in un ambiente isolato. Esempio solo su copia di test dedicata:

```bash
DISABLE_SCHEDULER=true python -m flask --app app complete-appointments
```

Il job non si avvia con `TESTING=True` o `DISABLE_SCHEDULER=true` e rimane soggetto al ciclo di vita dello scheduler esistente. Con scheduler disattivato, la chiusura richiede l'esecuzione esplicita del comando; la dashboard non è più il fallback di manutenzione. Prima di un rilascio, verificare che il job sia attivo e che le transizioni e l'audit siano corretti su dati sintetici. Verificare anche la resa dei due pulsanti su desktop e mobile.

## Limiti

- I test PostgreSQL, l'integrazione Flask e il collaudo visuale devono essere eseguiti nella copia completa. Il lock protegge i writer cooperanti; altri writer legacy e integrazioni esterne restano oggetto di patch successive.
- Questa patch non rende tutte le route GET del sito read-only: le letture pubbliche della disponibilità possono ancora registrare errori operativi. Nessuna pretesa di audit esaustivo dei GET. Non introduce un transactional outbox o un worker separato.
- La registrazione diagnostica esplicita conserva la deduplicazione esistente, non una garanzia di unicità concorrente a livello di schema. Il vecchio helper di riconciliazione rapida rimane per compatibilità e test, ma non viene più invocato dalla dashboard.
- Non eseguire le prove su Calendar o database reali. Il deploy e la modifica della configurazione operativa restano autorizzazioni distinte.
