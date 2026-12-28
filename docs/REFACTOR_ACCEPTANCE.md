# Collaudo cumulativo del refactoring — patch 0012

Serie 0001–0012 del 16 dicembre 2026 adattata localmente a `3918807`
sul ramo `codex/sito-completo`. I diff originali partivano da `f9acb25`.
Le modifiche successive su corsi, pagamenti, privacy e pazienti sono mantenute.
Lo stato dei collaudi è nella [roadmap](ROADMAP.md). Non riapplicare i diff.

## Valutazione della serie originale

La centralizzazione di CSRF, la separazione dei modelli, l’isolamento degli
errori dopo il salvataggio e le query aggregate migliorano la manutenibilità.
L’applicazione letterale avrebbe perso cinque modelli, l’invio dei promemoria
dei questionari, il destinatario sostitutivo delle email di prova e i posti
riservati da D-159. Il lock proposto non coordinava i writer già presenti.
Le correzioni mantengono le 34 classi ORM, i sette job e le protezioni
esistenti. I dettagli sono in [modelli](MODELS.md), [factory](APPLICATION_FACTORY.md),
[Blueprint](BLUEPRINTS.md), [dashboard](ADMIN_DASHBOARD.md), [agenda](AGENDA_RESERVATION.md)
e [autenticazione](AUTH_SECURITY.md).

Gitleaks aveva segnalato cinque corrispondenze nei test, dovute a una
password fittizia, un esempio di chiave e una dichiarazione SQL sintetica.
Le fixture ora usano una password casuale e costruiscono i dati dimostrativi
senza introdurre esclusioni nello scanner.

## Gate automatici

`Pre-release validation` conserva i test Python/SQLite e JavaScript e compila
tutti i file Python versionati (inclusi i nuovi package). Il job
`postgres-regressions` usa un servizio PostgreSQL 18 effimero sul runner GitHub:
credenziali esclusivamente sintetiche, porta locale del runner, nessun
segreto GitHub, nessun DATABASE_URL operativo. I test già presenti creano e
rimuovono schemi di prova. Scheduler e invio reale delle email restano
soppressi; i test usano gli adattatori finti previsti dalle fixture.

Il controllo JUnit rifiuta report assenti, non validi, incompleti, duplicati,
con errori, fallimenti o skip. Richiede almeno 3 casi PAZ-A1, 4 PAZ-A2, 24
casi agenda e 4 prove di concorrenza per prenotazioni, incassi, recuperi e
svezzamento, più le 2 prove Sonno (scrittura/revoca del diario e rimborsi concorrenti). Sono almeno 37 test PostgreSQL, separati dalle prove SQLite.
Sono soglie per modulo, non una certificazione dell'esaustività dei test. I
processi pytest devono comunque terminare con successo. Nessun report XML
viene pubblicato come artifact. Il job verifica i flussi già coperti, non
rende atomici i controller che non partecipano al lock.

`Quality and security` (patch 0003) resta necessario. Richiedere i check sullo
SHA effettivo, non riutilizzare i risultati di un altro commit. I job non
modificano autonomamente la branch protection né eseguono deploy. Immagine
PostgreSQL fissata al major 18: per la certificazione di produzione verificare
anche la stessa versione del server operativo (senza collegarsi ad esso).

## Copertura

`scripts/release_gate.py` verifica quattordici moduli con soglie del 90% delle
righe e del 75% dei rami. Il contratto degli endpoint è l’unico modulo che
può non avere rami. I conteggi usati dal controllo sono interi, senza
arrotondamento. Il traguardo complessivo resta 85% delle righe e 75% dei rami.

## Comandi locali (solo database e servizi di prova)

```bash
# Dalla root del checkout, ambiente virtuale Python 3.14 attivo.
git status --short
git diff --check
python -m pip install -r requirements.txt -r requirements-ci.txt
FLASK_ENV=testing DISABLE_SCHEDULER=true PYTHON_DOTENV_DISABLED=1 \
  python -m coverage run -m pytest -q
mkdir -p .quality-reports
python -m coverage combine
python -m coverage report
python -m coverage json -o .quality-reports/coverage.json
python scripts/ci_quality.py coverage .quality-reports/coverage.json
python scripts/release_gate.py coverage .quality-reports/coverage.json
node --test tests/js/*.test.js
python -m pytest -q tests/test_admin_dashboard_integration.py
```

Per PostgreSQL avviare un server usa-e-getta separato e configurare
`PAZ_A1_POSTGRES_URL`, `PAZ_A2_TEST_DATABASE_URL`, `BOOKING_TEST_DATABASE_URL`, `AGENDA_TEST_DATABASE_URL`, `SLEEP_DIARY_TEST_DATABASE_URL`
con URL `postgresql+psycopg://` esclusivamente di quel server. **Non riutilizzare
DATABASE_URL di Render, backup clinici o credenziali reali.** Le fixture
creano schemi e applicano migrazioni, quindi non lanciare questi comandi su
un database condiviso o operativo. Tenere `FLASK_ENV=testing`,
`DISABLE_SCHEDULER=true`, `PYTHON_DOTENV_DISABLED=1`, `MAIL_SUPPRESS_SEND=true`.

```bash
python -m pytest -q tests/test_patient_a1_postgres.py tests/test_patient_a2_postgres.py \
  --junitxml=.quality-reports/patients-pg.xml
python scripts/release_gate.py patients-postgres .quality-reports/patients-pg.xml
python -m pytest -q tests/test_booking_postgres.py tests/test_course_receipts_postgres.py \
  tests/test_course_recovery_postgres.py tests/test_weaning_families_postgres.py --junitxml=.quality-reports/booking-pg.xml
python scripts/release_gate.py booking-postgres .quality-reports/booking-pg.xml
python -m pytest -q tests/test_agenda_reservation.py -k postgresql \
  --junitxml=.quality-reports/agenda-pg.xml
python scripts/release_gate.py agenda-postgres .quality-reports/agenda-pg.xml
python -m pytest -q tests/test_sleep_diary_postgres.py tests/test_sleep_economy_postgres.py \
  --junitxml=.quality-reports/sleep-pg.xml
python scripts/release_gate.py sleep-postgres .quality-reports/sleep-pg.xml
```

Il test Flask della panoramica corsi ora verifica 1, 10 e 40 corsi con dati
sintetici, due query SELECT per `_panoramica_corsi`, conteggi dei posti
invariati. È un budget deterministico per quella funzione, non una misura del
tempo di risposta della dashboard completa.

## Rivalutazione qualitativa: evidenze da raccogliere

Non assegnare 9/10 sulla base del numero di patch o del solo esito CI.
Usare lo stesso schema della code review iniziale; documentare SHA, versioni,
risultati, skip motivati e rischi, senza dati personali né segreti. Valutare
separatamente i criteri ponderati (somma 100):

| Area | Peso | Evidenza minima per rivalutare |
|---|---:|---|
| Architettura | 12 | Factory completa, confini di moduli e dipendenze verificati |
| Backend | 10 | Transazioni, stati, errori e contratti regressione |
| Frontend | 7 | Verifica visiva mobile/desktop, accessibilità, E2E |
| Sicurezza | 14 | Scansioni, rotazioni/revoche, MFA, autenticazione, autorizzazioni |
| Database | 12 | Migrazioni, vincoli, concorrenza reale, ripristino sintetico |
| Integrazioni | 7 | Idempotenza, errori, recupero notifiche, sandbox |
| Test | 12 | Suite completa e gate reali, copertura e casi critici |
| Manutenibilità | 8 | Dimensioni/complessità, lint, tipi e dipendenze |
| Scalabilità | 5 | Budget query, paginazione, scheduler e rate limit condivisi |
| Privacy | 6 | Audit dei dati, log, retention, accessi e backup |
| Deploy | 4 | Pipeline, rollback, restore, configurazione validata |
| Documentazione | 3 | Decisioni e procedure coerenti con il codice |

Obiettivo: media ponderata almeno 9, nessuna area sotto 8, nessun P0 aperto
né gate critico saltato; distinguere qualità del candidato da autorizzazione
operativa. La valutazione resta qualitativa e richiede revisione indipendente.

## Verifiche P0 successive alla serie

Il 16 dicembre Gitleaks con oscuramento completo ha analizzato le differenze
disponibili su 40 ref locali, incluse quelle dei merge. Su 209 revisioni
raggiungibili lo scanner ne ha elaborate 207 con differenze selezionate.
Esclusi per precauzione file di ambiente, backup, database e dump, JSON,
chiavi, calendari e percorsi con nomi compatibili con queste categorie.
Dieci occorrenze nei test, comprese ripetizioni nei merge. L’unico altro
riscontro è una richiesta di luglio in `app.log`, commit `ac71b70d50`.
La route storica confrontava il token CSRF con la sessione. Il ramo attuale
rifiuta GET e token passati in query per le due vecchie azioni amministrative.
Nessun valore è stato visualizzato o utilizzato. Il log resta nella storia.

Controllati i metadati di 59 immagini e sei PDF. Nessun campo GPS EXIF
rilevato. Due immagini contengono XMP e sei PDF un campo autore. Nessun
JavaScript segnalato da pdfinfo. Il controllo non accerta i consensi,
il contenuto dei documenti o l’assenza di dati identificativi.

Le gare PostgreSQL ora includono il tentativo concorrente di creare un
blocco, un corso o un incontro durante una prenotazione pubblica, oltre
alla presa in carico simultanea di una notifica da due processi.
Una prova inclusa nella suite forza la scadenza del lock dopo cinque
secondi e verifica rollback e nuovo tentativo sulla stessa sessione.
Su SQLite e PostgreSQL temporanei la sequenza upgrade, verifica dello schema,
downgrade a `c516c0a12001`, nuovo upgrade e verifica è passata senza differenze.

## Rischi residui da chiudere

- Verificare accessi, copie esterne, cache, file esclusi, autorizzazioni e
  conservazione. La scansione locale non certifica revoche o rotazioni.
- Il [coordinamento delle scritture](AGENDA_RESERVATION.md) lascia esterni
  Calendar e Arzamed. La [coda](AGENDA_TRANSACTIONS.md) copre gli effetti
  indicati per appuntamenti e call. La [coda dei corsi](COURSE_NOTIFICATIONS.md)
  estende il recupero ai flussi lì elencati. Restano da verificare gli altri flussi,
  gli aggiornamenti concorrenti durante l’invio e i timeout operativi.
- Le letture pubbliche possono ancora registrare errori operativi. La factory
  costruisce il nucleo Flask. Molti controller rimangono in app.py e varie
  liste non sono paginate. Mantenere un solo worker.
- Restano da progettare MFA, ruoli e revoca delle sessioni, oltre al
  coordinamento distribuito dei limiti e dello scheduler.
- Prima del rilascio verificare i workflow sul commit effettivo, i controlli
  remoti, il sistema Windows nativo e l’accessibilità dei flussi completi.
