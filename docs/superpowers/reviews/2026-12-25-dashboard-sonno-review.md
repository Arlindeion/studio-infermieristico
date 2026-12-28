# Seconda revisione complessiva — Dashboard Sonno

Data: 25 dicembre 2026. Branch `codex/sito-completo`, HEAD `86b64de`.

## Perimetro e metodo

Revisione statica della copia di lavoro corrente, compresi i nuovi file non ancora tracciati: servizi e modelli Sonno, integrazioni nell'app Flask, migrazioni e preflight, agenda/Calendar, email, PDF, statistiche, template, JavaScript/CSS, test esistenti e confronto con `docs/DASHBOARD_SONNO.md` e `docs/DASHBOARD_SONNO_ROADMAP.md`. Sono state incrociate correttezza, sicurezza, requisiti, manutenibilità e interfaccia. Non sono stati modificati sorgenti, database, configurazioni o servizi remoti; nessun invio o deploy e nessuna nuova esecuzione della suite. Il risultato di **1.673 passati e 40 saltati** è quello già registrato nella roadmap, non un nuovo collaudo.

**Esito:** ulteriori correzioni necessarie prima di abilitare l'uso reale. Non si tratta di errori osservati su pratiche reali, ma di percorsi difettosi verificabili nel codice. P1 = da chiudere prima del rilascio; P2 = correzione importante; P3 = miglioramento o requisito non ancora completato. I numeri identificano gruppi di interventi, non il numero di singole righe difettose. Le righe sono riferite alla copia esaminata.

## Riscontro del 26 dicembre 2026

C03/C04, C05, C13/C15 e C16 sono corretti localmente, con le regressioni riportate nella [roadmap aggiornata](../../DASHBOARD_SONNO_ROADMAP.md#chiusura-tecnica-dei-punti-residui--26-dicembre-2026). I rilievi sottostanti sono conservati come evidenza storica della revisione. Il collaudo PostgreSQL di questa sessione resta limitato dall'impossibilità di avviare un nuovo cluster temporaneo; nessuna apertura pubblica è implicita.

## P1 — Blocchi al rilascio

### C01 · Scadenze effettive e link famiglia (roadmap 2, 8)

- `sleep_program_service.py:593–606`, `app.py:14729–14737,14756–14761,13168–13189`: il controllo verifica lo stato del diario, non la data limite; se il job non gira il diario scaduto è ancora leggibile e scrivibile. `sleep_program_service.py:112–115,127–159,315–324` permette inoltre una pratica manuale attiva senza scadenza, nonostante la specifica.
- Correzione: politica unica di accesso per data locale, applicata al link, alla sessione e alla transazione di scrittura; imporre scadenza valida all'attivazione, senza rendere obbligatoria la compilazione quotidiana.
- Accettazione: accesso negato a un diario scaduto anche con job disattivato, senza invalidare una pratica ancora valida; una nuova attivazione richiede la scadenza.

### C02 · Revoca e concorrenza della sessione (roadmap 2, 4, 8)

- `sleep_program_service.py:597–606` effettua commit prima di restituire l'oggetto ORM; `app.py:14717–14718` legge l'hash dopo il commit. Se la rotazione interviene tra validazione e lettura aggiornata, una richiesta con il vecchio link può ottenere l'hash nuovo.
- `app.py:14862–14869,14967–15019,15125–15198`: il tentativo concorrente effettua rollback, che rilascia gli originari lock del diario/accesso, poi può ottenere solo il lock del giorno e raggiungere il commit senza ricontrollare la revoca. Un'operazione ritardata può quindi essere ammessa durante chiusura/rotazione.
- Correzione: usare l'identificativo e il digest già validati e riacquisire i controlli atomici dopo ogni rollback; ordine coerente dei lock.
- Accettazione: prova sintetica con due connessioni PostgreSQL, rotazione/chiusura interposta prima del retry; nessun accesso o salvataggio col link precedente.

### C03 · Eliminazione completa a sei mesi (roadmap 8)

- `sleep_program_service.py:48–83,477–491` non elimina `SleepDiaryPhase`. `studio_models/sleep_diary.py:277–299` lega le fasi al bambino conservato, non al diario eliminato: restano domande personalizzate ed indicazioni storiche.
- Chiusura automatica: `sleep_program_service.py:540–549` assegna al questionario non associato `program.delete_after`, ma il purge di un percorso con diario (`:448–462,484–490`) non lo seleziona se manca il collegamento al bambino.
- `app.py:13689–13719,14105–14119`: upload di PDF e modifica di note non verificano che il materiale sia ancora conservabile. Dopo un purge con `diary_enabled=True`, non esiste più il diario su cui il prossimo job potrebbe operare.
- Correzione: cancellare tutte le configurazioni e risposte giunte alla rispettiva scadenza, bloccare reinserimenti su pratiche già cancellate, definire lo stato terminale quando tutti i diari sono eliminati. Preservare anagrafica, dati economici e materiali con scadenza futura. Non modificare la conservazione dei backup locali o remoti.
- Accettazione: pratica con due bambini, fasi storiche e questionario non associato, piano già inviato, più scadenze; verificare assenza dei contenuti scaduti nelle tabelle e nelle viste, anche a un secondo passaggio. La rimozione rende lo spazio applicativo riutilizzabile; non implica una riduzione immediata della dimensione fisica del DB.

### C04 · Interferenza dell'anonimizzazione generale (roadmap 1, 8)

- `app.py:2389–2414,2513–2520`: la pulizia annuale della call elimina contratti e questionario indipendentemente da eventuali percorsi ancora attivi o nel loro periodo di conservazione, cancella il contatto usato anche dai promemoria follow-up; non azzera i due campi Meet.
- Correzione: coordinare le politiche di conservazione del percorso, della call, del contratto e della fatturazione, evitando sia cancellazione anticipata sia persistenza indebita dei link. Non estendere indiscriminatamente il periodo delle anagrafiche.
- Accettazione: rinnovo del percorso oltre la scadenza della call senza perdita prematura di dati necessari; alla sua scadenza sopravvivono soltanto i record che hanno una distinta regola di conservazione.

### C05 · Salvataggio concorrente e creazione simultanea del giorno (roadmap 4)

- `app.py:15021–15051,15106–15124`, `templates/sleep_family_child_diary.html:19–24`, `static/js/sleep-diary.js:103–114,193–221`: in caso di collisione la risposta aggiorna la baseline alla versione recente mantenendo gli input inviati. La fusione nella risposta è delegata al JS; se non funziona o non ci sono snapshot nel ramo di creazione concorrente, un nuovo invio può sovrascrivere campi indipendenti di un altro caregiver. `app.py:15199–15209` in caso di violazione di unicità reindirizza perdendo la bozza.
- Correzione: fusione/decisioni con autorità server-side, conservazione della versione iniziale, gestione esplicita di creazione concorrente e errori di rete; niente copie persistenti offline. Gestire in modo sicuro la scelta di data (calendario GET con protezione bozza, anziché modificare la data di un form popolato).
- Accettazione: due caregiver sullo stesso giorno, modifica indipendente, collisione sullo stesso campo, giorno ancora inesistente, JS disabilitato/errore, interruzione e retry: nessuna perdita silenziosa e nessun dato su una data sbagliata.

### C06 · Registro incassi e rimborsi unico (roadmap 7)

- `sleep_economy.py:54–69,72–107`: per il percorso sono sommati anche i movimenti della call, per la call non sono sommati quelli del percorso. Esempio sintetico: ricevuti 100 €, rimborso 80 € dalla scheda percorso, poi 80 € dalla scheda call; la seconda validazione non vede il primo rimborso. La sequenza legge e inserisce senza lock comune. L'eventuale stato online di rimborso e i dati storici non sono riconciliati in modo uniforme.
- `sleep_economy.py:85–107`, `studio_models/sleep_diary.py:83–93`: nessuna chiave di idempotenza del movimento; anche un POST ripetuto raddoppia l'incasso. L'avviso grafico non esclude duplicati online.
- Correzione: un'unica entità contabile per call/percorso, lock condiviso e verifica di saldo nella stessa transazione, chiave operazione univoca, riconciliazione esplicita con gli esiti online.
- Accettazione: esempio sopra rifiutato, doppio click/ritrasmissione produce un solo movimento; due rimborsi concorrenti non superano l'incasso totale.

### C07 · Promemoria e appuntamenti dopo sospensione (roadmap 6, 8)

- `sleep_program_service.py:510–521`, `scheduled_delivery.py:113–114`, `app.py:5529–5560`: i follow-up programmati di un percorso sospeso possono ancora generare e inviare promemoria, in disaccordo con la specifica §8. Anche qui una scadenza effettiva non ancora elaborata sfugge al controllo. Una ripianificazione è ammessa con la sola condizione `call.status == 'scheduled'` (`app.py:14461–14509`).
- Correzione: applicare la politica di scadenza a enqueue, invio già accodato e azioni dell'agenda; bloccare gli invii pendenti in chiusura e gestire le anomalie Calendar senza perdere la possibilità di riconciliare gli eventi.
- Accettazione: niente messaggi dopo sospensione o chiusura, invalidazione dei promemoria obsoleti, ripresa controllata solo per call effettivamente valide.

### C08 · Ciclo indipendente dei diari dei fratelli — CHIUSO

- La scheda admin offre transizioni individuali per attivazione/riattivazione, chiusura, proroga della scadenza e proroga della conservazione. Stato aggregato del percorso derivato dai diari; la chiusura di un figlio non revoca la sessione familiare né il link quando un fratello resta attivo. Gli URL diretti al diario chiuso rispondono 404 senza espellere la famiglia dal diario del fratello. La riattivazione individuale richiede una nuova scadenza e ruota il link condiviso.
- Verifica: `tests/test_sleep_program_service.py` copre chiusura, archivio PDF, accesso diretto negato e accesso del fratello attivo, riattivazione e rotazione del link, proroga individuale della conservazione e cancellazione selettiva. **4 test mirati passati**; `tests/test_sleep_program_service.py tests/test_sleep_diary_form.py`: **58 passati**; suite generale: **1.730 passati, 42 saltati**.

## P2 — Correzioni funzionali, affidabilità e interfaccia

| ID | Evidenza e problema | Intervento e verifica |
|---|---|---|
| C09 · CHIUSO | Il tentativo registra `email_started_at` prima di contattare SMTP. Il recupero attende dieci minuti e consulta prima `EmailOperativa`: gli esiti consegnato e fallito aggiornano lo stato del PDF senza inviare; assenza di record o `in_preparazione` restano incerti finché l’admin non verifica e conferma il mancato recapito. | Regressioni con arresto prima dell’email operativa, tentativo lasciato `in_preparazione`, SMTP già accettato e tentativo troppo recente. Migrazione additiva `9c2a7e4b1d60`, preflight allineato. `tests/test_sleep_program_service.py tests/test_migrations.py`: **76 passati**; migrazione su SQLite temporaneo e `flask db check` pulito. Suite generale aggiornata: **1.738 passati, 42 saltati**. |
| C10 · CHIUSO | Attivazione/riattivazione invia il link famiglia in un’email tracciata; nel flusso “piano e attivazione” l’email del PDF viene completata prima di attivare e inviare il link dedicato, evitando accessi attivati se il PDF fallisce. La conferma follow-up è accodata insieme alla sincronizzazione Calendar. Ogni `SleepFollowupCall` ha ora `google_meet_request_id` e `google_meet_url`: Calendar crea il Meet con `conferenceDataVersion=1`, il job recupera il risultato asincrono e aggiorna le note admin con il link per Selene. La conferma indica che il link arriverà nel promemoria finale se non è ancora pronto; quello delle due ore aspetta il Meet senza spedire un URL statico. | Test di route per piano+attivazione/link, scheduling per `sync` + `confirm`, creazione Meet, recupero asincrono, nota Calendar e promemoria finale in attesa. Migrazione additiva `a1d3f5b7c902`, preflight allineato. `tests/test_sleep_program_service.py`, `tests/test_reminder_delivery.py`, `tests/test_migrations.py`: **120 passati**. Nessun servizio reale chiamato. |
| C11 · CHIUSO | Formula e importo effettivi vengono applicati alla loro decorrenza in economia, dashboard, scheda percorso e preparazione follow-up. Gli upgrade restano inserimenti manuali e rifiutano formula uguale o downgrade. Call extra e recuperi sono distinti; il recupero sostituisce la call cancellata e conserva la quota e il Pay by Link originali. Riprogrammare aggiorna la stessa prenotazione senza consumare un'altra quota. Affiancamento include 5 call. | Test economici per upgrade futuro/effettivo e rifiuto di formule non crescenti; test route per importo e quota effettivi, riprogrammazione senza quota duplicata, recupero incluso/extra e recupero duplicato. `tests/test_sleep_economy.py tests/test_sleep_program_service.py -k 'current_financial_position_uses_upgrade or program_admin_and_followup_quota or recovery_replaces_cancelled_call or followup_notes_goals_and_published_guidance'`: **5 passati**. Blocco della call originaria durante la creazione del recupero per serializzare richieste concorrenti. |
| C12 · CHIUSO | Il report conta le call extra dagli appuntamenti (non dai movimenti), mantiene stabile il conteggio dei pagamenti originari anche dopo rimborsi successivi, e attribuisce incassi/rimborsi ai mesi delle rispettive date effettive. Il riepilogo mostra residuo ed eccedenza attuali sui percorsi della coorte selezionata; la provenienza dichiarata include anche i percorsi manuali senza mescolarli al denominatore delle conversioni call. | Definizioni esplicitate nell’interfaccia. `tests/test_sleep_economy.py`: **13 passati**, inclusi richieste/call/pagamento in mesi distinti, più movimenti per una call extra, rimborso nell’anno successivo, riconciliazione dei rimborsi storici, posizione residua e upgrade effettivo. Suite generale: **1.741 passati, 42 saltati**. |
| C13 · CHIUSO | La classificazione delle pagine sonno è definita una sola volta in `base.html` e riusata dal layout admin; include statistiche, creazione, dettaglio, follow-up, sorgenti e movimenti, quindi tutte ricevono il CSS admin e la sezione di navigazione sonno. `admin-azioni.js` viene incluso una sola volta da `admin_layout.html`; gli altri template admin non lo reincludono. | Regressione route su dashboard sonno, creazione diario e statistiche: CSS admin e script azioni presenti una volta ciascuno. `tests/test_sleep_program_service.py tests/test_app.py`: **422 passati**; `py_compile` e `git diff --check` superati. |
| C14 · CHIUSO | La palette scura copre il fondo pagina; il diario usa `internal-pages.css` anche nelle viste famiglia e mantiene un solo landmark `<main>`. Controllo manuale in Chrome della Dashboard Sonno e della vista famiglia: desktop a 1440 px e mobile a 390 × 844 px. Tema famiglia scuro; admin nel tema chiaro previsto dal layout. A 390 px le pagine non hanno overflow orizzontale (`innerWidth`, `clientWidth` e `scrollWidth` = 390); calendario, form e controlli famiglia sono leggibili. La tabella percorsi admin scorre lateralmente nel proprio contenitore (`scrollWidth` 760 px dentro 314 px), senza allargare la pagina. Restano validi i **38 test superati** in `tests/test_sleep_program_service.py` e gli indicatori di focus espliciti già presenti nel CSS. |
| C15 · CHIUSO | Il form carica tutte le anagrafiche attive e offre un filtro per nome/cognome; un errore di validazione conserva referente, bambini, formula, provenienza, date, importo, diario e domande selezionate. L’importo è richiesto in euro e convertito in centesimi lato server, accettando anche la virgola decimale. | Test di route con 251 anagrafiche: l’ultima voce è visibile, i valori restano selezionati dopo una data non valida e `123,45` viene salvato come `12345` centesimi. Regressione mirata rieseguita: `.venv/bin/pytest -q tests/test_sleep_program_service.py::test_manual_program_form_searches_all_people_and_preserves_values_after_validation_error` → **1 passed**. |
| C16 | `patient_cutover_preflight.py:57`: tabella `sleep_diary_revision` non aggiunta alle richieste della relativa revisione, benché creata in `migrations/versions/5e2a8c1d7b64_sleep_diary_revisions.py:15–35`. | Allineare il preflight e aggiungere caso schema incompleto. Verifiche su SQLite e PostgreSQL temporanei, con upgrade/downgrade protetti. |
| C17 · CHIUSO | Il parsing allineato e la validazione di riposini/risvegli ripetuti sono in `sleep_diary_form.py`; merge concorrente, metriche, calendario e domande restano nei rispettivi moduli di servizio. La route mantiene autenticazione, coordinamento transazionale e rendering HTTP. Le query del report sono filtrate per anno; i saldi dei percorsi sono caricati con una query batch invece di una query per percorso. | `tests/test_sleep_diary_form.py` verifica input disallineati, limiti, orari e attraversamento mezzanotte. `tests/test_sleep_economy.py` misura una query movimenti anche con più percorsi. Regressione mirata: **55 test superati**. Nessun refactoring globale introdotto. |

## P3 — Requisiti della roadmap già parziali o da completare

- **Punto 4 — codice chiuso, collaudo visivo ancora aperto**: bozze server-side riprendibili, copie indipendenti degli eventi comuni fra fratelli, selettore di tema e riepilogo notte/mattino sono implementati. La UI presenta scorciatoie a oggi, notte/mattino, indicazioni e progressi; disclaimer ripetuto vicino al form e messaggio esplicito sulle domande per la call. Le righe di riposino/risveglio partono vuote e si aggiungono su richiesta.
- **Configurazione — codice chiuso**: il modulo consente di modificare o rimuovere domande personalizzate per la singola fase; l'anteprima admin include struttura, dettaglio notturno, fine riposino, domande e indicazioni pubblicate. Domande standard selezionate dal codice, senza catalogo autonomo.
- **Pubblicazione controllata — implementata via configurazione runtime**: `SLEEP_FAMILY_APP_ENABLED=0` (anche `false`, `off` o `no`) chiude gli endpoint pubblici del diario senza disabilitare l'admin. Il valore predefinito è attivo; modificare la variabile ambiente e riavviare il servizio Render per sospendere o riaprire, senza creare un nuovo deploy.
- **Controlli rimasti**: i test automatici non sostituiscono il controllo manuale della resa a 390/1440 px, della navigazione da tastiera e della modalità scura in browser. Prima di usare link reali va eseguita la verifica visuale, oltre ai test di migrazione/concorrenza specifici del nuovo endpoint.

## Aspetti positivi verificati nel codice

- Protezione admin tramite login e CSRF sulle mutazioni esaminate, link condiviso con segreto hashato, isolamento dell'ID bambino e intestazioni privacy del diario e area admin. Le eccezioni temporali e concorrenti sono C01/C02, da non considerare già risolte.
- Domande standard componibili senza un catalogo admin autonomo, fasi datate, campi facoltativi, orari approssimativi, PDF amministrativo separato dal piano famiglia, unione degli intervalli statistici e denominatori per i dati incompleti.
- Persistenza delle preferenze avvisi admin, solo promemoria delle call, Calendar/Meet asincrono per call conoscitiva e retry quando il link non è disponibile; assenza di invio analytics diretto del diario.
- Le correzioni precedenti per caricamento del giorno odierno, rilevazione delle modifiche strutturali del form, stili privacy del diario/dashboard, reset promemoria, protezione del PDF precedente e blocco dei doppi invii del piano risultano presenti. C09 è una distinta lacuna di recupero dopo arresto.

## Aggiornamento delle correzioni

**Lavoro eseguito il 25 dicembre 2026.** Il codice è stato ricontrollato e sono stati applicati i seguenti interventi, con regressioni locali mirate:

- **C01 chiuso nel codice:** creazione di un diario attivo, link famiglia e riattivazione richiedono una scadenza futura. Link e sessioni sono respinti alla scadenza locale anche se il job non è ancora passato.
- **C02 corretto nel percorso di retry:** dopo il rollback vengono riacquisiti i controlli su link, diario e scadenza prima di continuare il merge.
- **C03 completato:** purge delle fasi/configurazioni del bambino; quando tutti i diari sono scaduti il percorso viene archiviato, mantenendo i record economici e rispettando le scadenze dei fratelli.
- **C05 corretto:** una collisione finale di unicità mantiene la bozza nel modulo e rende disponibile la versione salvata per il confronto.
- **C06 corretto:** movimenti chiamati da scheda percorso o call condividono il saldo, l’ordine dei lock è uniforme e la chiave idempotente evita duplicati da doppio invio. La migrazione `4f8d2a6c1b90` è additiva.
- **C07 corretto:** promemoria e nuove/riprogrammate call sono respinti quando percorso o diario non sono attivi o la scadenza è assente/passata.
- **C10 corretto:** attivazione e riattivazione inviano il link condiviso alla famiglia; programmazione follow-up accoda conferma email e sincronizzazione Calendar.
- **C12/C17 chiusi nel codice:** le call extra si contano dagli appuntamenti, i pagamenti restano una coorte distinta dai rimborsi, le query annuali sono filtrate e i saldi sono caricati in batch; parsing e validazione delle righe ripetute del diario sono estratti in un servizio testato.
- **C13 e C16 già presenti nel checkout attuale:** classificazione admin/script unico e preflight revisioni sono allineati; C16 ora include anche l’ultima migrazione.

**Prove eseguite in questa sessione:** 83 test mirati su diario, economia e promemoria; 109 test su migrazioni, modelli e regressioni integrate; 114 test sui flussi offerta/Nexi/PayPal; suite generale **1.698 passati, 40 saltati**. Dopo l’avvio del cluster PostgreSQL temporaneo sono passati anche **4 test** `test_patient_a2_postgres.py` e **57 test** `test_agenda_reservation.py`, inclusi casi concorrenti su due connessioni. Questi ultimi verificano la prenotazione agenda, non la race specifica revoca/chiusura del link famiglia: serve ancora una prova PostgreSQL dedicata a C02. Il controllo visuale di C14 a 390/1440 px è stato completato in Chrome; nessun invio reale, push o deploy è stato eseguito.

## Roadmap di correzione consigliata

1. **Accessi e dati:** C01–C04, C08 (allineare schema e lifecycle), test a data controllata e due connessioni.
2. **Salvataggi familiari:** C05 e controlli server-side; solo dopo, autosalvataggio e ripresa di punto 4.
3. **Economia:** C06, C11, C12; test di doppio click, concorrenza e riconciliazione.
4. **Agenda e invii:** C07, C09, C10; simulazione Calendar/SMTP, errori e retry verificabili.
5. **Interfaccia, migrazioni e manutenibilità:** C13–C17 e completamento P3, verifica visiva e accessibilità.
6. **Collaudo conclusivo:** suite generale aggiornata e spiegazione dei test saltati; migrazioni da database temporanei SQLite/PostgreSQL; due famiglie sintetiche e due caregiver simultanei; simulazione assenza rete, chiusura/proroga/riattivazione, rollback e retention. Nessuna chiamata a servizi reali in questi test. Prima di autorizzare il deploy, aggiornare i checkbox di `docs/DASHBOARD_SONNO_ROADMAP.md` alla luce dei risultati.

Le modifiche tecniche sono attuabili dal codice; non occorre importare pratiche pregresse, cambiare l'account admin unico, automatizzare upgrade, introdurre promemoria giornalieri o cambiare la conservazione dei backup. Eventuali ambiguità sulle definizioni commerciali (per esempio se contare come acquisto una pratica poi integralmente rimborsata) devono essere esplicite nel report, senza inventare condizioni contrattuali.
