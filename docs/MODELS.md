# Registro ORM e compatibilità di schema (patch 0009)

Questa estrazione sposta le 34 classi mappate in `studio_models/`, senza
aggiungere, eliminare o rinominare tabelle, colonne, vincoli e indici.
Non creare una nuova revisione Alembic per il solo spostamento dei moduli.

La successiva D-161 aggiunge il modello numero 35, `AgendaDelivery`,
con [migrazione dedicata](OPERATIONS.md#recupero-delle-notifiche-agenda).

## Composizione

- `base.py`: registry SQLAlchemy non associato a un'app al momento dell'import,
  default di durata già esistenti e orologio UTC per le colonne naive.
- `accounts.py`: amministratori; `agenda.py`: prestazioni, call, questionari,
  proposte e blocchi; `payments.py`: tentativi Nexi e sandbox; `courses.py`: edizioni,
  percorsi, iscrizioni, presenze, inviti, incassi, promemoria e autorizzazioni; `patients.py`: anagrafiche,
  recapiti e relative verifiche, relazioni, decisioni Calendar e compatibilità legacy;
  `operations.py`: audit, note, attività e registri.
- `practice_history.py`: lettura delle pratiche dirette e legacy; mantiene la
  deduplicazione per tipo e ID. `Persona.numero_pratiche` conserva anche il
  valore precaricato, evitando interrogazioni aggiuntive nella dashboard.
- `__init__.py`: importa tutti i modelli prima della configurazione dei mapper.
  Usare questo package come punto di ingresso per il registry completo.

`app.py` re-esporta gli stessi nomi delle classi e `db`, incluse le costanti di
  durata e `utc_now`; `app:app`, CLI, nomi delle route e migrazioni restano
  invariati. Le relazioni per nome continuano a usare lo stesso registry.
  Le sei registrazioni degli eventi ORM per la normalizzazione restano una
  sola volta nel modulo pazienti.

`create_core_app` accetta ora un parametro keyword-only `database`: il
  gestionale gli passa `studio_models.db`. Senza tale parametro la factory del
  nucleo conserva il comportamento precedente (un'estensione vuota distinta).
  Questo permette anche di collaudare lo stesso registry su due app con engine
  separati. Non significa che l'intero gestionale legacy sia multi-istanza.

## Collaudo e rollout

1. Applicare dopo 0001–0008, con working tree noto e backup di test.
2. In virtualenv, con DB sintetico e integrazioni disabilitate, eseguire
   `python -m pytest -q tests/test_model_registry.py tests/test_migrations.py`.
3. Eseguire i test di schema pazienti e la suite Python/JavaScript integrale.
4. Su PostgreSQL dedicato, completare i test di schema e migrazione già presenti.
   Verificare che un database di prova aggiornato all'head Alembic non produca
   differenze di schema attribuibili a questa estrazione. Esaminare eventuali
   differenze preesistenti separatamente, senza generare migrazioni distruttive.
5. Non applicare migrazioni, deploy, bootstrap o comandi di manutenzione al
   database operativo come parte di questo collaudo.

L'estrazione non modifica le regole commerciali o le politiche di conservazione,
non risolve i flussi agenda residui, non introduce nuove dipendenze e non
sostituisce il controllo di schema su SQLite e PostgreSQL reali. La configurazione
  dello scheduler e i controller restano nella composizione legacy fino alle
  successive patch.
