# Roadmap di sviluppo e pubblicazione

## Rilascio Dashboard Sonno · 29 dicembre 2026

Il commit `ec4f487` è stato pubblicato su `codex/sito-completo` e distribuito sul servizio production con [deploy manuale Render](https://dashboard.render.com/web/srv-da5df23m8hqs73ca61eg/deploys/dep-dcpngld9fdbs73cd3a2g), concluso **Deploy succeeded | Live**. Entrambi i workflow GitHub Actions sono riusciti. Il pre-deploy ha completato preflight, `db upgrade`, `db check` e bootstrap admin; `db check` non ha rilevato nuove migrazioni da applicare.

Prima del deploy, Render mostrava un punto ripristinabile al 29 dicembre 2026, 09:54:56 (Europe/Rome), con finestra PITR di tre giorni. Il ripristino creerebbe un database separato da verificare prima di cambiare `DATABASE_URL`; il rollback applicativo possibile è al precedente commit live `787c96b`. Non è stato avviato alcun restore. Dopo il deploy, `/healthz` risponde `{"status":"ok"}` e `/admin/sonno/nuovo` reindirizza alla pagina di login per un visitatore anonimo. Non sono stati eseguiti accesso admin autenticato, email, Calendar o acquisti reali. Lo stato precedente descritto nelle sezioni sottostanti resta storico.

## Deploy in produzione di `787c96b` · 28 dicembre 2026

Il committente ha autorizzato il deploy di `787c96b` e le relative migrazioni, accettando che i controlli in produzione su admin, notifiche, Calendar e pagamenti restassero aperti. Il [deploy Render](https://dashboard.render.com/web/srv-da5df23m8hqs73ca61eg/deploys/dep-dcp93ami0phs73c84hl0) è riuscito. Il pre-deploy ha completato l’upgrade fino a `c3a9e5d7f102` e `db check` ha confermato che non ci sono operazioni di upgrade mancanti. I paragrafi seguenti descrivono lo stato precedente a questo rilascio.

Prima del deploy è stato verificato un punto di ripristino Render alle 17:29:59 italiane, con una finestra di tre giorni. La prova su PostgreSQL sintetico ha verificato il ripristino, l’upgrade e la risposta delle pagine pubbliche di `8824910` sullo schema migrato. Nessun ripristino del database operativo è stato avviato.

Sul dominio pubblico `/healthz` risponde `{"status":"ok"}`. Verificati in lettura gli orari dello studio e le FAQ, i nuovi testi della consulenza sonno, le istruzioni nel catalogo corsi e nell’Open Day, i manichini con feedback nel BLSD, le quote nella scheda Disostruzione e la durata di un’ora dei laboratori per l’infanzia e di svezzamento. I controlli operativi rimasti aperti sono da completare separatamente.

## Dashboard Sonno — 26 dicembre 2026

Il lavoro locale della Dashboard Sonno è documentato nella [roadmap dedicata](DASHBOARD_SONNO_ROADMAP.md), con le regressioni di accesso, vita del diario, conservazione, flussi admin e preflight. La chiusura tecnica dei punti non equivale a un rilascio: restano le verifiche di ambiente esplicitate nella roadmap dedicata. Nessun deploy o intervento sul dominio pubblico.


## Riepilogo di avvio via email — 22 dicembre 2026

Implementata in locale D-169. Il questionario invia il riepilogo alla famiglia
e mostra l’esito. La pratica conserva la dichiarazione e il registro email
permette il reinvio in caso di errore. Nessuna nuova migrazione o pubblicazione.

## Ripristino del feed Behold — 22 dicembre 2026

Ripristinato il widget Behold della homepage con il feed configurato in
precedenza. Gli iframe Google Maps restano rimossi e la mappa continua ad
aprirsi tramite i collegamenti espliciti. Decisione D-168.

## Condizioni sonno e scelta di avvio — versione locale del 21 dicembre

La scelta di avvio è raccolta nel questionario, con due opzioni esplicite prima
della scadenza e indicazione del periodo trascorso dopo i 14 giorni. Rimossa
la spunta specifica dal checkout. Aggiornati condizioni, email, PDF e ricevuta
della scelta. Archiviate le versioni storiche note e quella corrente; i nuovi
acquisti conservano testo e PDF individuale prima del gateway, senza successive
sovrascritture. Download dal dettaglio admin. Nuova migrazione `b126c0a12001`
successiva a `a026c0a12001`, non applicata ai database operativi. Nessun deploy.
Procedura e obbligo di aggiornare le copie in [SLEEP_TERMS.md](SLEEP_TERMS.md), D-167.

Verifiche: suite generale **1.584 passati, 40 saltati**; ulteriori **17 test
mirati** sullo stato finale includono la conservazione delle autorizzazioni legacy
senza inventare scadenze. Migrazioni e confronto schema SQLite passati, downgrade
con copie presenti bloccato. Questionario, tastiera, target touch da almeno 44 px,
scelte anticipata/attesa/periodo trascorso e ricevute verificati a 1440 e 390 px,
senza overflow. PDF generale di sei pagine renderizzato e controllato integralmente;
accenti verificati anche nel PDF individuale conservato. `git diff --check` superato.
Integrazioni simulate; nessun test PayPal live o intervento Calendar reale.

## Recesso online consulenza sonno — implementazione locale

Predisposta `/recesso-sonno`, collegata dalle condizioni, con controllo dei dati,
conferma esplicita, registrazione persistente, ricevuta scaricabile ed email.
Registro protetto `/admin/recessi-sonno`. Invii ripetuti dello stesso modulo non
duplicano la dichiarazione o le email. Esiti email incerti richiedono verifica,
senza retry automatico. La pagina non verifica l’identità e non modifica
pagamenti, prenotazioni o Calendar. Conservazione ordinaria del registro e
delle ricevute email: 24 mesi; documentazione per controversie da conservare
separatamente quando necessario. Nuova migrazione `a026c0a12001` successiva a
`f916c0a12001`, non applicata ai database operativi. Nessun deploy o invio reale.
Termini, PDF e copia immutabile restano in revisione secondo D-166.

Verifiche locali: suite generale **1.566 passati, 40 saltati** per i percorsi
dedicati non eseguiti da questa sessione; upgrade, controllo schema e protezione
del downgrade su SQLite passati. Flusso completo modulo/conferma/ricevuta/download
verificato a 1440 e 390 px con dati sintetici, senza overflow. Email simulate,
nessuna nuova prova PostgreSQL o PayPal live. `git diff --check` superato.

## Calendar dei corsi e degli incontri — implementazione locale

Creazione, modifica e rimozione degli eventi di corsi e incontri ora passano
dalla coda persistente, registrata insieme alla modifica principale. Le
operazioni sulla stessa pratica sono serializzate. Una risposta incerta
ferma anche le scritture successive fino alla verifica amministrativa.
Il recupero di un collegamento perso controlla tutte le pagine e i metadati
dell’evento. I collegamenti storici ambigui richiedono verifica manuale.
[Procedura, compatibilità e limiti](COURSE_CALENDAR.md), decisione D-165.

Suite integrale con PostgreSQL temporaneo, 1.582 test passati e cinque
skip per gli ambienti dedicati di backup assenti. Ulteriori 24 prove mirate
Calendar passate, incluso il testo amministrativo aggiunto dopo la suite.
Copertura globale 81,95% righe e 73,25% rami, quattordici moduli critici
conformi. Il modulo Calendar raggiunge 94,79% righe e 97,92% rami.
JavaScript, 84 test passati. Il gate agenda richiede ora 24 casi PostgreSQL.
Registro verificato a 390 e 1440 px, senza overflow mobile, con focus
visibile e pulsante di ripetizione alto 44 px.

Nessuna nuova migrazione per questa estensione. Il candidato completo
richiede comunque le revisioni precedenti fino a `f916c0a12001`.
Modifiche locali sul ramo completo, Calendar simulato, nessun deploy.
Restano email libere, verifica CI remota, collegamenti storici e collaudo
delle integrazioni, oltre ai rischi di sicurezza, privacy e recuperabilità
ancora aperti nei criteri di accettazione. Il 9/10 resta da raggiungere.

## Promemoria e comunicazioni del percorso nascita — implementazione locale

Estesa la coda persistente ai promemoria di appuntamenti, call sonno,
corsi, incontri del percorso nascita, open day e questionari. Registrate
nella transazione principale anche le conferme di adesione dopo l’open day
e gli avvisi di modifica degli incontri. [Regole e limiti](COURSE_NOTIFICATIONS.md#promemoria-e-comunicazioni-del-percorso-nascita).

Gli invii scaduti sono fermati. Un esito incerto richiede verifica con nota,
con possibilità di chiedere un nuovo tentativo dal registro. Conservate le
finestre esistenti e la separazione fra presenze, adesioni e destinatari.
Nuova migrazione `f916c0a12001`, successiva a `e816c0a12001`.

Suite integrale con PostgreSQL temporaneo, 1.543 test passati e cinque
skip per gli ambienti dedicati di backup assenti. Ulteriori 33 prove mirate
sui promemoria includono casi aggiunti dopo l’avvio della suite integrale.
Copertura cumulativa 81,84% righe e 72,94% rami. Tredici moduli critici
conformi, `scheduled_delivery.py` al 99,37% righe e 97,56% rami. JavaScript,
84 test passati. Migrazione e confronto schema PostgreSQL superati, oltre
alle prove di upgrade/downgrade su SQLite e alla concorrenza SQLite/PostgreSQL.
Il gate agenda ora richiede 23 casi PostgreSQL.

Verificato il registro a 390 e 1440 px, senza overflow, con pulsanti alti
44 px e focus visibile. Nessun deploy o invio operativo. L’intervento
successivo sopra copre Calendar dei corsi e degli incontri. Restano email
libere, collaudo remoto e gli
altri rischi di sicurezza e privacy indicati nei criteri di accettazione.
Il 9/10 resta da raggiungere.

## Recupero delle notifiche dei corsi — implementazione locale

Registrati gli invii nella transazione delle iscrizioni e dei pagamenti
verificati. Coperti conferme, avvisi allo studio, annullamenti, spostamenti,
aggiornamenti organizzativi selezionati, disdette D-159 e inviti personali
al recupero. [Elenco preciso e limiti](COURSE_NOTIFICATIONS.md).

Approvata D-163. Un invito con invio incerto mantiene i posti fino alla
scadenza originale di sette giorni. Disponibile la liberazione esplicita
della riserva dopo verifica. Nessun reinvio automatico dopo timeout.
Necessaria la migrazione `e816c0a12001` prima del rilascio.

La suite integrale con PostgreSQL temporaneo ha superato 1.519 test,
con cinque skip relativi agli ambienti dedicati di backup. Copertura
81,58% righe e 72,51% rami, dodici moduli critici conformi. JavaScript,
84 test passati. Migrazione e confronto schema PostgreSQL superati,
prove SQLite di upgrade/downgrade e protezione degli invii aperti presenti.
La pagina inviti è stata verificata a 1440 e 390 px, senza overflow e con
pulsanti alti 44 px. Ultimo caso aggiunto dopo questa suite, controllo della
pratica priva di email, collaudato con 112 regressioni mirate dei corsi
e delle migrazioni, tutte passate.

Il successivo intervento sopra copre i promemoria e le comunicazioni del
percorso nascita. Restano aperti la verifica CI remota e gli altri P0. Modifiche
locali con dati sintetici e servizi simulati, nessun invio o intervento
Calendar reale. Il 9/10 resta da raggiungere.

## Controlli continui del ramo completo — intervento successivo alle patch

Predisposti localmente i due workflow per i push a `codex/sito-completo`.
La copertura globale ora blocca il candidato sotto 81% righe o 71% rami
e rifiuta conteggi incoerenti. Questi minimi conservativi proteggono la
baseline. L’obiettivo complessivo resta 85% e 75%. [Politica e limiti](QUALITY_CI.md#copertura-complessiva).

Collaudo SQLite con integrazioni simulate sul codice aggiornato, 1.465 test
passati e 38 saltati per gli ambienti dedicati PostgreSQL e backup assenti.
In aggiunta, 60 verifiche mirate sui gate, incluso un test aggiunto dopo
l’avvio della suite integrale, e 84 test JavaScript passati. Copertura
81,30% righe e 72,05% rami, undici moduli critici conformi. Ruff bloccante,
verifica YAML e diff-check superati. Esecuzione remota da verificare dopo
la pubblicazione delle modifiche. Il 9/10 resta da raggiungere.

## Importazione pazienti · 17 dicembre 2026

Acquisite e verificate tutte le 367 righe dei quattro CSV su Mac e Render.
Anagrafiche da verificare, 216 telefoni utilizzabili e 7 coppie potenzialmente
duplicate per ambiente; conflitti conservati per la revisione successiva,
senza fusioni automatiche. [Evidenze e limiti](OPERATIONS.md#importazione-anagrafiche-csv--17-dicembre-2026).

## Pulizia dati di collaudo · 17 dicembre 2026

Completata sui database locale e Render per tutti i corsi, incontri e
appuntamenti confermati come sintetici, comprese call sonno e iscrizioni
collegate. Backup predisposti e conteggi finali verificati; nessun deploy o
intervento Calendar. [Evidenze e limiti di conservazione](OPERATIONS.md#pulizia-dati-di-collaudo--17-dicembre-2026).

## Allineamento testi corsi · 17 dicembre 2026

Completato nel sito completo il controllo di schede, catalogo, condizioni, moduli, riepiloghi ed email rispetto al listino e alle rinunce approvate. Corretti attesa telefonica, conferma automatica, prenotazioni BLS-D di gruppo, capienze, saldi e istruzioni di recupero. [Dettagli dei contenuti](CONTENT_AND_ASSETS.md#allineamento-dei-testi-dei-corsi--17-dicembre-2026). Verifiche locali con integrazioni simulate: 1.453 test Python passati, 38 saltati; 84 JavaScript passati; 115 regressioni mirate passate e controllo browser a 1440/390 px. Diff-check superato. Correzioni locali, rilascio da pianificare.

## Refactoring 0001–0012 — collaudo locale del 16 dicembre 2026

Serie adattata al ramo completo a partire da `3918807`. Nessun rilascio
o cambio sul sito pubblico. [Valutazione e limiti](REFACTOR_ACCEPTANCE.md),
[scelte tecniche](DECISIONS.md#d-160--manutenzione-dellagenda-e-consultazione-amministrativa)
e [verifiche operative](OPERATIONS.md#verifiche-tecniche-del-refactoring-del-16-dicembre-2026).

- Python 3.14 con coverage e integrazioni simulate, **1.487 test superati**
  senza esclusioni o salti nella suite raccolta. JavaScript **84 superati**.
  I 33 casi dei tre controlli PostgreSQL sono inclusi nel totale Python.
- Copertura complessiva dell’81,39% delle righe e del 72,13% dei rami.
  Tutti gli undici moduli controllati superano i minimi del 90% e del 75%.
  Restano da raggiungere gli obiettivi globali dell’85% e del 75%.
- Ruff ha superato i controlli bloccanti. La verifica estesa segnala 3.749
  rilievi da classificare. Bandit segnala 47 rilievi bassi, due medi e
  nessuno alto. I due medi riguardano il conteggio su tabelle interne
  del preflight e la lettura XML di report pytest generati nello stesso job.
- Dopo gli aggiornamenti di Werkzeug e Pillow, pip-audit non ha segnalato
  vulnerabilità note nelle 47 dipendenze risolte. Gitleaks non ha segnalato
  corrispondenze nella copia del candidato. La [scansione storica locale](REFACTOR_ACCEPTANCE.md#verifiche-p0-successive-alla-serie)
  ha individuato un vecchio token CSRF di sessione in un log e occorrenze nei
  test. Copie esterne, permessi, file esclusi e CI remota restano da verificare.
- La [coda delle notifiche](AGENDA_TRANSACTIONS.md) è implementata localmente
  per appuntamenti e call. Verificati recupero dopo interruzione, presa in
  carico concorrente ed esiti incerti. Per il rilascio serve la
  [migrazione d716c0a12001](OPERATIONS.md#recupero-delle-notifiche-agenda).
  Le successive estensioni locali per corsi e promemoria sono descritte
  nelle sezioni sopra. Non è stato eseguito alcun invio reale.
- La [panoramica corsi](ADMIN_DASHBOARD.md) include i posti riservati D-159
  con due query totali per 1, 10 o 40 edizioni. Le prove locali non
  certificano il punteggio 9/10 o la disponibilità al rilascio.


- 16 dicembre 2026. Allineati localmente i testi del percorso nascita a 9+1 e nominate Libreria Origami e Farmacia Russo. [Logo Origami da aggiungere](CONTENT_AND_ASSETS.md#collaborazioni-del-percorso-nascita--16-dicembre-2026). Verificati testi, modalità vetrina e layout a 1440/390 px.

## Gestione corsi e inviti di recupero — implementati localmente il 16 dicembre 2026

Nel ramo `codex/sito-completo` sono implementate le cinque sezioni Corsi, gli open day automatici con attesa e annullo personale, l’adesione nascita in attesa di calendario e l’associazione 9+1, incassi/correzioni e gli inviti [D-159](DECISIONS.md#d-159--recupero-dopo-rinuncia-completa-tramite-invito-alla-nuova-edizione).
Le nuove condizioni valgono solo per le future iscrizioni; Baby First Aid, crediti parziali e condizioni storiche restano separati. Corretta con regressioni sintetiche anche la propagazione indebita del credito parziale dopo rinuncia totale e ulteriore recupero.

Migrazioni additive `b416c0a12001` e `c516c0a12001` collaudate localmente. Ultimo pytest completo: **989 passati, 16 saltati**; JavaScript **84 passati**; gate PostgreSQL/migrazioni/preflight **53 passati**. Verifica visiva desktop/mobile e successivi test mirati riportati in [OPERATIONS](OPERATIONS.md#collaudo-locale-gestione-corsi-16-dicembre-2026). Nessun commit, push o deploy; revisione indipendente finale conclusa e unico rilievo corretto e ricontrollato; gate live di rilascio ancora necessari. La vetrina e i flussi distribuiti non sono aggiornati da questo lavoro.

## Punto 4 chiuso: privacy e banner del sito completo — 13 dicembre 2026

Allineato il ramo completo agli aggiornamenti approvati: testo generale sui
cookie, pulsanti «Accetta» verde azione e «Rifiuta» salvia chiaro, informativa
cookie dettagliata e preferenze modificabili anche dalla pagina privacy senza
misurare quella pagina. Conservate le informative su fatturazione, Academy e
percorso nascita. Eliminati i caricamenti automatici di mappe e feed Behold:
restano i collegamenti esterni volontari. [Comportamento e gate di configurazione](OPERATIONS.md#consenso-analytics).

Verificati rifiuto, accettazione, revoca con ricaricamento e tra schede, scadenza
e versione della scelta, storage bloccato e assenza di misurazione su pagine
private. **897 Python superati, 14 saltati; 82 JavaScript superati**;
`git diff --check` superato. Browser a 1440/390 px con Google simulato: nessun
tag prima della scelta, caricamento dopo accettazione, revoca dalla privacy
che scarica il tag anche nell’altra scheda, nessun overflow osservato.
Revisione indipendente conclusa dopo la regressione sulla revoca tra schede.
Nessuna raccolta Google reale, modifica di configurazione operativa o deploy
del sito completo compresi in questa chiusura.

## Svezzamento familiare D-151 — 13 dicembre 2026

Implementate nel ramo completo le quattro composizioni familiari, i posti
conteggiati sui bambini (massimo otto), i dati separati per bambino e le
riduzioni con ricalcolo e credito. Il credito è tracciato, utilizzabile una sola
volta nell’edizione immediatamente successiva; acconto effettivamente versato e
credito ricevuto sul saldo restano distinti. Ordini e condizioni storiche
preservati, nessun rimborso automatico. [Flusso amministrativo e casi particolari](SITE_MAP_AND_FLOWS.md#laboratorio-di-svezzamento-e-ricontatti-nel-sito-completo).

Verifiche finali: **893 Python superati, 14 saltati; 70 JavaScript superati;
2 gate PostgreSQL dedicati superati**, `git diff --check` superato. I gate
PostgreSQL comprendono la concorrenza sull’ultimo posto bambino e l’utilizzo
simultaneo dello stesso credito, oltre alle gare prenotazioni preesistenti.
Browser locale a 1440/390 px: campi due→uno→due bambini, dipendenze
svezzamento/allergie, quota 50/25/25 €, riduzione a 35/17/18 € e applicazione
del credito da 8 € al saldo dell’edizione successiva; nessun overflow osservato.
Revisione indipendente backend e frontend conclusa dopo le correzioni dei due
casi contabili di regressione. [Resoconto](superpowers/reviews/2026-12-13-weaning-families.md).

Database e integrazioni di prova isolati; server e cluster temporanei arrestati,
cluster PostgreSQL rimosso. Nessuna lettura di dati operativi, email reale,
Calendar reale, transazione reale o deploy. Le altre attività di rilascio
rimangono aperte. Questa implementazione non richiede nuove migrazioni oltre
a quelle già previste per il ramo completo.

## Pulizia del codice del sito completo — 13 dicembre 2026

Su richiesta del committente, modifiche locali precedenti salvate e inviate in
`908e2b4` su `codex/sito-completo`, poi revisione estesa al sito completo con
code-review, frontend-design e Superpowers. Rimossi codice scollegato e
duplicazioni; preservati flussi, importi, ordine dei lock, alias admin e testi
storici. [Perimetro ed esito delle due revisioni](superpowers/reviews/2026-12-13-code-cleanup.md).

Verifica finale: **857 test Python superati, 13 saltati; 69 JavaScript superati**,
`git diff --check` superato. Due controlli JavaScript sulla forma del sorgente
sono sostituiti da un controllo eseguibile di tutti gli hash admin e alias.
Controllo locale a 1440/390 px su homepage, pagina sonno, BLS-D e admin corsi;
conteggio della coppia verificato, nessun overflow orizzontale osservato.
Database sintetico in memoria, email e Calendar disabilitati. Vetrina esclusa,
nessun deploy o cambiamento alle integrazioni operative. I gate funzionali
già aperti restano tali.

## Preparazione Analytics — 12 dicembre 2026

Richiesta la configurazione già sulla vetrina ([D-158](DECISIONS.md#d-158--preparazione-analytics-già-sulla-vetrina)). Implementate e collaudate localmente le protezioni contro invio di URL privati e inizializzazione sulle pagine operative; account, proprietà e stream GA4 creati con il titolare scelto dal committente; impostazioni verificate nella console Google. [Identificativi, configurazione salvata e gate prima dell'attivazione](OPERATIONS.md#preparazione-ga4-per-la-vetrina--12-dicembre-2026). Nessuna raccolta reale o distribuzione eseguita. Verifica: **856 Python superati, 13 saltati; 70 JavaScript superati**, `git diff --check` superato. Browser a 1440/390 px: rifiuto, accettazione, revoca e pagina privata verificati con Google simulato, senza raccolta esterna.

## Correzioni della revisione completa — 12 dicembre 2026

Implementate localmente le correzioni approvate in [D-157](DECISIONS.md#d-157--verifiche-amministrative-e-correzioni-della-revisione-completa): verifica dei recapiti, quote manuali, conferma oltre capienza, compatibilità degli spostamenti e campi del secondo partecipante. Revisione indipendente del diff completata; corretto anche l’ordine dei lock nelle operazioni amministrative concorrenti.

Verifiche: **840 Python superati, 13 saltati nella suite generale; 8 PostgreSQL dedicati superati; 65 JavaScript superati**. Il gate PostgreSQL comprende anche la gara fra fusione e conferma di un iscritto. Otto skip generali sono coperti dal gate dedicato; restano cinque controlli che richiedono ambienti specifici di backup/PowerShell. Controllo visuale e funzionale a 1440/390 px su anagrafica, popup e moduli, compreso annullamento da tastiera; nessuna integrazione live usata.

La migrazione `a157c012d901` è verificata soltanto su database sintetici: applicazione al database operativo e deploy non eseguiti. Analytics non modificato. Restano aperti i requisiti commerciali e di rilascio già registrati nelle decisioni D-150–D-156; queste correzioni non costituiscono un GO del sito completo.

Precisazioni SEO del 12 dicembre applicate localmente: FAQ e condizioni sonno coerenti con D-156, acconto svezzamento con un bambino/due adulti allineato anche nei nuovi ordini, domicilio esplicitato come contatto manuale. Restano aperti gli altri requisiti di D-151. PageSpeed rinviato al sito completo e inserito nei [controlli finali](PRE_GO_LIVE_CHECKLIST.md#controlli-finali-del-sito-completo--12-dicembre-2026). Verifica dopo queste precisazioni: **845 Python superati, 13 saltati**, `git diff --check` superato e pagine controllate a 1440/390 px senza overflow. PDF sonno della versione precedente verificati separatamente.

## Gate attuali del sito completo — 11 dicembre 2026

La vetrina resta pubblica sul ramo compatibile. Le chiusure sotto riguardano il
perimetro espressamente verificato, senza GO o deploy del sito completo.
[Prove, candidata e limiti](OPERATIONS.md#chiusure-autonome-della-candidata--11-dicembre-2026).

| Punto | Stato aggiornato | Residuo |
|---|---|---|
| A1 — HTTPS e dominio | **Chiuso**: certificati apex/www emessi nel pannello, redirect e health pubblici verificati | Nessuno per questo controllo tecnico |
| A2 — configurazione e protezioni | Configurazione della vetrina verificata; ramo compatibile, auto-deploy disattivato; metadati e pagine private coperti nei test della candidata | Smoke della versione completa sul servizio dopo il suo rilascio |
| A3 — admin Pazienti 2.0 | Suite superata e collaudo sintetico locale a 1440/390 px: scheda, recapiti persistenti, pratica, archiviate, tastiera e logout/Indietro; test scadenza cookie aggiunto | Collaudo del futuro admin distribuito, senza presumere che GET su dati reali siano privi di scritture |
| A4 — flussi essenziali | **Open day verificato** su Render isolato: richiesta, login/conferma admin, stato e persona v2 persistiti, nessun invio duplicato, 2/2 email in Posta in arrivo. Promemoria e concorrenza già verificati nei rispettivi perimetri | Causa del vecchio episodio del 6 dicembre non identificata; smoke complessivo dopo rilascio, collegamenti effettivi della call e gateway |
| A5 — backup reali | **Backup reale Mac ripristinato e verificato**: copia del 10 dicembre, 32 tabelle/387 record confrontati, vincoli validati e temporanei rimossi; prove sintetiche Windows e monitor CI già superati | Stato corrente/DPAPI del PC Windows, continuità dopo stop/riavvio e PITR Render da riconfermare |
| A6 — contenuti e posta | **Posta tecnica verificata** verso la casella autorizzata: mittente, SPF/DKIM/DMARC, conferme e promemoria ricevuti in Posta in arrivo | Programma Baby First Aid e approvazioni professionali/materiali; recapito verso l'intero pubblico non garantito da una casella |
| C1 — integrità PostgreSQL | Prove locali e CI dedicate superate, incluse le tre gare tra prenotazioni pubbliche | Rilascio della protezione nel sito completo e controlli operativi successivi |
| C6 — SEO della candidata | Pagine sitemap controllate in full/showcase, corretta duplicazione del titolo open day; canonical/OG coerenti | Deploy, verifica degli URL pubblicati e successivi dati Search Console |
| C9 — processo tecnico | **CI PostgreSQL aggiunta e verde**, insieme a SQLite/JavaScript; revisione Standards/Spec senza difetti bloccanti | Protezione del branch e limiti distribuiti da valutare prima di scalare; nessuna modifica automatica all'infrastruttura |

Migrazioni da database nuovo e `db check` superati. CI candidata `4e33613`:
**816 Python + 8 PostgreSQL + 64 JavaScript superati**, più il restore Mac
sintetico e i test PowerShell: tutti i tredici skip della suite generale sono
coperti da esecuzioni dedicate. CI con tre job verdi, incluso il monitor su
Windows; restore completo degli script Windows provato con PowerShell su Mac.
PayPal sospeso, Calendar reale escluso e Nexi
non abilitato pubblicamente. Le proposte di evoluzione P1/P2 sottostanti non
sono automaticamente attività necessarie prima del GO.

## Evidenze recenti e cronologia

- 11 dicembre 2026, prosecuzione grill-me: PayPal riammesso per il sonno insieme a Nexi, accettando anche pagamento intero nella cassa PayPal ([D-153](DECISIONS.md#d-153--paypal-affianca-nexi-per-la-consulenza-sonno)); configurazione e collaudo da eseguire. Definiti link Meet distinti nei soli reminder ([D-154](DECISIONS.md#d-154--link-google-meet-delle-call-gratuite-nei-soli-promemoria)), gestione delle edizioni e criteri di pulizia ([D-155](DECISIONS.md#d-155--edizioni-al-lancio-materiali-e-pulizia-dei-sintetici)). [Revisione dei testi sonno avviata](CONTENT_AND_ASSETS.md#revisione-dei-testi-sonno--11-dicembre-2026), senza approvazione generale o pubblicazione.

- 11 dicembre 2026, backup reale Mac: su autorizzazione esplicita, ripristinata in PostgreSQL 18.4 isolato la copia del 10 dicembre ore 22:00. **32 tabelle, 387 record e contenuti COPY identici tramite hash**, zero vincoli non validati; schema `f4a2d9c61305`. Cluster/dump rimossi, backup originale invariato; nessun dato personale riportato, nessuna integrazione o servizio operativo contattato. Chiuso il restore Mac per questa copia; Windows/PITR e continuità restano distinti. [Metodo e limiti](OPERATIONS.md#ripristino-del-backup-reale-mac--11-dicembre-2026).

- 11 dicembre 2026, grill-me di rilascio: definite le nuove quote familiari e la capienza per bambini dello svezzamento ([D-151](DECISIONS.md#d-151--svezzamento-famiglie-capienza-e-riduzioni)); implementazione e collaudo ancora da eseguire. Preparata [bozza Baby First Aid per Selene](CONTENT_AND_ASSETS.md#baby-first-aid--bozza-per-selene-11-dicembre-2026), non approvata né pubblicata. Chiarita la sequenza Nexi/Calendar in [D-150](DECISIONS.md#d-150--chiarimenti-sul-percorso-di-rilascio-raccolti-nel-grill-me). Nessun cambiamento alla vetrina.

- 11 dicembre 2026, Nexi sandbox: sette operazioni HPP su copia isolata e sette notifiche HTTPS 200. Visa e 3DS positivo/negativo, annullamento e stati applicativi verificati; **anomalia Mastercard riprodotta** su entrambe le carte ufficiali, anche con `CARDS` esplicito. Causa non identificata, riferimenti per assistenza raccolti, nessuna segnalazione inviata. Non chiude lo smoke del checkout commerciale D-143 né autorizza incassi. Server/tunnel chiusi, vetrina `5fad654` invariata, Calendar disabilitato. [Evidenze, ordini e limiti](NEXI_SANDBOX.md#ricollaudo-isolato--11-dicembre-2026).

- 11 dicembre 2026, intervalli ordinari promemoria: probe isolato su Render completato in **3601,84 secondi reali**. Quattro controlli call a 15 minuti e prima esecuzione a 60 minuti per prestazioni e corsi/percorso nascita; **5/5 email in Posta in arrivo, 0 in Indesiderata**, nessun duplicato. Processo terminato automaticamente, vetrina e configurazione pubblica invariate, Calendar simulato. Verificato questo ciclo ordinario; continuità su più ore/giorni, ripresa dopo riavvio e avvio nel futuro servizio completo restano distinti. [Orari, metodo e limiti](OPERATIONS.md#intervalli-ordinari-dei-promemoria-su-render--1011-dicembre-2026).

- 10 dicembre 2026, recapito Hotmail: dopo la segnalazione del falso positivo in Outlook.com, con opzione di esclusione dei futuri messaggi deselezionata, **14/14 nuovi promemoria in Posta in arrivo e 0 in Indesiderata** (1 prestazione, 2 call, 1 BLS-D, 10 incontri nascita). Nuovo lotto distinto, 12 cicli automatici Render completati; nessuna modifica applicativa, DNS o deploy. Nel nuovo messaggio esaminato SCL: 1 e dest:I, autenticazione valida. Verifica chiusa per la casella autorizzata e il lotto osservato; consegna generale ai clienti e intervalli ordinari dello scheduler definitivo non certificati. Vetrina invariata e Calendar simulato. [Segnalazione, evidenze e limiti](OPERATIONS.md#nuovi-promemoria-in-posta-in-arrivo--10-dicembre-2026).

- 10 dicembre 2026, promemoria: corretti e collaudati localmente recupero degli invii, duplicati, confini temporali ed esclusioni. Successiva prova isolata nella Shell Render: 12 cicli automatici accelerati, 14 invii SMTP e **14/14 messaggi ricevuti** nella casella autorizzata (1 prestazione, 2 call sonno, 1 BLS-D, 10 incontri 9+1). Tutti in **Indesiderata**; SPF/DKIM/DMARC validi nel messaggio esaminato. Restano la consegna in Posta in arrivo e il decorso degli intervalli ordinari del processo definitivo. Vetrina invariata, scheduler pubblico disabilitato, database temporaneo in memoria e Calendar simulato. [Evidenze e limiti](OPERATIONS.md#ricezione-smtp-e-timer-isolato-su-render--10-dicembre-2026).

- 10 dicembre 2026: vetrina pubblica senza password ripristinata con release compatibile `5fad654` dal branch `codex/vetrina-compatibile`; evidenze del deploy in `215f491` sullo stesso branch. Il ramo completo resta separato. Nessun deploy del ramo completo è stato eseguito durante le verifiche locali successive.
- 10 dicembre 2026, verifica locale PostgreSQL 18: superate tre gare concorrenti tra POST pubblici (prestazione/prestazione, call/call, prestazione/call). Osservata attesa effettiva del lock PostgreSQL e una sola prenotazione salvata per coppia; l'altra richiesta riceve l'indisponibilità. Conferma open day dal modulo pubblico verificata su SQLite e PostgreSQL, con SMTP simulato sia riuscito sia fallito e secondo invio idempotente. Il difetto osservato online il 6 dicembre non è stato riprodotto: resta aperta la diagnosi di quell'episodio e la prova di ricezione reale. [Procedura e limiti](OPERATIONS.md#verifiche-isolate-del-10-dicembre-2026).
- 6 dicembre 2026, C1: aggiunti al ramo completo lock advisory transazionali PostgreSQL condivisi dai percorsi che prenotano, confermano o spostano prestazioni e call. Suite Python: 776 passed, 12 skipped. Le prove verificano chiamate applicative e chiavi condivise; la concorrenza end-to-end sul motore PostgreSQL resta da eseguire. Nessun deploy di questa correzione.
- 6 dicembre 2026, D-148, collaudo live parziale sul servizio protetto: richieste prestazione, call sonno, lista d'attesa e interesse open day registrati; corso test 9+1 creato per il 2028; prestazione confermata. Una richiesta open day sintetica è stata registrata ma resta `Nuova`; conferma e relativa email non sono riuscite. Email di prova precedenti ricevute solo in Indesiderata. Rilevato `STAGING_LIVE_INTEGRATIONS=true` contro il vincolo Calendar simulato; corretto a `false` e deploy protettivo riuscito. L'eventuale scrittura Calendar precedente non è stata verificata né ripulita. Test locale mirato reminder superato (1); timer e invio reminder SMTP live restano da verificare. Verifica anonima del dominio: HTTPS, redirect HTTP e `www` verso apex, `/healthz` 200, homepage 401 con Basic Auth, `robots.txt` blocca la scansione e header `X-Robots-Tag` noindex. Queste prove non confrontano lo stato certificati nel pannello Render né verificano canonical e link autenticati. Ripristino vetrina ancora da completare. [Registro e limiti](OPERATIONS.md#collaudo-temporaneo-sul-servizio-collegato-al-dominio--d-148).

- 29 novembre 2026. Sul dominio la FAQ ha risposto HTTP 200, `/robots.txt` e `/sitemap.xml` HTTP 404. Il ramo completo ora genera la sitemap delle pagine informative disponibili nella modalità attiva e la segnala nel robots.txt di produzione. Verifica locale dei canonical e dei riferimenti strutturati a Selene, allo studio e al servizio sonno. La verifica di indicizzazione e visibilità richiede il rilascio e dati successivi di Search Console.

- 29 novembre 2026. Revisione locale dei corsi completata su inserimenti manuali, lista d’attesa e condizioni accettate dalle coppie. Verificati 765 test Python e 64 JavaScript. Dodici prove richiedono ambienti dedicati PostgreSQL o PowerShell. I moduli di gruppo e le capienze admin sono stati controllati in Chrome a 1440 e 390 px.

- 28 novembre 2026. Listino e condizioni aggiornati nel sito completo in sviluppo locale. Per il rilascio è prevista la migrazione `f4a2d9c61305` per la scadenza del questionario. [Decisione commerciale D-147](DECISIONS.md#d-147--listino-e-condizioni-delle-nuove-prenotazioni-dal-28-novembre-2026).

- [ ] Prima della pubblicazione del sito completo, completare la [revisione dei testi dei corsi](CONTENT_AND_ASSETS.md#testi-dei-corsi-da-finalizzare).

- 27 novembre 2026, D-146. Disponibili in locale il menu dei laboratori, il registro dei ricontatti manuali, gli aggiornamenti delle allergie e la scelta di avvisare gli iscritti quando cambia un incontro.
- 27 novembre 2026, D-145. Implementati sul ramo completo i flussi corsi e i promemoria descritti nella [mappa dei flussi](SITE_MAP_AND_FLOWS.md#flusso-corsi-individuali). La migrazione `ce2711a90d04` è prevista per un futuro rilascio autorizzato.

- 19 novembre 2026, D-144: separate localmente le condizioni BLSD, laboratori e disostruzione, copiando il testo generale senza modifiche alle clausole. Elenco delle quattro attività e link dei moduli aggiornati; sonno invariato rispetto alla versione precedente a questo intervento. Nessuna pubblicazione o migrazione inclusa.

- 19 novembre 2026, D-143: predisposto Nexi come unico pagamento sul ramo completo. Prezzi per edizione ancora da fornire per BLSD, laboratori e percorso nascita; nuove credenziali assenti e checkout disabilitato di default. Disostruzione e sonno conservano gli importi approvati. Nessuna attivazione pubblica o migrazione reale. [Configurazione e limiti](OPERATIONS.md#predisposizione-nexi-per-il-sito-completo--d-143). Verifiche locali: 741 test Python superati, 12 saltati; 63 test JavaScript superati; pagine e campi admin controllati a 1440 e 390 px. Integrazioni simulate, nessuna richiesta al gateway.

- 19 novembre 2026: prova locale PayPal sonno con credenziali sandbox, database in memoria e integrazioni simulate. Anche la sessione dedicata Pay Later SDK v6 ha mostrato il pagamento in unica soluzione insieme alle rate; nessuna approvazione o acquisizione eseguita. Non soddisfa quindi il requisito di offrire esclusivamente le rate. [Procedura e limiti](OPERATIONS.md#prova-locale-paypal-sonno--19-novembre-2026).

- 19 novembre 2026, ramo del sito completo. Corrette le proposte di cambio orario, il recupero dei promemoria sonno dopo errore email e il cambio di persona in agenda. La riconciliazione degli acconti Nexi di prova protegge gli esiti definitivi quando il ritorno dal checkout e la notifica si sovrappongono.

- 18 novembre 2026, D-142, ramo del sito completo. Aggiunta la scelta facoltativa per le foto nel modulo di disostruzione con date disponibili.

Le decisioni sono registrate in [DECISIONS.md](DECISIONS.md) e le procedure in [OPERATIONS.md](OPERATIONS.md).

## Stato attuale: sito completo in sviluppo, vetrina pubblica online

- 18 novembre 2026, D-141: raccolta dati di fatturazione per prenotazioni individuali sul ramo del sito completo. Migrazione additiva aa481b2601fc; i dati delle pratiche precedenti restano facoltativi.

- 18 novembre 2026, D-140: aggiunto sul ramo `codex/sito-completo` il codice fiscale facoltativo per la nuova persona dal modulo appuntamenti admin. Comportamento in [SITE_MAP_AND_FLOWS.md](SITE_MAP_AND_FLOWS.md#flusso-prestazioni-sanitarie). Verifiche locali: 653 test Python superati, 12 saltati, 56 test JavaScript superati; integrazioni simulate, nessuna migrazione o pubblicazione.

- 18 novembre 2026, D-139: la vetrina resta pubblica e invariata; il lavoro corrente riguarda la finalizzazione del sito completo sul ramo dedicato. Regole vincolanti di separazione in [AGENTS.md](../AGENTS.md#branch-di-lavoro--disposizione-del-18-novembre-2026). Nessuna riattivazione pubblica di prenotazioni o pagamenti inclusa in questa disposizione.

- 17 novembre 2026, D-138: il committente conferma l'apertura pubblica e richiede una vetrina parallela senza prenotazioni di corsi, prestazioni o call sonno. Implementata localmente con raccolta interesse via email; versione completa conservata tramite configurazione. Deploy manuale autorizzato dal committente fino al punto 2 ed eseguito: commit `a502765`, Render Live il 17 novembre alle 21:30 circa (Europe/Rome). Vetrina osservata sul dominio; su successivo ordine del committente aggiunto esplicitamente `PUBLIC_SITE_MODE=showcase` nel pannello Render, con Save and deploy riuscito alle 21:41 circa. Altri parametri invariati. Riscontri HTTP e limiti in OPERATIONS.md. Procedura in [OPERATIONS.md](OPERATIONS.md#vetrina-pubblica-parallela--17-novembre-2026-d-138). Il riepilogo del 22 ottobre sottostante resta storico, non certifica la configurazione online attuale.

- Aggiornamento locale D-137, 14 novembre 2026: semplificata la raccolta delle dichiarazioni in disostruzione. Una sola spunta obbligatoria per condizioni e natura del corso; privacy come nota con link. Su scelta del committente resta una spunta facoltativa distinta per futuri laboratori e l'età del bambino, utilizzata solo con opt-in e rimovibile alla revoca. Prezzi e percorso Nexi invariati; nessuna migrazione. Verificato in locale; incluso nel deploy D-138 del 17 novembre.
- D-136, 14 novembre 2026: modalità Nexi di prova del corso attivata sullo staging Render su ordine del committente («configura»). Deploy `36ac840` Live, pulsante Nexi verificato sul dominio; password staging e autenticazione della notifica preservate. Nessuna nuova iscrizione o email creata dagli agenti nella verifica. Iscrizioni ed eventuali email di prova seguono database e configurazione dello staging; nessun pagamento reale o apertura pubblica. [Riscontro e istruzioni](NEXI_SANDBOX.md#collaudo-del-corso-sullo-staging-render-d-136).
- Aggiornamento locale D-135, 14 novembre 2026: nuovo percorso disostruzione con acconto 50% (17/30 €), conferma automatica dopo verifica Nexi, email e nominativi nella scheda corso. Condizioni aggiornate con preavviso sonno, perdita dell’acconto per assenza senza preavviso valido e quota singola 34 € se partecipa una sola persona della coppia (saldo 4 €). Nessuna attivazione reale o deploy implicito; [procedura e verifiche](NEXI_SANDBOX.md).

- Aggiornamento locale del 14 novembre 2026: Nexi sandbox esteso a disostruzione pediatrica e tagli sicuri, singolo 34 € e coppia 60 € (D-134). Sono preservate capienza, lista d'attesa e conferma manuale del posto; nessuna attivazione online. Evidenze in [NEXI_SANDBOX.md](NEXI_SANDBOX.md).
- Aggiornamento locale del 13 novembre 2026: collaudo Nexi HPP su copia temporanea isolata (D-133) completato per desktop/mobile, Visa, 3DS, ritorno e notifiche HTTPS. Anomalia su due Mastercard di test da chiarire con Nexi; evidenze e limiti in [NEXI_SANDBOX.md](NEXI_SANDBOX.md). Non cambia lo stato del dominio, non attiva Nexi sul sito operativo e non riapre PayPal.

## Candidata del 22 ottobre e piano di rilascio storico

Le verifiche e le fasi A–D che seguono descrivono la candidata di ottobre. Per la vetrina vale il rilascio D-138, per i nuovi acquisti valgono D-143 e D-147. [Evidenze del 22 ottobre](VERIFICHE_RILASCIO_2026-10-22.md)

- Il commit `3fe6033` è su `origin/main`; manual deploy confermato dal committente. Il ricontatto minimo è stato osservato sul servizio Render dopo il deploy.
- `https://scstudioinfermieristico.it` funziona e richiede ancora la password, secondo conferma del committente. `APP_ENV=staging`, `STAGING_AUTH_*` conservate e `PUBLIC_BASE_URL` sul dominio definitivo: il collegamento del dominio non è un GO pubblico.
- DNS OVH configurati e domini verificati su Render. Certificato apex emesso; ultimo stato esplicito di `www`: pending. Non dichiararlo risolto sulla sola conferma generale di funzionamento.
- Schema `e8b1c4d7a902`, preflight `cutover_gia_applicato` e validazione staging riferiti dal committente; validazione production riuscita con override temporaneo, non attivazione della produzione.
- Backup age e monitor a 72 ore installati su Mac e Windows; restore reale Windows riuscito. Riscontro del 13 novembre: Mac caricato, ultimo backup e monitor riusciti il 12 novembre alle 22:02 italiane; Windows non riverificato dopo le evidenze del 22 ottobre. Dettagli in [OPERATIONS.md](OPERATIONS.md#riscontro-locale-del-13-novembre-2026). Continuità, recupero fisico dopo stop/riavvio e restore del nuovo archivio reale Mac restano da documentare.
- PayPal sospeso fino a nuovo ordine. Sonno: bonifico e conferma manuale. Età in mesi obbligatoria, senza limite di ammissione. Ricontatti senza date: modulo minimo, non iscrizione.
- Non sono certificati tutti i flussi live, l'admin popolato sul nuovo dominio o il GO. Gli agenti non devono modificare Calendar reale (D-124).

## Come leggere il piano

P0 indica un requisito essenziale prima del pubblico; P1 uno sviluppo prioritario dopo il lancio, salvo un nuovo difetto effettivamente bloccante; P2 un miglioramento da valutare sui bisogni reali. Le attività future sono **proposte di lavoro**, non autorizzazioni a spesa, invii, scritture live, nuove integrazioni o deploy.

La gerarchia resta corsi → sonno → prestazioni. Non avviare redesign o nuove funzioni per ritardare il lancio. Il collegamento privato del dominio è completato secondo D-131; la data di apertura resta scelta del committente.

## Fase A — completare il collaudo sul dominio protetto

| ID | Priorità / stato | Prossimo passo | Criterio di chiusura / responsabilità |
|---|---|---|---|
| A1 | P0, parzialmente verificato | Chiudere certificato `www`, HTTPS e redirect verso apex | Da rete pubblica HTTPS risponde e `http` e `www` reindirizzano all'apex senza cicli osservati; manca il confronto dello stato dei certificati nel pannello Render. |
| A2 | P0, parzialmente verificato | Registrare configurazione e protezioni del dominio | Accesso anonimo alla homepage negato con `401` e challenge Basic Auth; `/healthz` `200`, `robots.txt` contiene `Disallow: /` e header `X-Robots-Tag: noindex, nofollow, noarchive`. Restano da verificare accesso autenticato, canonical/URL generati e configurazione non segreta sul pannello. |
| A3 | P0, da completare | Collaudare admin Pazienti 2.0 e sessioni sul dominio | Scheda/recapiti/pratiche, audit, consensi, archiviate in sola lettura, logout/Indietro, tastiera e mobile. Le route GET admin possono riconciliare dati: non aprirle assumendo assenza di scritture; preparare una prova sicura con il committente. |
| A4 | P0, parzialmente verificato | Chiudere flussi essenziali, non aggiungerne altri | Prestazioni, corsi singolo/coppia/capienza/attesa, open day e modulo nascita privato; sonno call → proposta → bonifico → questionario. I test locali sono superati; invii reali, email e stati live non vengono dichiarati collaudati senza prova. |
| A5 | P0 operativo, avviato | Completare evidenza di backup e recuperabilità | Verificare copie recenti e monitor distinti, esecuzioni ordinarie e restore isolato. Restore Windows attestato; nuovo archivio Mac e recupero fisico ancora da collaudare. Un controllo positivo non prova la continuità futura. |
| A6 | P0, da riconfermare | Confermare contenuti, posta e gestione richieste | Autorizzazioni dei materiali pubblicati e revisione professionale/legale già attestata nello storico; verificare mittente, recapito notifiche e SPF/DKIM/DMARC effettivi senza alterare i record della posta. Bonifico utilizzabile senza pubblicarne i dati nella documentazione. |

I test che richiedono scritture su Calendar reale restano sospesi. Per gli altri collaudi esterni servono piano, destinatari controllati e autorizzazione pertinente; dove il divieto impedisce la prova, registrare il limite e chiedere la decisione del committente. Non inventare test superati né aggirare il divieto.

## Fase B — apertura al pubblico, soltanto nel giorno scelto

| ID | Stato | Azione e criterio di uscita |
|---|---|---|
| B1 | Non autorizzato | GO esplicito sulla candidata, esiti della fase A e rischi residui. Preparare ritorno applicativo compatibile con lo schema: nessun downgrade o cancellazione dati automatici. |
| B2 | Da eseguire dopo GO | `APP_ENV=production`, mantenere `PUBLIC_BASE_URL=https://scstudioinfermieristico.it`, rimuovere `STAGING_AUTH_*` nel cutover concordato e ridistribuire. Non eliminare la Basic Auth restando staging. Login amministratore e protezioni delle route private restano attivi. |
| B3 | Da eseguire dopo B2 | Verificare accesso anonimo pubblico, admin protetto, cookie sicuri, canonical/OG/sitemap e URL email; indicizzabilità delle sole pagine pubbliche, nessuna pagina/token privato nei motori. |
| B4 | Da eseguire dopo B3 | Solo dopo HTTPS e canonical corretti valutare disattivazione del sottodominio Render, aggiornando eventuali riferimenti operativi. Monitorare errori, richieste, email e backup nelle prime 24–72 ore; nessuna attivazione automatica di analytics, campagna o PayPal. |

La checklist eseguibile è [PRE_GO_LIVE_CHECKLIST.md](PRE_GO_LIVE_CHECKLIST.md). La sola rimozione di una password non completa il rilascio. Il calendario di lancio non è imposto da questa roadmap.

## Fase C — P1 dopo la prima pubblicazione e stabilizzazione

Ordine proposto: integrità → gestione operativa → ottimizzazione della conversione → campagna.

| ID | Ambito | Sviluppo proposto | Verifica di completamento |
|---|---|---|---|
| C1 | P1, verificata localmente su PostgreSQL; rilascio da eseguire | Lock transazionali condivisi tra richieste prestazione, call e modifiche operative dello slot | Le tre combinazioni di prenotazione pubblica hanno superato la prova su PostgreSQL 18 isolato; una richiesta salvata e una respinta esplicitamente. Protezione presente nel lavoro locale del ramo completo, non distribuita. Le prove non certificano la concorrenza di tutte le operazioni admin o Calendar. |
| C2 | Operatività | Rendere ripetibili controlli backup/restore e aggiornamento IP autorizzati | Checklist mensile di restore, responsabilità assegnata, spazio/retention controllati; nessuna apertura `0.0.0.0/0`. Valutare separatamente una copia offline/immutabile, senza acquisti automatici. |
| C3 | Gestionale | Ridurre attriti reali di ricerca, filtri, stati e attività di ricontatto | Partire da casi osservati, garantire audit e persistenza prima delle notifiche; non ampliare cartella clinica o ruoli. |
| C4 | UI e accessibilità | Rifinire messaggi di errore/esito, focus, target touch, densità admin e coerenza delle CTA | Nessun passo ambiguo tra interesse e iscrizione; desktop 1440×900 e mobile 390×844, tastiera e contrasto verificati. Riutilizzare i token e i componenti del brand. |
| C5 | Foto e prestazioni | Ottimizzare peso/dimensioni immagini, ritagli mobile, caricamento e stabilità del layout | Confronto prima/dopo su pagine principali; preservare fotografie reali e qualità, niente stock o redesign generalizzato. |
| C6 | SEO e presentazione | Rifinire anteprime social, titoli, descrizioni e dati strutturati | URL canonici e dati coerenti per pagina; nessuna indicizzazione admin/token. Attivare gli strumenti di indicizzazione soltanto dopo il pubblico. |
| C7 | Misurazione e funnel | Misurare corsi, call, prestazioni e aziende, poi correggere i punti di abbandono | Piano eventi con consenso verificato, baseline definita, nessun dato sanitario negli eventi. L'eventuale attivazione di GA4/Meta richiede autorizzazione separata. |
| C8 | Campagna sonno | Preparare un test limitato con capacità operativa sostenibile | Dominio pubblico stabile, misurazione consentita, creatività e budget riconfermati; nessuna spesa o pubblicazione automatica. Testimonianze solo reali e autorizzate. |
| C9 | Processo tecnico | Revisione delle modifiche e protezione del branch; limiti distribuiti prima di scalare | Verificare prima di aumentare worker/istanze; nessuna nuova infrastruttura senza necessità osservata e costo autorizzato. |

## Fase D — P2, solo dopo verifica del bisogno

- Nuove funzioni Pazienti, cartella infermieristica, allegati clinici, ruoli/multiaccount: analisi dedicata di privacy, accessi, backup e audit prima di progettare.
- Automazioni di follow-up e promemoria: prima capire il carico manuale reale, poi definire destinatari, consensi e gestione errori.
- Nuove landing, materiali social e ampliamenti dei servizi: valutare domanda e capacità, conservare la gerarchia commerciale.
- Evoluzione estetica più ampia: solo su problemi osservati, senza cambiare implicitamente prezzi, flussi o regole di capienza.
- Eventuali rateizzazioni e pagamenti aggiuntivi: decisione separata, non inclusa nel percorso minimo.

**PayPal rimane sospeso fino a nuovo ordine**, anche dopo il completamento delle fasi A–C. Nessuna data automatica di ripresa. Le condizioni o proposte storiche non ne attestano l'attivazione.

## Storico e regole di avanzamento

I vecchi step 1–20 e la riconciliazione PR #16 restano riferimenti storici nei documenti datati e nella storia Git, non una seconda coda di priorità. D-123 resta la priorità di lancio; D-124 vieta scritture Calendar reali; D-125 accetta temporaneamente la concorrenza; D-128–D-129 descrivono backup e monitor; D-130 fissa ricontatto ed età sonno; D-131 distingue dominio privato e pubblico; D-132 disciplina questa roadmap.

Una voce cambia stato soltanto con evidenza datata e perimetro esplicito. Conferma del committente, verifica diretta, test locale e CI non sono equivalenti. Aggiornare la fonte competente e collegarla dagli altri Markdown, senza riscrivere i documenti storici come attestazioni correnti.
