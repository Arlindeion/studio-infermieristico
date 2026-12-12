# Review Fixes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** correggere i punti 1–5 secondo le scelte del committente.
**Architecture:** estensione additiva del modello anagrafico, riuso delle route e dei componenti esistenti. Conferme server prima delle eccezioni di capienza.
**Tech Stack:** Python 3.14, Flask/Jinja, SQLAlchemy/Alembic, JavaScript vanilla.
**Spec:** docs/superpowers/specs/2026-12-12-review-fixes-design.md

## Global Constraints

Solo codex/sito-completo; preservare file non attribuiti; test sintetici senza dotenv, scheduler e integrazioni live; nessun deploy o migrazione su dati reali. Lo svezzamento mantiene D-151. Analytics escluso dalle modifiche. Nessuna nuova dipendenza.

## Review Focus

Normalizzazione e proposte duplicate; decisioni ripetute o persona archiviata; recapiti secondari preservati; conteggi capienza cambiati tra due invii; richieste POST forgiate verso attività diverse. Test dedicati per ciascuna condizione.

### Task 1: Recapiti da verificare
- [x] Test RED: richiesta pubblica non sovrascrive; sostituzione/aggiunta/scarto autenticati, CSRF, duplicati e normalizzazione, secondari persistenti.
- [x] Implementare PatientContactReview, migrazione additiva, gestione snapshot, route decisionali, scheda paziente e filtro Da verificare; anonimizzazione e preflight.
- [x] Test GREEN mirati e migrazioni da database nuovo.

### Task 2: Quote manuali e campo nascosto
- [x] Test RED: coppia sonno 35/15/20 EUR; disostruzione 60/30/30 EUR; conteggi non validi respinti; email nascosta disabilitata nel comportamento JS.
- [x] Implementare numero strutturato, validazione, UI compatibile con le altre attività e disabilitazione seconda email.
- [x] Test GREEN Python/JavaScript mirati.

### Task 3: Eccezioni di capienza e destinazioni
- [x] Test RED: prima conferma pieno non salva; seconda esplicita salva settimo; conteggi mutati richiedono riconferma; nessuna eccezione pubblica; spostamento/fusione tra attività diverse respinti.
- [x] Implementare lock, popup/fallback e conferma server, filtri attività e protezione degli endpoint.
- [x] Test GREEN e controlli visuali desktop/mobile con dati sintetici.

### Task 4: Chiusura
- [x] Registrare decisioni, stato e istruzioni di migrazione locali nelle fonti competenti.
- [x] Suite pytest, JavaScript, PostgreSQL pertinente e git diff --check.
- [x] Revisione indipendente del diff, correzioni necessarie e verifica finale.

Ruling: il committente ha già approvato comportamento e attuazione nella richiesta; esecuzione in questa sessione senza ripetere approvazioni. AGENTS.md impone il ramo esistente, quindi nessun nuovo worktree. Nessun commit automatico.

Esito: 840 Python, 8 PostgreSQL e 65 JavaScript superati; 21 regressioni dedicate incluse nella suite. Revisione indipendente: risolta l’inversione dei lock con ordine corso→iscrizione e verifica reale concorrente. Controllo visuale finale: popup e recapiti 1440/390 px, annullamento Escape, seconde email e coppia sonno. Nessuna modifica alle integrazioni live; migrazione su dati reali non applicata.
