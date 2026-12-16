# Gestione corsi admin — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Rendere disponibili in Corsi le cinque sezioni approvate, con gestione coerente di capienze, open day, calendari, quote e recuperi.

**Architecture:** Riutilizzare Corso, IscrizioneCorso e PercorsoAccompagnamento e gli helper di lock/contabilità già esistenti. Estrarre la gestione dei nuovi stati operativi in moduli Python dedicati con dipendenze esplicite; mantenere i dettagli e gli URL esistenti come punti di ingresso. Introdurre migrazioni additive per le evidenze autonome di incasso/correzione e invito/riserva.

**Tech Stack:** Python 3.14, Flask/Jinja, SQLAlchemy/Alembic, PostgreSQL/SQLite, HTML/CSS/JavaScript vanilla.

**Spec:** ../specs/2026-12-16-admin-course-operations.md e ../specs/2026-12-13-course-recovery-invitations.md.

## Global Constraints

- Branch codex/sito-completo, preservare le modifiche locali precedenti.
- Standard economici da course_catalog.py, fatturazione e collegamento Pazienti 2.0 comuni.
- CSRF sulle mutazioni e controlli server-side anche per campi nascosti.
- Nessuna retroattività delle nuove condizioni di recupero.
- Svezzamento massimo otto bambini anche nell’admin.
- Test e browser con dati sintetici, Calendar/email/gateway simulati.

## Review Focus

- Prenotazione pubblica e conferma amministrativa contemporanee sull’ultimo posto famiglia devono produrre una sola assegnazione.
- Un lettore automatico del link email non può cancellare una prenotazione.
- Un errore email lascia persistenti iscrizione, associazione calendario o incasso.
- Una correzione ripetuta o concorrente non duplica incassi né ripristina crediti già consumati.
- La rinuncia totale dopo un credito parziale non trascina lo stesso credito alla terza edizione.

### Task 1 — Navigazione e viste operative

**Files:** templates/admin.html, templates/admin_layout.html, static/js/admin-shell.js, static/css/admin.css, app.py, tests/js/admin-shell.test.js e tests/test_app.py.

**Interfaces:** GET /admin?course_section=editions|withdrawals|payments|open-days|birth-series. Conservare hash e route esistenti; filtri corso/edizione condivisi.

- [x] Aggiungere regressioni di navigazione per le cinque sezioni e gli accessi esistenti e verificarne il fallimento.
- [x] Separare i blocchi di template in partial per sezione e fornire conteggi/elenchi dal controller; mantenere pagamenti solo per corsi a quota.
- [x] Mostrare standard di capienza e quote già in creazione, capienza open day modificabile e vincoli server coerenti con D-157/D-151.
- [x] Verificare navigazione, filtri, stati vuoti e regressioni esistenti senza cambiare i flussi commerciali.

### Task 2 — Prenotazioni open day e annullamento autonomo

**Files:** app.py, templates/iscrizione_corso.html, nuovo templates/open_day_cancellation.html, migrazione additiva dedicata se necessaria, tests/test_course_operations.py, tests/test_booking_postgres.py.

**Interfaces:** prenotazione esistente /iscrizione-corsi/accompagnamento-nascita; nuova GET/POST /open-day/cancel/<token> con conferma POST e token opaco. Funzione send_open_day_reminders(now) richiamata dallo scheduler esistente con tempo italiano.

- [x] Testare prima il fallimento di conferma automatica, attesa per data, una famiglia/un posto e campi del modulo approvati.
- [x] Implementare conferma sotto lock e consensi gravidanza, senza fatturazione; email dopo salvataggio.
- [x] Implementare link di annullamento idempotente, promemoria 24h e conferma manuale dell’attesa con invio e controllo posti.
- [x] Testare GET senza effetti, POST duplicati, email fallita, annullato senza reminder e concorrenza PostgreSQL su ultimo posto.

### Task 3 — Esiti open day e destinatari del percorso

**Files:** app.py, modulo dedicato birth_course_operations.py, nuovi partial templates/_admin_open_days.html e templates/_admin_birth_series.html, migrazione additiva per iscrizioni in attesa, tests/test_course_operations.py.

**Interfaces:** POST admin per presenza/esito, adesione in attesa e associazione selezionata a PercorsoAccompagnamento. Riutilizzare reminder_emails e calendario incontri esistenti.

- [x] Testare separazione presente/assente ed esito, adesione senza date, associazione a calendario disponibile e selezione delle famiglie in attesa.
- [x] Implementare persistenza ed email di adesione, scelta invio calendario o sola associazione, deduplicazione e controllo dell’edizione selezionata.
- [x] Verificare replay senza duplicazioni, destinatari dei dieci incontri, errori email e assenza di quote o incassi sul 9+1.

### Task 4 — Saldi, no show e correzioni

**Files:** modulo course_receipts.py, app.py, migrazione per registro operazioni, templates/admin_dettaglio.html, templates/_course_fee_management.html, JavaScript popup competente e tests/test_full_course_offers.py.

**Interfaces:** comandi POST settle(registration, method), mark_no_show(registration, member), correct(operation, reason). Metodi ammessi Contanti/POS/Bonifico, importo determinato dal saldo lato server.

- [x] Testare saldo completo, rifiuto importi parziali/manomessi, no show, coppia Disostruzione e intera famiglia Svezzamento.
- [x] Implementare registro con importo, metodo, autore e istante; correzioni append-only motivate con lock e controllo dello stato corrente.
- [x] Integrare nella scheda i soli pulsanti No show/Saldato vicino al residuo, popup modalità e correzione nello storico.
- [x] Testare doppi clic, correzioni concorrenti, conservazione dell’incasso originale, stati saldo/credito dopo rinuncia e assenza di operazioni gateway.

### Task 5 — Rinunce, crediti e inviti D-159

**Files:** nuovo course_recovery.py, app.py, migrazione inviti/riserva, course_catalog.py, nuovi template invito/reiscrizione, tests/test_full_course_offers.py, tests/test_weaning_families.py e gate PostgreSQL dedicati.

**Interfaces:** coda aventi diritto da IscrizioneCorso e versione termini; send_invitation(registration, edition) e complete_recovery(token, form). Disponibilità comune comprende riserve attive. Riutilizzare lock ordinati e fatturazione esistenti.

- [x] Scrivere e far fallire i casi della specifica D-159 prima di introdurre il nuovo regime.
- [x] Correggere la regressione credito parziale → rinuncia completa → recupero preservando valori effettivamente versati e credito consumato.
- [x] Implementare email disdetta, selezione destinatari, riserve dal primo invio riuscito, stati Da contattare/Contattato e limite di un solo recupero.
- [x] Implementare reiscrizione personale senza nuovo pagamento, quote originarie, link scaduto con nuova verifica posti, cancellazione/riprogrammazione dello studio e termini versionati.
- [x] Verificare email fallita e retry senza estensione, inviti concorrenti, doppia reiscrizione, esclusione Baby First Aid e ordini storici.

### Task 6 — Collaudo complessivo e documentazione

**Files:** docs/DECISIONS.md, docs/ROADMAP.md, docs/SITE_MAP_AND_FLOWS.md, docs/OPERATIONS.md e docs/CONTENT_AND_ASSETS.md per testi modificati.

- [x] Eseguire i test pertinenti a ogni task, poi pytest completo, suite JavaScript e gate PostgreSQL coinvolti con integrazioni simulate.
- [x] Verificare in browser a 1440 e 390 px tutte le sezioni, popup, tastiera, campi dinamici e assenza di overflow.
- [x] Controllare git diff --check e aggiornare lo stato di ogni decisione in base alle prove ottenute, indicando migrazioni e attività residue.
- [x] Preparare il risultato per la revisione scelta dal committente. Commit, push e deploy richiedono l’autorizzazione pertinente.
