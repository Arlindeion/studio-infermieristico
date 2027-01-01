# Operatività tecnica

## Condizioni sonno e copie accettate — 21 dicembre 2026

Prima del rilascio del nuovo flusso applicare la migrazione `b126c0a12001`,
successiva a `a026c0a12001`, secondo le consuete protezioni operative. Non
retrodatare né ricostruire snapshot individuali di pratiche reali precedenti.
Per aggiornamenti futuri di testo, dichiarazioni, archivio e PDF applicare
[SLEEP_TERMS.md](SLEEP_TERMS.md), fonte competente del vincolo sulle copie.
Questa implementazione locale non ha migrato dati operativi né attivato gateway.

## Importazione anagrafiche CSV — 17 dicembre 2026

Su richiesta esplicita, importate tutte le 367 righe dei quattro export forniti
dal committente nei database Mac e Render tramite ORM, senza avviare
l'applicazione o chiamare email e Calendar. Verifica dopo il commit, su nuova
sessione: 367 anagrafiche attive e da verificare, 367 note con i campi originali
e 216 recapiti telefonici utilizzabili per ciascun ambiente. Le 7 coppie con
nome o telefono coincidente restano separate; anche le due righe identiche
sono state acquisite per la successiva revisione richiesta dal committente.
131 righe non hanno contatti e 20 presentano contatti ambigui o non validi,
conservati nelle note senza attribuirli automaticamente al paziente.

Il nome completo è conservato senza dedurre la separazione nome/cognome;
l'età non è stata trasformata in data di nascita. Medico, associazioni e
ultima attività restano dati di origine nelle note, senza creare pratiche o
consensi. Le note generali del paziente non sono ancora visualizzate dalla
scheda attuale: il dettaglio resta nel database e nei CSV originali.

Sul Mac il database era ancora alla revisione `d91e6b4f2a30`: dopo un backup
con permessi riservati sono state applicate le migrazioni esistenti fino a
`d716c0a12001`, con contesto Flask isolato privo di integrazioni. Controllo
finale SQLite: integrità valida, nessuna violazione delle chiavi esterne.
Nessuna migrazione Render o distribuzione. Riepilogo privato delle anomalie,
identificativi e backup locali in `instance/patient-import-20261217/`, esclusa
da Git; nessun dato identificativo riportato nella documentazione.

## Pulizia dati di collaudo — 17 dicembre 2026

Eseguita su richiesta esplicita del committente su entrambi i database, con
conferma separata dei record privi di etichetta test. Operazioni SQLAlchemy ORM
dirette, senza avviare l'applicazione, inviare email o chiamare Calendar.

- Mac: rimossi i tre appuntamenti presenti e i collegamenti operativi
  pertinenti (quattro attività, quindici note e una email registrata).
  Corsi, iscrizioni, call e incontri erano già assenti. Backup SQLite precedente
  alla pulizia conservato in `instance/cleanup-backups/`, escluso da Git e con
  accesso limitato al proprietario; integrità verificata. Dopo la pulizia:
  `integrity_check=ok`, nessuna violazione delle chiavi esterne.
- Render: rimossi cinque corsi, un percorso nascita con dieci incontri,
  sei richieste/iscrizioni, quattro appuntamenti e sette call sonno; rimossi
  anche tre questionari, un tentativo di pagamento sandbox e i collegamenti
  operativi pertinenti (tre attività, una nota, tre collegamenti persona e
  cinquantanove email registrate). Nessun tentativo Nexi production coinvolto.
  Prima dell'operazione è stata completata l'esportazione logica Render del
  17 dicembre alle 09:00 UTC, disponibile in Recovery per almeno sette giorni;
  verificata anche la disponibilità del ripristino degli ultimi tre giorni.
  Nessun ripristino di produzione eseguito.

La transazione Render ha verificato che tutti i record estranei ai bersagli
restassero invariati, inclusi anagrafiche e registri storici. Una nuova
connessione dopo il commit ha confermato zero corsi, percorsi, incontri,
iscrizioni, appuntamenti, call e questionari. Nessun deploy, modifica alle
integrazioni o intervento sul Calendar operativo. I backup e lo storico non
sono stati ripuliti dei dati sintetici.

## Svezzamento familiare — 13 dicembre 2026

Sul ramo completo, composizione corrente, storico delle riduzioni e utilizzo
dei crediti sono salvati nel JSON `IscrizioneCorso.dati_extra`. Questa funzione
non richiede una nuova migrazione: restano da applicare al futuro rilascio le
migrazioni già documentate. Gli ordini storici non sono convertiti né ricalcolati;
le nuove condizioni hanno versione `2026-12-13`.

Gli importi previsti, gli acconti realmente versati e i crediti ricevuti sul
saldo sono distinti. Un acconto pubblico viene registrato soltanto dal callback
Nexi verificato; nei manuali dipende dalla modalità indicata dall’admin. Le
operazioni di riduzione e credito acquisiscono prima i lock sulle edizioni,
poi sulle iscrizioni, e aggiornano fonte e destinazione nella stessa transazione.
Non viene invocata alcuna API di rimborso o Calendar per le riduzioni/crediti.
Gli importi eccedenti di un saldo già pagato richiedono verifica amministrativa,
senza dedurre una nuova politica di rimborso.

Il gate opzionale `tests/test_weaning_families_postgres.py` usa esclusivamente
`BOOKING_TEST_DATABASE_URL` dedicata e schemi sintetici temporanei. Copre la gara
sull’ultimo posto bambino e l’utilizzo concorrente dello stesso credito.
Prove applicative in `tests/test_weaning_families.py`; regole operative nella
[mappa dei flussi](SITE_MAP_AND_FLOWS.md#laboratorio-di-svezzamento-e-ricontatti-nel-sito-completo).

Revisione documentale: 22 ottobre 2026. Le evidenze esterne mantengono la propria data e non dimostrano da sole lo stato corrente dei pannelli.

## Chiusure autonome della candidata — 11 dicembre 2026

Lavoro sul solo ramo `codex/sito-completo`, candidata `4e33613`. Nessun deploy
del ramo completo. Modifiche: gate PostgreSQL nella CI, test di accettazione
SEO/sessione e probe open day ripetibile. La logica applicativa di prenotazione
e conferma è invariata rispetto a `1dc1e4a`; cambia soltanto il titolo HTML
della pagina open day, prima duplicato con la presentazione del percorso.

### Dominio e servizio pubblico

Pannello Render, sezione Custom Domains: apex `scstudioinfermieristico.it` e
`www.scstudioinfermieristico.it` entrambi **Verified / Certificate Issued**;
`www` indicato come redirect verso apex. Verifica da rete pubblica con
validazione TLS: HTTP apex e HTTPS `www` terminano su HTTPS apex con 200;
`/healthz` risponde 200. Chiusa la verifica tecnica A1 dei certificati e dei
redirect. Branch del servizio `codex/vetrina-compatibile`, Auto-Deploy Off,
PR Previews Off, health check `/healthz`. Nessuna impostazione modificata.
Shell: release `5fad654`, `PUBLIC_SITE_MODE=showcase`, `APP_ENV=production`,
`DISABLE_SCHEDULER=true`, `STAGING_LIVE_INTEGRATIONS=false`.

### Open day: richiesta, conferma e ricezione

`scripts/qa_open_day_confirmation.py` richiede un checkout separato esattamente
a `1dc1e4a91a8eb6ba65af39a15efa7d6b8957ff32`. Il file del probe va copiato fuori
dal checkout prima di selezionare quella revisione. Default SMTP soppresso;
`--send-live` abilita il solo trasporto SMTP ereditato, con destinatario e
notifica admin vincolati alla casella autorizzata, limite di quattro invii.

Eseguito nella Shell Render alle 04:03 circa, Europe/Rome: SQLite in memoria
verificato prima della creazione dello schema, identità sintetiche e open day
del 18 aprile 2028. Calendar sostituito da assenza di servizio, anche per la
lettura dell'agenda admin; integrazioni live disabilitate. Nexi-only attivo,
gateway disabilitato: l'open day gratuito non richiede un pagamento.

Attraversati POST pubblico con CSRF → record `Nuova` → login admin con
credenziale temporanea → POST conferma → pagina admin → rilettura persistita
`Confermato`, con collegamento alla persona v2. Secondo POST: nessuna seconda
conferma email. Esito **PASS**, due invii SMTP, due esiti registrati e nessun
errore email. Mail: ricerca `QA-OPEN-DAY-20261211`, **2/2 messaggi in Posta in
arrivo**, notifica «Nuova iscrizione corso» e «Posto confermato»; **0 in
Indesiderata**. Nessuna modifica al database operativo.

Chiusa la prova del flusso open day per questa versione in ambiente isolato
su Render con SMTP reale. Non è stata identificata la causa del record
operativo rimasto `Nuova` il 6 dicembre, né modificato quel record. Il probe
non espone un server completo sul dominio pubblico e non attesta quel rilascio.

### Admin, sessione e SEO della candidata

Server temporaneo su solo `127.0.0.1`, SQLite in memoria, Calendar simulato e
SMTP soppresso. Browser a **1440×900 e 390×844**: login, elenco e scheda paziente,
recapito e pratica collegata. Modificato il telefono sintetico dal modulo,
osservati esito e voce «Scheda aggiornata», ricaricata la scheda e verificata
persistenza senza perdita della pratica. Da mobile: freccia destra nei tab
seleziona Anagrafica; filtro Archiviate espone «Apri in sola lettura» e la
scheda archiviata non espone il salvataggio. Logout → Indietro → ricarica
richiedono nuovamente il login. Scheda senza overflow globale alle due
larghezze osservate. Server di prova arrestato al termine.

`tests/test_release_acceptance.py` aggiunge la scadenza della firma del cookie
oltre i 60 minuti con la stessa cookie jar (nessuna cancellazione preventiva)
e la protezione no-store; la fixture conserva un contesto applicativo esterno,
quindi il test svuota il solo utente memorizzato in `g` per riprodurre una nuova
richiesta reale. Verificate tutte le pagine della sitemap nelle due modalità:
un h1, titolo e descrizione non vuoti e distinti, canonical e OG coerenti.
Individuato e corretto il titolo duplicato dell'open day; ora è «Open day
gratuito · Accompagnamento alla nascita | S.C. Studio Infermieristico».
Nessuna variazione al contenuto visibile, ai prezzi o ai flussi.

Queste prove integrano la suite su audit/consensi/archiviate; non attestano un
collaudo dell'admin popolato sul futuro dominio completo, né un audit esaustivo
di accessibilità o contrasto.

### Migrazioni, PostgreSQL, CI e revisione

- Database SQLite nuovo e usa e getta: catena completa `flask db upgrade` fino
  a `f4a2d9c61305` e `flask db check` riusciti, nessuna divergenza dai modelli.
- PostgreSQL 18.4 locale temporaneo, solo socket Unix: **8 test superati**
  (PAZ-A1, PAZ-A2, prenotazioni simultanee e conferma open day). Cluster
  arrestato al termine. Nessun uso di `DATABASE_URL` operativo.
- [CI della candidata 4e33613](https://github.com/Arlindeion/studio-infermieristico/actions/runs/48702770544):
  entrambi i job **success**. SQLite **816 passed, 13 skipped**, JavaScript
  **64 passed**; job PostgreSQL separato **8 passed**, con servizio PostgreSQL
  18 usa e getta. Gli otto skip PostgreSQL della suite generale sono quindi
  coperti dal job dedicato. Dei cinque altri skip, tre richiedono PowerShell,
  uno il restore Windows con tool nativi e uno il restore Mac con PostgreSQL.
- Restore Mac eseguito separatamente con il test opt-in
  `test_real_crypto_and_restore_on_disposable_postgres`: **1 passed**. Cluster
  PostgreSQL 18.4 temporaneo su solo socket Unix, due database usa e getta e due
  record sintetici. Eseguiti dump, cifratura age, verifica dell'archivio,
  decifratura, ripristino e confronto esatto dei due record; la corruzione del
  cifrato viene rifiutata. Cluster arrestato. Nessun backup operativo aperto e
  nessuna credenziale reale utilizzata. Questa prova non aggiorna l'evidenza
  del restore dei dati reali.
- Il workflow mantiene i trigger PR/manuale: nessun deploy, protezione del
  branch o infrastruttura operativa modificati. La compilazione comprende ora
  anche gli script di QA.
- [CI d90af6e](https://github.com/Arlindeion/studio-infermieristico/actions/runs/48703882714):
  aggiunto il job `windows-backup-monitor`, eseguito con esito **success** sul
  runner Windows e PowerShell preinstallato. Tre casi verificano successo,
  fallimento del backup e assenza di un nuovo successo: il segnale viene
  emesso soltanto nel primo caso e il codice d'uscita è preservato. Backup e
  notificatore sono sintetici in directory temporanee, senza endpoint reali,
  DPAPI o bypass delle policy. Questo copre i tre skip del wrapper; il job
  esclude intenzionalmente il test completo di restore con PostgreSQL.
  Esito del file selezionato: **5 passed, 1 deselected** (due controlli statici
  e tre prove eseguibili del wrapper). Anche i job regressions e
  postgres-regressions di questa seconda CI sono terminati con **success**.
- Suite completa `tests/test_windows_backup.py` eseguita separatamente:
  **6 passed** in 5,31 s, incluso il restore. PowerShell 7.7.1 portabile
  ufficiale scaricato in `/private/tmp`, digest SHA-256 confrontato con quello
  dell'asset GitHub Microsoft, nessuna installazione di sistema o dipendenza
  applicativa nuova. Su macOS: PostgreSQL 18.4 temporaneo su socket Unix, due
  database e due record sintetici; i nomi `pg_dump.exe`/`pg_restore.exe` sono
  collegamenti ai binari locali, in una cartella temporanea. La prova attraversa
  dump, cifratura, restore e confronto dei dati, lock concorrente, errori dei
  tool e archivi corrotti secondo la suite esistente. Cluster arrestato.
  Non certifica DPAPI, Windows PowerShell 5.1, Task Scheduler o restore del PC
  operativo: il restore completo è provato con PowerShell su Mac, il wrapper
  del monitor anche sul runner Windows. Nessun dato o backup reale utilizzato.
  I tredici skip della suite generale sono quindi tutti coperti da esecuzioni
  dedicate: otto PostgreSQL, quattro runtime PowerShell e uno restore Mac.
- Code Review separata Standards/Spec sul diff `1dc1e4a...4e33613` e successiva
  revisione Standards del job Windows `4e33613..d90af6e`: nessun
  difetto bloccante rilevato. Preservati i limiti A3, A4 e C9: prova locale non
  equivale a rilascio completo, SMTP non equivale a ricezione e CI non equivale
  a protezione del branch. `git diff --check` superato.

### Residui che queste prove non possono chiudere

Restano il GO e il deploy completo con migrazioni operative; il collaudo del
servizio completo dopo il rilascio; backup/restore dei dati reali Mac e Windows
e relativa continuità; contenuti e condizioni da approvare professionalmente
(programma Baby First Aid, autorizzazioni dei materiali); configurazione e
abilitazione contrattuale Nexi e anomalia Mastercard sandbox ancora documentata
in NEXI_SANDBOX.md. Non sono state lette copie o credenziali reali per tentare
di chiudere questi punti. Calendar reale e incassi restano esclusi. Le proposte
P1/P2 su nuove funzioni, campagna e infrastruttura non diventano gate del lancio
senza una necessità osservata o una decisione specifica.

## Intervalli ordinari dei promemoria su Render — 10–11 dicembre 2026

Probe `scripts/qa_reminder_delivery.py` del commit `d561e45`, opzione
`--ordinary-intervals --send-live`, eseguito nella Shell del servizio Render
esistente su copia temporanea del codice applicativo `f523c42`. Identificativo
del lotto: `QA-ORD-20261210-d561e45`. Le registrazioni dei tre job vengono lette
dal sorgente applicativo tramite AST, mantenendo wrapper e opzioni originali:
nessun intervallo ridotto, esecuzione immediata o anticipo di `next_run_time`.

Avvio alle **23:29:15 del 10 dicembre**, conclusione alle **00:29:17 circa
dell'11 dicembre**, Europe/Rome. Durata misurata: **3601,84 secondi**.

| Job | Intervallo ordinario | Scadenze effettivamente eseguite, Europe/Rome |
|---|---|---|
| Call sonno | 15 minuti | 23:44:15, 23:59:15 del 10 dicembre; 00:14:15, 00:29:15 dell'11 dicembre |
| Prestazioni | 60 minuti | 00:29:15 dell'11 dicembre |
| Corsi e percorso nascita, nel wrapper richieste | 60 minuti | 00:29:15 dell'11 dicembre |

Il primo controllo call ha completato i due invii a 901,22 secondi dall'avvio;
i successivi controlli non li hanno duplicati. La prestazione è stata inviata
nel controllo orario completato a 3600,71 secondi; corso e incontro nascita
nel controllo completato a 3601,83 secondi. Esito finale **PASS**, quattro
esecuzioni call e una per ciascun job orario, **5 invii e 5 esiti persistiti**.
Il processo si è arrestato automaticamente; verificata successivamente anche
l'assenza del probe tra i processi attivi.

Ricezione diretta in Mail nella sola casella autorizzata: **5/5 messaggi in
Posta in arrivo**, ricerca del marker in Indesiderata **0 risultati**:
due call sintetiche (una a 24 ore e una a 2 ore), una prestazione, un BLS-D e
il primo incontro nascita 9+1. Nessuno spostamento manuale dei nuovi messaggi.
Gli altri nove incontri erano fuori scadenza in questa prova; il precedente
lotto accelerato documenta la ricezione di tutti e dieci gli incontri.

Date applicative simulate nel 2028 e congelate, orologio dello scheduler reale.
Database SQLite esclusivamente in memoria, Calendar simulato con accesso
vietato, invii vincolati alla casella autorizzata e limite massimo di cinque.
Un solo worker serializza l'accesso a SQLite nel probe: questa prova non
certifica la concorrenza del processo distribuito. Riconciliazione Calendar,
manutenzione giornaliera e questionari sono esclusi. La prova attesta quattro
ricorrenze a 15 minuti e la prima scadenza a 60 minuti; non la continuità su
più ore/giorni, la ripresa dopo riavvio o l'avvio automatico nel servizio
definitivo del sito completo.

Verifica finale: vetrina pubblica accessibile senza password;
`PUBLIC_SITE_MODE=showcase`, `APP_ENV=production`, `DISABLE_SCHEDULER=true`,
`STAGING_LIVE_INTEGRATIONS=false`. Nessun deploy, cambio di variabili del
servizio, accesso al database operativo o costo aggiunto. Prima dell'avvio:
**35 test promemoria superati** in 19,64 s, probe accelerato con SMTP soppresso
**PASS** su 12 cicli/14 consegne simulate, compilazione Python e
`git diff --check` superati. Chiusura documentale senza ulteriori modifiche
applicative.

## Nuovi promemoria in Posta in arrivo — 10 dicembre 2026

Dopo l'accesso Outlook.com completato dal titolare, segnalato il solo messaggio
sintetico `Recapito 2028 C` tramite **Non indesiderato**. Nella conferma è stata
**deselezionata** l'opzione «Non inviare mai messaggi futuri da [mittente] alla
cartella Posta indesiderata». Outlook ha mostrato «Segnalato come non
indesiderato»; il precedente messaggio segnalato è stato spostato dal servizio.
Non aggiunti mittenti attendibili o regole di spostamento. Lo spostamento di
quel messaggio precedente non viene contato come una nuova consegna riuscita.

Ripetuto successivamente il probe isolato nella Shell Render con identificativo
distinto `QA-INBOX-20261210-R1`, stessa revisione applicativa `f523c42`, stessi
contenuti e intestazioni del primo lotto (nessuna correzione applicativa).
Tra le 23:22:13 e le 23:22:37 circa, Europe/Rome: **12 cicli automatici,
14 invii, esito PASS**, timer terminato. Record solo nel 2028, SQLite in memoria,
Calendar simulato, destinatario esclusivo la casella autorizzata. La copia
temporanea del probe cambia soltanto il marker rispetto al collaudo precedente.

Verifica diretta della ricezione: **14/14 nuovi messaggi in Posta in arrivo**,
ricerca dello stesso marker in Indesiderata **0 risultati**. Il conteggio e
l'elenco completo sono stati rilevati in Mail; Outlook.com mostra anch'esso
i nuovi messaggi con cartella «Posta in arrivo». Copertura: 1 prestazione,
2 call sonno (24 e 2 ore), 1 BLS-D e tutti i 10 incontri nascita 9+1. Nessuno
dei nuovi messaggi è stato spostato manualmente o segnalato individualmente.

Nel sorgente del nuovo promemoria dell'incontro 10/10: SPF/DKIM/DMARC e
autenticazione composita validi, **SCL: 1** e **dest:I**, rispetto a SCL: 5 e
dest:J della precedente variante C. I due messaggi esaminati usano lo stesso
IP di uscita OVH; la consegna riuscita è avvenuta senza cambiare provider o
distribuire nuovo codice. Queste evidenze attestano il miglioramento dopo la
segnalazione per **questa casella e questo lotto**; non dimostrano che il
problema sia risolto per tutti i destinatari o che il recapito futuro sia
garantito. Non sono conservati header integrali nel repository.

Verifica finale: vetrina pubblica senza password, release `5fad654`,
`PUBLIC_SITE_MODE=showcase`, `APP_ENV=production`, `DISABLE_SCHEDULER=true`,
`STAGING_LIVE_INTEGRATIONS=false`. Nessuna modifica alle configurazioni del
servizio, DNS, integrazioni live o codice distribuito. Il successivo
[collaudo degli intervalli ordinari](#intervalli-ordinari-dei-promemoria-su-render--1011-dicembre-2026)
verifica un'ora reale nel processo isolato; lo scheduler pubblico resta
disabilitato durante la vetrina. Modifiche al repository soltanto documentali;
`git diff --check` superato, suite applicativa non rieseguita.

## Diagnosi della consegna in Indesiderata — 10 dicembre 2026

Successiva prova comparativa dalla stessa Shell Render, su copia temporanea
del codice completo `f523c42`, senza database operativo o accessi Calendar.
Tre soli messaggi sintetici, destinatario esclusivo autorizzato, appuntamento
nel 2028 e testo semplice privo di link web, allegati o prefisso QA nell'oggetto:

| Oggetto distintivo | Message-ID | Reply-To | Ricezione osservata |
|---|---|---|---|
| `Recapito 2028 A` | Generato da Flask-Mail sul nome interno Render | Casella destinataria, come nel precedente probe | Indesiderata |
| `Recapito 2028 B` | Generato sul dominio dello studio | Casella destinataria | Indesiderata |
| `Recapito 2028 C` | Generato sul dominio dello studio | Mittente dello studio | Indesiderata |

Tutti e tre accettati da SMTP e trovati direttamente in Mail. Il sorgente
originale della variante C conferma `SCL: 5`, `dest:J`, `RF:JunkEmail`, con
SPF, DKIM, DMARC e autenticazione composita validi. L'IP di uscita OVH della
variante C è diverso da quello dell'incontro finale del precedente probe;
non è quindi dimostrata una causa limitata a quel primo IP. Non sono stati
salvati gli header integrali o identificativi dei messaggi nel repository.

DNS pubblici consultati: un solo record SPF applicabile
`v=spf1 include:mx.ovh.com ~all`, DMARC
`v=DMARC1; p=none; adkim=r; aspf=r; pct=100`, MX OVH. L'autenticazione riuscita
dei messaggi non dimostra la reputazione del dominio o del pool SMTP. Non si
attribuisce una causa certa né si cambia la policy DMARC per tentare di
influenzare il filtro. Le modifiche di intestazione provate non risolvono il
problema e non sono state introdotte nel codice applicativo.

Passaggio successivo: segnalare a Microsoft uno dei messaggi sintetici come
falso positivo tramite Outlook.com, controllare eventuali blocchi del mittente
e poi misurare la cartella di arrivo di **nuovi invii**, distinti dai messaggi
spostati manualmente. Outlook Web non dispone di una sessione autenticata;
serve l'accesso del titolare. Nessun filtro, elenco di mittenti attendibili o
regola di spostamento è stato modificato. Un eventuale esito ottenuto con
un'eccezione personale andrà qualificato come limitato alla casella di prova,
senza dichiarare risolta la consegna generale ai clienti.

Riferimenti: [falsi positivi Outlook.com](https://support.microsoft.com/en-us/outlook/mail-goes-to-the-junk-folder-by-mistake)
e [supporto mittenti Microsoft](https://support.microsoft.com/en-us/outlook/sender-support-in-outlook-com).
Se la classificazione persiste, preparare una segnalazione al gestore SMTP
OVH/Microsoft; l'invio a un supporto esterno richiede un ordine esplicito.
Vetrina e configurazione del servizio invariate, nessun deploy o costo aggiunto.
Al termine di questa prima diagnosi la consegna in Posta in arrivo non era
verificata. Il [successivo riscontro positivo](#nuovi-promemoria-in-posta-in-arrivo--10-dicembre-2026)
documenta segnalazione e nuovo lotto, senza cancellare gli esiti precedenti.

## Ricezione SMTP e timer isolato su Render — 10 dicembre 2026

Eseguito dalla Shell del servizio Render esistente un processo temporaneo con
il codice completo `f523c42effb58ed4267f24272e35979d1f5b05f4`, copiato in `/tmp`.
Il probe riproducibile è `scripts/qa_reminder_delivery.py`: richiede un checkout
separato esattamente a quella revisione tramite `--source-root`; senza
`--send-live` sopprime SMTP. Il probe va copiato fuori dal checkout prima di
selezionare la revisione, che non lo contiene. Non usarlo per certificare
revisioni successive senza prima aggiornarne e riesaminarne il vincolo.

Nel solo processo di prova: database SQLite in memoria verificato prima della
creazione delle tabelle, record sintetici nel 2028, Calendar simulato con
errore immediato in caso di accesso, SMTP ereditato dal servizio e destinatario
vincolato alla sola casella autorizzata. Nessun accesso al database operativo,
nuovo servizio, One-Off Job a pagamento, deploy o modifica delle variabili del
servizio. Il primo avvio si è fermato prima degli invii perché mancava il
destinatario amministrativo richiesto dalla validazione SMTP; impostato anche
questo sulla casella di prova, il secondo avvio ha completato il collaudo.

Tra le 23:07:56 e le 23:08:20 circa (Europe/Rome), APScheduler ha completato
**12 cicli periodici accelerati**, invocando due volte per ciclo i wrapper
applicativi. Esito finale `PASS`, **14 invii e 14 esiti persistiti** nel database
temporaneo, nessun duplicato. Il timer si è arrestato e il processo è terminato.
Un tick è stato saltato mentre il primo invio multiplo era ancora in corso,
per il limite di una sola istanza; tutte le dodici fasi previste sono concluse.

Ricezione verificata direttamente in Mail nella casella autorizzata: **14/14
messaggi**, identificati dal prefisso `QA-REM-20261210-f523c42`, tutti nella
cartella **Indesiderata**:

- 1 prestazione a circa 24 ore;
- 2 call sonno, a 24 e 2 ore;
- 1 corso BLS-D, due giorni prima;
- 10 incontri del percorso nascita 9+1, compreso quello finale in farmacia.

Controllate date, orari e sedi sintetiche nelle anteprime; aperto il messaggio
finale del 5 luglio 2028, ore 17:00–18:15, Farmacia TEST. Gli header di questo
messaggio attestano mittente dello studio, destinatario autorizzato,
`spf=pass`, `dkim=pass`, `dmarc=pass`, `compauth=pass`, ma classificazione
Microsoft come Junk (`SCL: 5`). Non è dimostrato un errore DNS; la consegna in
Posta in arrivo resta da migliorare e verificare. Nessuna modifica ai filtri o
spostamento dei messaggi è stato eseguito. Il link sonno è la landing pubblica
impostata esplicitamente come URL di prova: non certifica un collegamento reale
alla call.

Verifica finale Render: release distribuita `5fad654`, `PUBLIC_SITE_MODE=showcase`,
`APP_ENV=production`, `DISABLE_SCHEDULER=true`,
`STAGING_LIVE_INTEGRATIONS=false`; homepage vetrina accessibile senza password.
Questa prova certifica SMTP esterno e timer isolato su Render con orologio
applicativo nel 2028; **non certifica il decorso degli intervalli ordinari del
processo di produzione**, che resta disabilitato per preservare la vetrina.

Verifica finale del probe corretto: ripetizione locale con SMTP soppresso,
`PASS` su 12 cicli e 14 consegne simulate; `tests/test_reminder_delivery.py`:
**35 passed** in 19,13 s. Compilazione Python e `git diff --check` superati.

## Collaudo isolato dei promemoria — 10 dicembre 2026

Sul ramo `codex/sito-completo`, `tests/test_reminder_delivery.py` usa SQLite
in memoria, record sintetici nel 2028 e un server SMTP vincolato a
`127.0.0.1` su porta casuale. I messaggi sono ricevuti e analizzati dal server
locale con il trasporto Flask-Mail effettivo. Il destinatario dei messaggi di
prova è la casella autorizzata, ma nessun messaggio lascia la macchina.
Calendar è sostituito da una funzione che fa fallire la prova se chiamata.

APScheduler esegue singolarmente i wrapper applicativi in thread separati con
trigger immediato; l'orologio applicativo seleziona le scadenze nel 2028.
Questo verifica il passaggio scheduler → contesto Flask → selezione record →
SMTP → registrazione dell'esito. Non verifica il decorso reale degli intervalli
orari del servizio Render né la ricezione su Hotmail.

Copertura:

- prestazioni confermate: circa 24 ore, confini temporali e mezzanotte,
  tentativo SMTP fallito seguito dal controllo dell'ora successiva, nessun
  duplicato dopo successo, escluse richieste annullate/in attesa/archiviate;
- call sonno confermate: 24 e 2 ore, link di collegamento, errore SMTP e nuovo
  tentativo per ciascuna scadenza, nessun invio a call iniziate, annullate,
  in attesa o archiviate;
- corsi BLS-D, disostruzione, laboratori, Baby First Aid, incontro sonno e open
  day: invio nel secondo giorno precedente a partire dalle 09:00, esclusione
  di iscritti non confermati/archiviati, istruzione sugli abiti comodi BLS-D;
- percorso nascita: tutti i dieci incontri, compreso quello in farmacia,
  data/ora/sede nel messaggio, recupero dopo errore SMTP e assenza di duplicati;
  esclusione dei percorsi annullati o conclusi;
- modalità showcase: nessun invio dai job di prestazioni, call o corsi.

Correzioni risultanti dal collaudo: le prestazioni registrano la chiave di
consegna nella tabella già esistente `course_reminder` nella stessa transazione
dell'esito SMTP. Un errore non conserva la chiave e permette un nuovo tentativo;
non occorre una migrazione. La finestra arriva fino a 24 ore e 30 minuti prima
e recupera gli invii mancanti fino all'inizio dell'appuntamento. Sono corretti
anche selezione a cavallo di mezzanotte, esclusione delle pratiche archiviate,
blocco dei promemoria in showcase ed esclusione dei percorsi nascita terminati.

Nessun deploy, riavvio o cambio di configurazione online incluso. Il successivo
[collaudo su Render](#ricezione-smtp-e-timer-isolato-su-render--10-dicembre-2026)
verifica trasporto esterno, ricezione e timer accelerato; l'esecuzione con gli
intervalli ordinari nell'ambiente definitivo resta da verificare.

Verifiche: **59 test mirati superati**; suite completa **813 passed, 13 skipped**
in 72,77 s. I test saltati richiedono PostgreSQL dedicato o PowerShell; il gate
PostgreSQL delle prenotazioni resta attestato dalla sessione precedente.
`git diff --check` pulito. Nessuna nuova dipendenza o migrazione.

## Verifiche isolate del 10 dicembre 2026

Sul ramo `codex/sito-completo`, senza accessi al servizio online o al database
operativo, aggiunti i test di regressione open day e le prove PostgreSQL.
La vetrina pubblica è rimasta sulla release `5fad654`; il ripristino riuscito è
registrato dal commit documentale `215f491` su `codex/vetrina-compatibile`.
I precedenti riferimenti al tentativo fallito descrivono soltanto quel tentativo.

`tests/test_booking_postgres.py` richiede `BOOKING_TEST_DATABASE_URL` esplicita,
crea uno schema casuale usa-e-getta e lo elimina al termine. Non usa
`DATABASE_URL` per selezionare il database di prova. Scheduler disabilitato,
SMTP simulato e servizio Calendar sostituito con un risultato nullo. Non
impostare l'URL dedicato su database operativi.

PostgreSQL 18 locale, soltanto socket Unix: tre coppie di richieste simultanee
prestazione/prestazione, call/call e prestazione/call sulla stessa data/orario
nel 2028. Ogni prova osserva in `pg_locks` la seconda transazione in attesa,
poi verifica una sola registrazione e un messaggio di indisponibilità per
l'altra richiesta. Sono POST applicativi con sessioni e connessioni distinte;
non è una prova di carico né una certificazione di tutti i percorsi admin.

La regressione open day attraversa modulo pubblico, conferma admin, ritorno
alla pagina admin e rilettura dello stato persistito. Con SMTP riuscito o
fallito il record passa a `Confermato`; in caso di errore viene mostrato
l'avviso email e lo stato non viene perso. Una seconda conferma non duplica
l'invio. Le prove passano sia su SQLite sia su PostgreSQL, con Nexi-only attivo
ma nessun pagamento richiesto per l'open day gratuito.

L'episodio online del 6 dicembre (record visto `Nuova` e messaggio di stato
invariato) non è riprodotto. Non è attribuita una causa senza evidenza e non
è stata introdotta una modifica speculativa alla transizione di stato.
Restano da verificare la specifica richiesta fallita e la ricezione SMTP reale.

Esito suite completa sul lavoro locale: **779 passed, 12 skipped** in 55,79 s,
con `BOOKING_TEST_DATABASE_URL` impostata sul PostgreSQL temporaneo. Le dodici
prove saltate richiedono altri ambienti dedicati. `git diff --check` pulito.

## Vetrina pubblica parallela — 17 novembre 2026, D-138

Il committente riferisce che il sito è pubblico e richiede una versione
informativa senza prenotazioni, conservando l'interesse via email. Il riepilogo
D-131 sottostante descrive lo stato storico; non va usato per attestare che la
password sia ancora presente. Dominio principale invariato, senza `www`.

La configurazione `PUBLIC_SITE_MODE=showcase` attiva la vetrina; `full` conserva
la versione completa per un ambiente di collaudo protetto. Non duplicare il
database o spostare le integrazioni per attivare la vetrina. Con
`FLASK_ENV=production` il default è `showcase`; sviluppo e test restano `full`.
Un valore sconosciuto blocca l'avvio.

Attivazione su Render:

1. Distribuire il codice della vetrina e impostare `PUBLIC_SITE_MODE=showcase`.
   Il solo flag sulla vecchia versione non disabilita le prenotazioni.
2. Per il servizio pubblico mantenere `FLASK_ENV=production`,
   `APP_ENV=production`, `PUBLIC_BASE_URL=https://scstudioinfermieristico.it`,
   `MAIL_SUPPRESS_SEND=false` e `NEXI_COURSE_SANDBOX_ENABLED=false`.
   Preservare database, segreti e configurazione delle integrazioni esistenti.
   Non eseguire un Blueprint Sync indiscriminato: il file preparatorio mantiene
   ancora `APP_ENV=staging` e non rappresenta il pannello corrente.
3. Eseguire il deploy controllato e verificare `/healthz`, pagine pubbliche,
   interesse corsi/prestazioni/sonno, login admin e blocco dei vecchi link/API.
   Non inviare richieste live di prova senza destinatari e ambito concordati;
   i collaudi locali usano email simulate e Calendar disabilitato.

I corsi riusano il ricontatto esistente, senza data e con zero posti. Per
prestazioni e sonno vengono accettati soltanto nome, telefono, email facoltativa
e presa visione privacy. Il messaggio viene salvato in `EmailOperativa` prima
dell'invio a `MAIL_ADMIN_RECIPIENT`, con la retention delle richieste di
prestazione. Se SMTP fallisce, resta `fallita` e compare un errore nel registro
admin riferito al suo ID. È disponibile il reinvio admin protetto da CSRF
`POST /admin/email/<id>/reinvia`; nessuna conferma di appuntamento viene creata.
Nessuna migrazione o operazione Calendar è necessaria.

Le route pubbliche operative (anche URL privati e checkout) vengono fermate
prima dei rispettivi handler. Le vecchie pagine di prenotazione reindirizzano
alle pagine informative; POST operativi e API restituiscono `503`. Il vecchio
POST al corso viene trattato esclusivamente come ricontatto. La cache delle
pagine dinamiche della vetrina è disabilitata. Le richieste aziendali restano
contatti organizzativi; l'admin mantiene le proprie protezioni e funzioni.

Per collaudare la versione completa in parallelo usare un servizio separato
protetto con `PUBLIC_SITE_MODE=full`, `APP_ENV=staging` e credenziali staging.
Non impostare `full` sul servizio pubblico per provarla. Le configurazioni live
e l'effettivo rilascio della vetrina non sono attestati da questi controlli locali.

### Collaudo temporaneo sul servizio collegato al dominio — D-148

Il 6 dicembre 2026 il committente autorizza a caricare temporaneamente il sito
completo sul servizio Render già collegato al dominio, senza creare risorse o
costi aggiuntivi. Durante il collaudo mantenere `APP_ENV=staging`, Basic Auth e
blocco all'indicizzazione. `STAGING_AUTH_*` devono essere configurate: il sito
non deve essere accessibile anonimamente. Impostare `DISABLE_SCHEDULER=true`
per sospendere sia i reminder automatici sia il job che riallinea Calendar.

Le registrazioni create appositamente per il collaudo e i nuovi corsi devono
avere date nel 2028. Non leggere né modificare dati preesistenti per preparare
le prove. Non creare, aggiornare o eliminare eventi sul Calendar operativo:
eventuali verifiche Calendar usano soltanto simulazioni locali.

Per il collaudo SMTP con Calendar simulato impostare
`STAGING_LIVE_EMAILS=true`, `STAGING_LIVE_INTEGRATIONS=false` e
`MAIL_SUPPRESS_SEND=false`. `MAIL_RECIPIENT_OVERRIDE` deve essere configurata
con `conti_gabriele_94@hotmail.it`; l'avvio rifiuta qualsiasi altro recapito.
L'applicazione reindirizza a quella casella ogni invio SMTP, sostituendo
destinatari, CC, BCC e Reply-To, e non parte se l'override manca. Il mittente
SMTP e i record salvati nel database restano quelli originali; questo non prova
da solo che un messaggio sia arrivato nella casella.

`STAGING_LIVE_INTEGRATIONS=true` resta il gate separato per email e Calendar
reali insieme e non va usato nel presente collaudo. Con il valore `false`, ogni
chiamata Calendar in staging resta disabilitata anche se SMTP è attivo.

Con i promemoria pianificati nel 2028, le scadenze naturali non arrivano durante
il collaudo. La logica di invio può essere eseguita con un orario simulato solo
sui record di prova selezionati; tale prova verifica il messaggio SMTP, non il
timer di APScheduler. Non riattivare lo scheduler sul servizio collegato al
Calendar operativo per simulare il tempo.

Nexi live e PayPal restano disattivati; usare soltanto un profilo sandbox già
predisposto. A collaudo concluso ripristinare il branch `main`,
`PUBLIC_SITE_MODE=showcase` e la configurazione precedente del servizio,
rimuovendo l'override email e le credenziali temporanee di Basic Auth solo dopo
aver verificato che la vetrina sia di nuovo attiva. Registrare deploy, test
effettuati, recapito ricevuto e limiti residui in questa sezione e in ROADMAP.md.

Riscontro del collaudo del 6 dicembre 2026:

- Sul servizio collegato al dominio è stato distribuito il commit `a52f64d`
  (`dep-dcapohbrjlhs73artn5g`, Deploy succeeded | Live). Il preflight ha
  riconosciuto il cutover già applicato, `flask db check` non ha rilevato nuove
  operazioni e `/healthz` ha risposto `200`.
- Verifica successiva delle variabili Render: `APP_ENV=staging` e
  `DISABLE_SCHEDULER=true`, ma `STAGING_LIVE_INTEGRATIONS=true`, in contrasto
  con il vincolo concordato. Il flag è stato corretto a `false` e applicato con
  deploy `dep-dcaq1vgu01pc73e2hdj0`, riuscito e live alle 18:54 circa (Europe/Rome).
  Nessun accesso o modifica al Calendar Google è stato eseguito dagli agenti.
- Poiché la conferma della prestazione mostrava lo stato «Calendar
  sincronizzato» mentre il gate live era attivo, non è possibile attestare che
  non siano stati creati o aggiornati eventi prima della correzione. L'eventuale
  scrittura resta da chiarire; non verificare o ripulire Calendar operativo.
  Fermare ulteriori prove che potrebbero interagire con Calendar.
- Verificati su Render i flussi di richiesta prestazione, call sonno, lista
  d'attesa e richiesta open day; la prestazione sintetica in data 2028 è stata
  confermata in admin e la call resta in attesa di conferma. Creato il corso
  test 9+1 con dieci incontri nel 2028. Dopo autorizzazione esplicita per il
  solo record sintetico, è stata inviata un'iscrizione open day con consenso ai
  dati gravidanza e accettazione delle condizioni. La richiesta è presente in
  admin nello stato `Nuova`; il successivo tentativo di conferma non ha cambiato
  stato e l'admin ha segnalato che non è stata inviata una nuova email. Non
  considerare collaudati il passaggio a confermata o il link email.
- Email SMTP reali di notifica e conferma sono state ricevute nella casella di
  prova, ma collocate in Indesiderata, non in Posta in arrivo. Non attestare la
  consegna in Inbox. Il test locale mirato
  `test_ten_meetings_are_atomic_and_remind_each_recipient` è passato (1 test);
  non prova un invio reminder SMTP live né l'esecuzione temporale di
  APScheduler, rimasto disabilitato.
- Nessun pagamento è stato avviato. Restano da completare la prova di iscrizione
  corso, la verifica di reminder con tempo simulato sul solo record test, la
  lettura dei link nelle email e la consegna di una email di conferma open day.
  Il collaudo è quindi parziale e il ripristino della vetrina non è ancora
  documentato come eseguito.

Verifica anonima in sola lettura del dominio effettuata il 6 dicembre, dopo il
deploy con Calendar disabilitato: `https://scstudioinfermieristico.it/` risponde
`401` con challenge Basic Auth; `https://www.scstudioinfermieristico.it/` e
`http://scstudioinfermieristico.it/` rispondono `301` verso l'apex HTTPS;
`/healthz` risponde `200` con stato `ok`; `/robots.txt` risponde `200` con
`Disallow: /`; l'header `X-Robots-Tag` è `noindex, nofollow, noarchive` anche su
`/healthz`. La richiesta HTTPS diretta ai domini apex e `www` è riuscita. Non
sono stati consultati i certificati dal pannello Render, né verificati con
sessione autenticata canonical, URL generati o funzionalità admin. Questi
controlli chiudono solo una parte delle verifiche A1 e A2 in roadmap.

Tentativo di ripristino vetrina del 10 dicembre 2026: il deploy ordinario del
ramo `main` si è fermato nel pre-deploy `patient_cutover_preflight.py`, che ha
rilevato la revisione database `f4a2d9c61305` mentre il ramo attende
`d4a7c2e9f610`. Il deploy non è arrivato a `db upgrade`. Il rollback storico
non è stato avviato. È stata proposta una modifica persistente al blueprint per
saltare controlli e migrazioni; la revisione automatica l'ha respinta perché il
blueprint contiene anche configurazione di integrazioni e scheduler non sicura
per il ripristino. Nessuna modifica Render o database è stata applicata da
questo tentativo; la vetrina non è ripristinata. Prima di un nuovo deploy serve
una procedura approvata che mantenga `DISABLE_SCHEDULER=true`,
`STAGING_LIVE_INTEGRATIONS=false` e non esegua migrazioni sul database attuale.

Riscontro live del 17 novembre, successivo alle verifiche locali:

- Commit/push e deploy manuale autorizzati dal committente fino al punto 2.
  Commit applicativo `a502765307737a1af524547492fbf0e45bcf257a` su `origin/main`;
  deploy Render `dep-dbubi9dg1s2s73bbp200`, stato **Deploy succeeded | Live**,
  servizio disponibile dalle 21:30:57 circa (Europe/Rome).
- Prima del deploy controllati soltanto i valori non segreti: `APP_ENV=production`,
  `FLASK_ENV=production`, `NEXI_COURSE_SANDBOX_ENABLED=false`. Nessuna variabile
  modificata, nessun Sync Blueprint. `PUBLIC_SITE_MODE` non aggiunto nel pannello:
  la vetrina è già attiva grazie al default della configurazione production.
- Controlli anonimi GET: homepage e `/healthz` `200`; prestazioni, sonno e
  disostruzione `200`, un solo `h1`, moduli di interesse e nessuna scelta della
  data corso. `/prenota` e `/prenota-call-sonno` `303` alle rispettive pagine
  informative; entrambe le API di disponibilità `503`. `/admin` `302` al login.
  `data-public-site-mode="showcase"` osservato su homepage e pagine commerciali.
- Verifica browser del modulo prestazioni e del ricontatto disostruzione sul
  dominio. Nessun modulo inviato live, nessuna email di prova, nessuna operazione
  Calendar o nuova prenotazione creata dagli agenti. Il recapito SMTP end-to-end
  non è attestato da questi controlli; è coperto soltanto il comportamento locale
  con invii simulati. Il parametro esplicito del punto 3 resta al committente.
- [Deploy Render](https://dashboard.render.com/web/srv-da5df23m8hqs73ca61eg/deploys/dep-dbubi9dg1s2s73bbp200).

Aggiornamento delle 21:41 circa (Europe/Rome), su successivo ordine esplicito:
aggiunto il solo `PUBLIC_SITE_MODE=showcase` in Environment e scelto **Save and
deploy**, senza modificare altre variabili o sincronizzare il Blueprint.
Deploy `dep-dbubn7l6e07s73f4q220`, build esistente `a502765`, **Live** dalle
21:41:05 circa. Verificato nel pannello il valore persistito; homepage in
showcase e `/healthz` `200`, vecchie prenotazioni prestazioni e call sonno `303`
alle rispettive pagine informative. Nessun invio di moduli, email o operazione
Calendar nei controlli. Questa attivazione completa il punto 3, lasciato al
committente nel primo resoconto sopra.
[Deploy della configurazione](https://dashboard.render.com/web/srv-da5df23m8hqs73ca61eg/deploys/dep-dbubn7l6e07s73f4q220).

Verifiche locali del 17 novembre: 644 test Python superati, 12 saltati;
55 test JavaScript superati; `git diff --check` superato. Controllate homepage,
elenco corsi, disostruzione, sonno e prestazioni a 1440×900 e 390×844: un solo
`h1`, nessun link ai calendari di prenotazione e nessun overflow orizzontale.
Verificati visivamente i moduli corso/prestazioni, il menu mobile e l'invio
interesse prestazioni fino alla conferma, su database in memoria con email
soppresse. Guasti SMTP e blocco dei vecchi POST/API verificati nei test automatici.

## Stato operativo corrente — dominio privato, D-131

Il committente conferma il manual deploy di `3fe6033` e il funzionamento di `https://scstudioinfermieristico.it` con password. Il servizio resta una preproduzione privata su risorse pagate: non è stato autorizzato il GO pubblico. [Evidenze e limiti](VERIFICHE_RILASCIO_2026-10-22.md).

| Impostazione | Stato concordato / confermato dal committente |
|---|---|
| `FLASK_ENV` | `production`, runtime sicuro; distinto da `APP_ENV` |
| `APP_ENV` | `staging`, non cambiarlo prima del GO |
| `PUBLIC_BASE_URL` | `https://scstudioinfermieristico.it`, senza percorso |
| `STAGING_AUTH_USERNAME` / `STAGING_AUTH_PASSWORD` | mantenute, valori segreti; la Basic Auth resta obbligatoria |
| Dominio apex | DNS verificato e certificato emesso; accesso con password confermato |
| `www` | DNS verificato; ultimo certificato esplicitamente riferito ancora pending, da ricontrollare |
| Indicizzazione | mantenere blocco staging, `Disallow: /` e noindex; verifica diretta sul dominio ancora da documentare |
| Email / Calendar | nessuna modifica alle integrazioni in questa fase; D-124 resta vincolante per gli agenti |
| PayPal / Analytics | PayPal sospeso; nessuna nuova attivazione di analytics o campagna |

DNS OVH: apex A `216.24.57.1`, `www` CNAME `sc-studio-infermieristico-production.onrender.com.`. Non cambiare i record della posta o ripristinare la zona. Collegamento del dominio e apertura anonima sono operazioni distinte: ora è autorizzato soltanto il primo. Non togliere `STAGING_AUTH_*` restando staging.

Nel giorno scelto dal committente: verifiche della [checklist](PRE_GO_LIVE_CHECKLIST.md), GO esplicito, `APP_ENV=production`, stessa origine canonica, rimozione delle sole credenziali staging e deploy controllato. Protezioni admin, CSRF, rate limiting e privacy restano. Verificare HTTPS, redirect, URL email, pagine pubbliche indicizzabili e route private escluse prima di disabilitare l'eventuale sottodominio Render. Il codice di `3fe6033` non richiede una nuova migrazione.

Il Blueprint preparatorio non rappresenta automaticamente il pannello: prima di qualunque Sync confrontare ambiente, dominio e regole IP backup. Non eseguire un Sync per allineare questi documenti. Le sezioni datate seguenti conservano la storia di attivazione; per stato attuale prevale questo riepilogo e la sezione backup.

## Priorità di pubblicazione

Seguire [ROADMAP.md](ROADMAP.md) e [PRE_GO_LIVE_CHECKLIST.md](PRE_GO_LIVE_CHECKLIST.md), secondo D-123. Pubblicare l'attuale sito dopo i controlli essenziali, senza attendere campagne o nuove funzioni. PayPal è sospeso fino a nuovo ordine: `SONNO_PAYPAL_ENABLED = False` è una configurazione applicativa fissa, non attivabile con una variabile d'ambiente. I link legacy sono ignorati per le nuove scelte; i pagamenti storici restano consultabili. Per il sonno verificare soltanto bonifico e conferma manuale. I riferimenti generici a PayPal nelle condizioni versionate descrivono modalità eventualmente rese disponibili e non ne dichiarano l'attivazione.

## Architettura

### Prova locale PayPal sonno — 19 novembre 2026

Esperimento storico, superato per i nuovi acquisti da D-143. Nessuna attivazione PayPal prevista.

### Prova riservata Nexi da un centesimo

La pagina `/admin/prova-nexi` richiede il login amministrativo. Il pulsante
«Paga 0,01 € su Nexi» crea un ordine di produzione HPP con pagamento in euro
e contabilizzazione implicita. Il titolare esegue personalmente l'eventuale
pagamento. Nessun corso, paziente o proposta sonno viene creato.

1. Dopo il GO per il deploy del codice, verificare su Render `APP_ENV=production`,
   `FLASK_ENV=production`, `PUBLIC_SITE_MODE=full` e
   `PUBLIC_BASE_URL=https://scstudioinfermieristico.it`. Usare la chiave reale
   già presente in `NEXI_API_KEY`. Tenere `NEXI_ENABLED=false` e
   `NEXI_COURSE_SANDBOX_ENABLED=false`.
2. Solo per la prova autorizzata, annotare il valore precedente di
   `NEXI_ENVIRONMENT`, impostarlo a `production` e aggiungere `NEXI_PROBE_ID`
   con un identificatore nuovo (es. `visa-01`, 1–48 lettere ASCII, cifre,
   trattini o underscore). Applicare la configurazione sul servizio.
3. Aprire la pagina da admin. Un ID riserva un solo ordine anche in caso di
   doppio clic o timeout. Annotare il riferimento dell'ordine e confrontarlo
   nel back office Nexi. Il ritorno e la notifica su `/payments/nexi/probe`
   consultano l'ordine tramite API. Serve `EXECUTED` per confermare il pagamento.
   Se l'esito è incerto, verificare l'ordine prima di avviare altre prove.
4. Attendere la verifica finale prima di rimuovere `NEXI_PROBE_ID` e ripristinare
   `NEXI_ENVIRONMENT`. La disattivazione chiude anche i callback di prova.
   Un eventuale rimborso si gestisce separatamente nel back office Nexi.

La prova usa `nexi_payment_attempt` con tipo `probe` e senza riferimenti a
prenotazioni. Non richiede una nuova migrazione.

### Predisposizione Nexi per il sito completo — D-143

Codice preparato su `codex/sito-completo`, senza credenziali nuove o chiamate a gateway
reali. `NEXI_ONLY=True` governa i nuovi acquisti della versione completa; PayPal e
bonifico non sono proposti. I profili di collaudo precedenti restano isolati.

- `NEXI_ENABLED`: default `false`. Non attivarlo sul sito pubblico in questa fase.
- `NEXI_ENVIRONMENT`: `sandbox` di default; `production` ammesso solo con `APP_ENV=production`.
- `NEXI_API_KEY`: chiave HPP dell'ambiente selezionato, da conservare nel gestore dei segreti. Non riutilizzare automaticamente la chiave sandbox e non incollarla in chat o documentazione.
- `PUBLIC_BASE_URL`: origine HTTPS del collaudo protetto, con certificato pubblico. La notifica `/payments/nexi/notification` verifica il token specifico dell'ordine e legge indipendentemente lo stato Nexi. Soltanto questa notifica è esente dalla Basic Auth di staging quando il nuovo checkout è configurato; le pagine restano protette.
- Esiti: `/payments/nexi/result/<token>`, privati, noindex e senza cache. Retry POST con CSRF, senza secondo tentativo se l'esito precedente è incerto.

Quota e percentuale online si impostano nell'admin per ogni edizione BLSD/laboratorio
e percorso nascita privato. Entrambe restano vuote in attesa del prezziario:
nessun importo è dedotto dal brief. Gli ordini già avviati conservano l'importo
accettato anche se cambia il prezzo dell'edizione. Disostruzione mantiene quote
34/60 EUR e acconti 17/30 EUR; sonno 75/200/320 EUR a saldo integrale.

Migrazione additiva `d143a6b9c201`, successiva a `aa481b2601fc`: prezzi opzionali,
fatturazione sonno e `nexi_payment_attempt`, separata dalle vecchie prove. Il
preflight riconosce la revisione; downgrade bloccato in presenza di dati.
Nessuna migrazione reale eseguita.

Il trasporto usa host ufficiali prefissati, importi dal server, acquisizione
implicita e sole carte (`paymentService=CARDS`). Non invia al gateway questionari,
dati sanitari o dei minori. In admin: importo, riferimento, stato, saldo e fatturazione.

Prima di attivare: listino e regole acconto/saldo mancanti, chiave compatibile HPP,
collaudo protetto delle notifiche HTTPS, 3DS, annulli e recupero degli esiti con
credenziali di test. Configurazione reale e rilascio richiedono un ordine distinto.
Fonti: [API HPP](https://developer.nexi.it/it/api/post-orders-hpp) e
[codifica paymentService](https://developer.nexi.it/it/altro-/codifiche/codifica-paymentservice).

### Dettagli della precedente prova PayPal

Su richiesta del committente è disponibile un esperimento separato, senza riattivare
PayPal sul sito pubblico: `scripts/paypal_sleep_sandbox.py --credentials-file PERCORSO`.
Usare il Python del virtualenv. Il file JSON, esterno al repository, contiene soltanto
`client_id` e `client_secret` sandbox e non deve essere mostrato o versionato.
Il comando non carica `.env`: crea dati fittizi in SQLite in memoria, simula email,
disabilita scheduler, Calendar e Nexi, e ascolta soltanto su `127.0.0.1`.
Alla chiusura si perdono pratica, tentativi e dati di fatturazione di prova.

La proposta richiede i dati di fatturazione comuni, da compilare con dati fittizi.
Il checkout predefinito prova il pulsante Pay Later SDK v5; aggiungendo `?sdk=v6`
all'URL locale del checkout si carica soltanto il core sandbox SDK v6 e si avvia
`createPayLaterOneTimePaymentSession`. Questa variante non acquisisce l'ordine
neppure nella callback di approvazione e non offre il pulsante di riconciliazione.

Riscontro del 19 novembre: la sessione SDK v6.72.6, con paese IT e totale 200 EUR,
ha riutilizzato l'accesso sandbox precedente e mostrato sia pagamento intero sia
3 rate sia 6/12/24 rate. Nessuna prosecuzione o acquisizione eseguita.
La sessione dedicata non impone quindi le sole rate nella configurazione provata.
Fonti: [configurazione SDK v6](https://developer.paypal.com/sdk/js/set-up/) e
[sessioni Pay Later](https://developer.paypal.com/sdk/js/reference/).
Nessuna modifica a Render, gateway pubblici o regole commerciali approvata da questa prova.

Il collaudo locale Nexi HPP usa un profilo isolato distinto da questi ambienti:
[procedura Nexi sandbox](NEXI_SANDBOX.md), D-133. Nessun cambio automatico a Render,
alle integrazioni live o alla protezione staging.
Il solo corso può essere collaudato anche nello staging protetto tramite
attivazione esplicita D-136: [variabili, notifiche e limiti](NEXI_SANDBOX.md#collaudo-del-corso-sullo-staging-render-d-136).

- Applicazione Flask monolitica in `app.py`.
- Rendering server-side con Jinja2.
- SQLAlchemy ORM; SQLite locale e PostgreSQL in produzione.
- JavaScript vanilla esternalizzato per rispettare la Content Security Policy.
- Flask-Login per l'area admin.
- Flask-Mail per le notifiche.
- Flask-Limiter per i limiti di richiesta.
- Flask-Talisman per gli header di sicurezza.
- APScheduler per promemoria, scadenze e riconciliazione oraria.
- Google Calendar come collante con Arzamed.

Non introdurre framework frontend, SQL grezzo o dipendenze non necessarie.
- Richieste organizzative in `richiesta_azienda`, separate da appuntamenti e iscrizioni individuali.

Il redesign corrente resta interamente nel rendering Flask/Jinja e negli asset
CSS e JavaScript statici. Snap della homepage, movimento delle pagine interne,
feed Behold e transizioni orizzontali non richiedono un processo applicativo,
un servizio 3D o un piano Render aggiuntivo. L'anteprima della transizione
richiede una seconda risposta HTML per i clic interni idonei, con un incremento
contenuto di richieste e banda; se non è pronta entro il timeout, il link apre
comunque la pagina normalmente.

## Ambienti

`FLASK_ENV` seleziona `development`, `production` o `testing` da `config.py`.

- Development: SQLite predefinito, debug attivo, cookie utilizzabili su HTTP locale.
- Production: debug disattivato e cookie di sessione `Secure`.
- Testing: database SQLite in memoria, email soppresse, Calendar e Analytics disattivati.

### Architettura Render approvata

| Ambiente | Applicazione | Database | Indirizzo | Accesso |
|---|---|---|---|---|
| Staging iniziale | Render Web Service Free, Francoforte | Render PostgreSQL Free, Francoforte | sottodominio `onrender.com` | Basic Auth applicativa e `noindex` globale |
| Produzione | Render Web Service Starter o superiore, Francoforte | Render PostgreSQL Basic-256mb o superiore, Francoforte | `scstudioinfermieristico.it` | pubblico dopo il gate pre-lancio |

Staging e produzione usano risorse separate. Il database gratuito non viene
promosso, copiato o collegato alla produzione: il database pagato nasce vuoto e
riceve soltanto dati creati durante i collaudi controllati e, dopo il cutover,
dati reali. Questa separazione evita che dati fittizi, credenziali o
configurazioni dello staging entrino nell'ambiente pubblico.

Render gestisce e rinnova HTTPS. Il filesystem del servizio è effimero e non
contiene dati persistenti; ogni dato applicativo va in PostgreSQL. Lo staging
usa esclusivamente dati fittizi. Il database gratuito scade 30 giorni dopo la
creazione, non dispone di backup e deve essere aggiornato o sostituito prima
della scadenza. Web Service e database restano nella stessa regione.

Il repository contiene `render.yaml` con auto-deploy disattivato. I deploy
partono intenzionalmente da un commit identificabile. `SECRET_KEY` è generata da
Render; `DATABASE_URL` proviene dal database associato. Le variabili con
`sync: false` vanno compilate nel pannello senza inserirne il valore nel file.
Lo staging segue `main` e `autoDeployTrigger` resta `off`: i nuovi commit non
avviano deploy automatici. Una sincronizzazione del Blueprint è però una
modifica di configurazione e può avviare il deploy dei servizi interessati
anche con l'auto-deploy spento. Va quindi trattata come un'operazione capace di
pubblicare codice: prima di approvarla verificare il commit proposto e
monitorare subito la cronologia deploy, annullando l'esecuzione se lo scopo era
soltanto allineare la configurazione. Ogni deploy intenzionale continua a
partire da un commit già verificato.

Il 30 luglio 2026 il Blueprint dello staging è stato disconnesso per revocare
un Sync Hook considerato non più affidabile. La disconnessione non ha eliminato
né modificato Web Service e PostgreSQL: il servizio resta collegato a `main`,
con deploy manuali. Nella stessa data il database è stato portato alla revisione
Alembic `4d8b2c7a91e6`; un successivo tentativo di avvio del vecchio commit
`8a4ad84`, che non conteneva quella revisione, è fallito senza modificare i dati.
Il deploy manuale del `main` verificato `148ec36` ha riallineato codice e schema:
migrazione, bootstrap, Gunicorn e health check sono riusciti e `/healthz` ha
risposto `200`. Non eseguire rollback a commit che non contengono la revisione
registrata nel database. Prima di ricollegare `render.yaml` occorre scegliere
una finestra di deploy controllata, verificare il piano proposto e considerare
la prima sincronizzazione capace di avviare un deploy.

All'avvio Render esegue nell'ordine `flask db upgrade`, il comando sicuro
`bootstrap-admin` e infine Gunicorn. I comandi preparatori disabilitano lo
scheduler; il processo Gunicorn lo avvia una sola volta perché usa un worker.

`render.production.yaml` è il file del Blueprint
`sc-studio-infermieristico-production`, creato il 23 agosto 2026 dopo l'ordine
di spesa per 13,30 USD/mese più eventuali imposte. Gestisce il Web Service
Starter e il PostgreSQL Basic-256mb separati dallo staging gratuito. Auto Sync
è impostato su `No`: ogni futura sincronizzazione resta un'operazione capace di
modificare la configurazione e avviare un deploy, quindi richiede un gate
intenzionale.

Il Blueprint è una base di preproduzione privata; non certifica da solo le successive modifiche del pannello. Per dominio e accessi backup correnti vedere il riepilogo iniziale. In particolare:

- usa `main`, da portare sempre esattamente al commit approvato e verificato;
- crea Web Service Starter e PostgreSQL Basic-256mb separati in Francoforte;
- fissa il disco iniziale a 1 GB e disabilita l'autoscaling per evitare aumenti
  automatici di costo;
- colloca le risorse in un ambiente Render protetto e con rete privata isolata;
- nel file `ipAllowList: []` è la base chiusa; nel pannello sono state autorizzate soltanto le sorgenti backup puntuali, da preservare e verificare prima di un Sync;
- mantiene `APP_ENV=staging`, Basic Auth e `noindex`; email e integrazioni reali hanno avuto un'attivazione separata documentata nello storico, non modificarle per collegare il dominio;
- mantiene auto-deploy e preview disattivati;
- non dichiara il dominio nel file; il collegamento privato è stato effettuato dal pannello il 22 ottobre. Il sottodominio Render non è ancora attestato come disattivato;
- usa un pre-deploy separato per migrazioni e verifica dell'admin esistente,
  lasciando a Gunicorn il solo avvio dell'applicazione.

Il primo deploy del commit `ac17eaf` e il deploy successivo alla rimozione dei
segreti `ADMIN_BOOTSTRAP_*` sono risultati `Live`. Il controllo del 23 agosto ha
confermato `APP_ENV=staging`, root `401`, `/healthz` `200`, `robots.txt` con
`Disallow: /`, intestazioni CSP, HSTS, anti-framing, `nosniff` e
`X-Robots-Tag`, database alla revisione `d91e6b4f2a30`, `flask db check` senza
nuove operazioni e `validate-config` riuscito.

Il JSON Google non è rappresentato nel Blueprint. Prima del collaudo reale va
caricato direttamente come secret file con nome
`google-calendar-service-account.json`; Render lo monta in
`/etc/secrets/google-calendar-service-account.json`. Nessun valore segreto va
inserito nel repository.

Al controllo del 23 agosto il secret file non era ancora presente. I log live
mostravano tentativi di autenticazione Calendar riferiti esclusivamente al file
mancante quando veniva aperta l'agenda; non sono stati osservati indirizzi email
o altri dati personali nei messaggi. Quel rilievo è una fotografia storica:
tra il 24 e il 26 agosto il secret file e la configurazione Zimbra sono stati
attivati intenzionalmente nella preproduzione privata e usati nel collaudo reale
descritto sotto. Con `APP_ENV=staging` e `STAGING_LIVE_INTEGRATIONS=false`
l'app continua a non autenticare, leggere o scrivere su Calendar.

Il 30 luglio 2026 sono stati verificati dal pannello Google il progetto Cloud,
Google Calendar API abilitata, l'identità tecnica dedicata e la relativa chiave.
Il calendario operativo dello studio è condiviso con tale identità usando il
permesso di modifica degli eventi, senza gestione della condivisione; resta non
pubblico. Arzamed usa lo stesso account Google e mostra attivo il modulo di
sincronizzazione esterna. Il file JSON locale è escluso da Git, non tracciato e
leggibile soltanto dal proprietario; il suo contenuto non è stato aperto né
registrato nella documentazione.

### Gate delle risorse di produzione separate

La sequenza seguente è obbligatoria e non può essere anticipata:

1. ottenere un ordine esplicito per generare costi Render;
2. rileggere dal pannello costo totale, metodo di pagamento e piani selezionati;
3. portare `main` al commit verificato senza modificare la storia pubblicata;
4. creare il Blueprint da `render.production.yaml` senza dominio e con
   configurazione privata;
5. inserire i segreti direttamente nel pannello, senza attivare le integrazioni;
6. verificare database vuoto, migrazioni, admin, Basic Auth, `noindex`,
   `/healthz` e assenza di dati reali;
7. ottenere autorizzazioni separate prima di caricare il secret file Google,
   abilitare email reali o consentire scritture Calendar;
8. collaudare i flussi con dati sintetici secondo le autorizzazioni: dal 20 ottobre D-124 vieta agli agenti ogni modifica di Calendar reale, inclusa la creazione o rimozione di eventi di prova; usare simulazioni;
9. restringere l'accesso esterno al database alla sola sorgente necessaria per
   il backup cifrato, dopo aver scelto una provenienza IP stabile; non usare
   `0.0.0.0/0`;
10. il collegamento DNS/dominio con password è autorizzato e confermato in D-131. Chiudere i gate essenziali e ottenere un ordine distinto prima di impostare `APP_ENV=production` o rendere pubblico il servizio.

Il dominio può quindi essere usato in staging protetto prima del GO. L'attivazione delle integrazioni in preproduzione richiede una modifica
intenzionale e congiunta di `STAGING_LIVE_INTEGRATIONS=true` e
`MAIL_SUPPRESS_SEND=false`. Il cutover finale richiede invece
`APP_ENV=production`, `PUBLIC_BASE_URL=https://scstudioinfermieristico.it`,
rimozione delle variabili `STAGING_AUTH_*`, collegamento del dominio e, dopo la
verifica dei canonical, disattivazione del sottodominio Render. Questi valori
non sono inclusi nel Blueprint preparatorio per impedire un'apertura
accidentale.

Per il primo deploy dello staging sono obbligatorie:

- `ADMIN_BOOTSTRAP_USERNAME` e `ADMIN_BOOTSTRAP_PASSWORD`;
- `STAGING_AUTH_USERNAME` e `STAGING_AUTH_PASSWORD`;
- password di almeno 16 caratteri, distinte tra amministratore e accesso allo staging.

Dopo il primo login amministrativo riuscito, rimuovere le due variabili
`ADMIN_BOOTSTRAP_*` e ridistribuire: l'account resta in PostgreSQL. Le variabili
`STAGING_AUTH_*` restano finché l'ambiente è uno staging. Il piano gratuito
blocca SMTP sulle porte 25, 465 e 587: email reali e Calendar vengono collaudati
nelle fasi previste dalla roadmap, non aggirando la limitazione con segreti o
dati reali nello staging gratuito.

Endpoint operativo: `/healthz` verifica anche la connessione al database e resta
escluso sia dalla Basic Auth sia dai limiti globali di Flask-Limiter. Render lo
interroga più volte durante l'avvio e poi periodicamente: applicargli il limite
generale produce falsi `429` e può mettere l'istanza in un ciclo di riavvii.
`/robots.txt` nello staging risponde con `Disallow: /`; ogni risposta include
inoltre `X-Robots-Tag: noindex, nofollow, noarchive`.

### Limiti di richiesta

Flask-Limiter applica per IP un limite aggregato alle richieste dinamiche di
`1000 per hour` e `10000 per day`. Asset statici e `/healthz` sono esclusi: la
navigazione, il caricamento di CSS, JavaScript e immagini e i controlli Render
non devono consumare quote destinate alla protezione dell’applicazione.

Le route pubbliche miste `GET`/`POST` limitano soltanto i POST: `5 per hour` per
la richiesta di call sonno, `10 per hour` per questionario sonno, proposta slot
e lista d’attesa, `5 per minute` per prenotazioni sanitarie, corsi, interesse
corsi, aziende e gruppi, percorso nascita privato e login. Un POST invalido,
compresi errori di validazione o CSRF, conta come tentativo: escluderlo
permetterebbe invii automatici malformati senza limite. L’API GET degli orari
call sonno mantiene inoltre il limite specifico `30 per minute`.

Le risposte `429` includono le intestazioni di rate limiting e `Retry-After`,
mostrano un messaggio italiano e registrano soltanto endpoint, metodo e soglia,
senza IP, token o dati inseriti. `memory://` è adeguato finché Render usa un solo
worker; prima di aumentare worker o istanze occorre passare a uno storage
condiviso, per esempio Redis, e ripetere i test di concorrenza.

## Variabili d'ambiente

| Variabile | Scopo | Sensibile |
|---|---|---|
| `SECRET_KEY` | Firma della sessione | Sì |
| `FLASK_ENV` | Configurazione applicativa | No |
| `APP_ENV` | Ambiente operativo: development, staging o production | No |
| `DATABASE_URL` | Connessione PostgreSQL di produzione | Sì |
| `MAIL_SERVER` | Server SMTP | No |
| `MAIL_PORT` | Porta SMTP | No |
| `MAIL_USE_TLS` | Abilitazione TLS SMTP | No |
| `MAIL_USE_SSL` | Abilitazione SSL SMTP alternativa a STARTTLS | No |
| `MAIL_SUPPRESS_SEND` | Sopprime fisicamente l'invio nello staging gratuito | No |
| `MAIL_USERNAME` | Account mittente | Sì |
| `MAIL_PASSWORD` | Password applicativa SMTP | Sì |
| `MAIL_DEFAULT_SENDER` | Nome/indirizzo mittente | Potenzialmente |
| `MAIL_ADMIN_RECIPIENT` | Destinatario interno degli avvisi | Potenzialmente |
| `MAIL_RECIPIENT_OVERRIDE` | Destinatario unico temporaneo per ogni invio SMTP | Potenzialmente |
| `CALENDARIO_CACHE_SECONDI` | Durata cache calendario, default 300 | No |
| `CALENDARIO_CACHE_STALE_SECONDI` | Età massima del fallback Calendar, default 900 | No |
| `CALENDARIO_CACHE_ERRORE_SECONDI` | Pausa del circuito dopo un errore Calendar, default 30 | No |
| `GOOGLE_CALENDAR_TIMEOUT_SECONDI` | Timeout HTTP Calendar per operazione, default 5 | No |
| `CALENDARIO_RICONCILIAZIONE_ADMIN_SECONDI` | Freschezza del controllo rapido all’ingresso admin, default 180 | No |
| `GOOGLE_SERVICE_ACCOUNT_FILE` | Percorso della credenziale API per lettura e scrittura | Sì |
| `GOOGLE_CALENDAR_ID` | Calendario operativo sincronizzato con Arzamed | Sì |
| `GOOGLE_ANALYTICS_ID` | ID GA4 | No |
| `PUBLIC_BASE_URL` | Origine HTTPS canonica del sito pubblico | No |
| `SONNO_CALL_URL` | Link predefinito legacy per le call di follow-up; non usato per le call gratuite, che generano un Meet per appuntamento | Potenzialmente |
| `PAYPAL_LINK_SONNO_MIRATA` | Legacy inattivo: non configurare per il lancio, D-123 | Potenzialmente |
| `PAYPAL_LINK_SONNO_PERCORSO` | Legacy inattivo: non configurare per il lancio, D-123 | Potenzialmente |
| `PAYPAL_LINK_SONNO_AFFIANCAMENTO` | Legacy inattivo: non configurare per il lancio, D-123 | Potenzialmente |
| `BONIFICO_INTESTATARIO` | Intestatario mostrato nella proposta privata | Potenzialmente |
| `BONIFICO_IBAN` | IBAN mostrato nella proposta privata | Sì |
| `ADMIN_BOOTSTRAP_USERNAME` | Nome del primo amministratore, solo per il bootstrap | Sì |
| `ADMIN_BOOTSTRAP_PASSWORD` | Password del primo amministratore, solo per il bootstrap | Sì |
| `STAGING_AUTH_USERNAME` | Utente della protezione HTTP dello staging | Sì |
| `STAGING_AUTH_PASSWORD` | Password della protezione HTTP dello staging | Sì |
| `STAGING_LIVE_INTEGRATIONS` | Opt-in per email e Calendar reali nella preproduzione privata pagata | No |
| `STAGING_LIVE_EMAILS` | Opt-in per SMTP reale in staging, con override obbligatorio; Calendar resta disabilitato | No |

Le credenziali restano in `.env` o nel secret manager dell'hosting. Il JSON dell'account di servizio non va committato.

### Matrice di configurazione Render

L'applicazione esegue una validazione fail-fast a ogni avvio. Per staging e
produzione sono obbligatori `FLASK_ENV=production`, una `SECRET_KEY` stabile di
almeno 32 caratteri e una `DATABASE_URL` PostgreSQL esplicita. Session cookie e
schema URL sono HTTPS; `ProxyFix` accetta un solo livello del proxy Render.

Lo staging gratuito usa:

| Chiave | Configurazione |
|---|---|
| `FLASK_ENV` | `production` |
| `APP_ENV` | `staging` |
| `SECRET_KEY` | generata da Render |
| `DATABASE_URL` | collegamento interno al PostgreSQL dello stesso Blueprint |
| `MAIL_SUPPRESS_SEND` | `true`, perché il piano gratuito blocca le porte SMTP |
| `ADMIN_BOOTSTRAP_USERNAME` | valore segreto scelto dall'attività |
| `ADMIN_BOOTSTRAP_PASSWORD` | valore segreto distinto, almeno 16 caratteri |
| `STAGING_AUTH_USERNAME` | valore segreto per i tester |
| `STAGING_AUTH_PASSWORD` | valore segreto distinto, almeno 16 caratteri |

Nello staging iniziale non inserire credenziali SMTP, Calendar reale o
Analytics. I dati sono esclusivamente fittizi. Dopo il primo login riuscito,
rimuovere `ADMIN_BOOTSTRAP_USERNAME` e `ADMIN_BOOTSTRAP_PASSWORD`, salvare e
ridistribuire; `bootstrap-admin` verificherà l'account già presente.

### Preproduzione privata con integrazioni reali

Stato verificato il 23 agosto 2026, prima dell'attivazione:

| Chiave o controllo | Stato |
|---|---|
| `FLASK_ENV` | `production` |
| `APP_ENV` | `staging` |
| `MAIL_SUPPRESS_SEND` | `true` |
| `STAGING_LIVE_INTEGRATIONS` | `false` |
| `STAGING_AUTH_*` | presenti |
| `ADMIN_BOOTSTRAP_*` | rimossi dopo il primo accesso |
| configurazione Zimbra e `GOOGLE_CALENDAR_ID` | presente, valori non documentati |
| `google-calendar-service-account.json` | assente |
| dominio personalizzato | assente |

Il collaudo di SMTP e Calendar avviene su un Web Service a pagamento ancora
configurato come `APP_ENV=staging`: Basic Auth, `robots.txt` bloccante e
`X-Robots-Tag` restano obbligatori. Sono ammessi esclusivamente dati sintetici,
destinatari email controllati ed eventi Calendar chiaramente riconoscibili,
rimossi al termine della prova.

Per abilitare questa fase impostare insieme:

- `STAGING_LIVE_INTEGRATIONS=true`;
- `MAIL_SUPPRESS_SEND=false`;
- la configurazione Zimbra e Calendar completa indicata nella matrice di
  produzione.

Senza l'opt-in esplicito la preproduzione continua a richiedere
`MAIL_SUPPRESS_SEND=true` e resta quindi incapace di inviare email per errore.
`flask --app app validate-config` verifica anche
server `smtp.mail.ovh.net`, porta 587, TLS attivo, SSL disattivo, casella
mittente approvata e presenza del secret file Google, senza mostrare valori
sensibili.

#### Esito del collaudo P0 del 24–26 agosto 2026

La preproduzione privata è stata attivata intenzionalmente con dati e
destinatari sintetici. Il collaudo reale ha verificato:

- ricezione su Zimbra della notifica amministrativa e della conferma al
  paziente, con mittente, destinatario, oggetto, servizio, data, ora, durata,
  testo e tracciamento nell'admin corretti;
- salvataggio e conferma della pratica anche con password SMTP temporaneamente
  invalida, registrazione separata dei due errori email e nessun rollback del
  dato principale;
- creazione, modifica e cancellazione dello stesso evento Calendar, inclusa
  una data invernale a `Europe/Rome`, senza slittamenti o duplicati;
- rilevazione di una modifica esterna, confronto sito/Calendar e ripristino dei
  dati locali tramite decisione amministrativa;
- degradazione dopo indisponibilità Calendar, persistenza locale e retry
  automatico reale del 25 agosto alle 19:19 con esito `1/1` riuscito, senza
  duplicati;
- riconoscimento di `status="cancelled"` come eliminazione esterna, avviso
  prioritario, ripristino con nuovo evento oppure annullamento ordinario con
  email al paziente.

Il primo test Calendar della build precedente resta registrato come fallimento:
un ID errato con accessi ripetuti aveva prodotto errori TLS, `502`, code 139 e
riavvio del worker. Le prove successive a D-080, D-081 e D-082 hanno superato il
perimetro corretto. Al termine tutti gli appuntamenti sintetici sono stati
eliminati; log tecnici e audit restano conservabili come evidenza. D-084 chiude
gli step 8, 9 e 13 della roadmap, ma non autorizza l'apertura pubblica e non
sostituisce i collaudi specifici dei flussi corsi e consulenza sonno. Lo stato
corrente del pannello dopo la prova va riconciliato prima del prossimo deploy.

Prima dell'apertura pubblica la produzione richiede inoltre:

| Chiave/file | Configurazione prevista |
|---|---|
| `APP_ENV` | `production` |
| `MAIL_SERVER` | `smtp.mail.ovh.net` per Zimbra Starter Europa |
| `MAIL_PORT` | `587` |
| `MAIL_USE_TLS` / `MAIL_USE_SSL` | `true` / `false` |
| `MAIL_SUPPRESS_SEND` | `false` |
| `MAIL_USERNAME` | casella completa `info@scstudioinfermieristico.it` |
| `MAIL_PASSWORD` | segreto SMTP inserito nel pannello |
| `MAIL_DEFAULT_SENDER` | `S.C. Studio Infermieristico <info@scstudioinfermieristico.it>` |
| `MAIL_ADMIN_RECIPIENT` | `info@scstudioinfermieristico.it`, definito in D-068 |
| `GOOGLE_CALENDAR_ID` | identificativo del calendario operativo |
| secret file `google-calendar-service-account.json` | JSON caricato dal pannello, disponibile in `/etc/secrets/` |
| `GOOGLE_SERVICE_ACCOUNT_FILE` | `/etc/secrets/google-calendar-service-account.json` |
| `PUBLIC_BASE_URL` | origine HTTPS definitiva, senza percorso, per esempio `https://scstudioinfermieristico.it` |
| `GOOGLE_ANALYTICS_ID` | facoltativo finché informativa, consenso e GA4 non sono validati |
| `SONNO_CALL_URL` | facoltativo; resta solo per i follow-up, mentre ogni call gratuita riceve un Meet distinto generato da Calendar |
| `PAYPAL_LINK_SONNO_MIRATA` / `PAYPAL_LINK_SONNO_PERCORSO` / `PAYPAL_LINK_SONNO_AFFIANCAMENTO` | legacy inattivi; PayPal sospeso fino a nuovo ordine, non configurare per il lancio (D-123) |
| `BONIFICO_INTESTATARIO` / `BONIFICO_IBAN` | facoltativi; configurarli nel secret manager per rendere disponibile il bonifico nella proposta privata |

`MAIL_USE_TLS` e `MAIL_USE_SSL` non possono essere entrambe attive. Sessione,
admin e Basic Auth devono usare segreti diversi. Il comando
`flask --app app validate-config` verifica la presenza e la coerenza senza
mostrare i valori.

### Consenso Analytics

Nel ramo completo lasciare `GOOGLE_ANALYTICS_ID` non configurato finché
informativa e configurazione GA4 non sono validate per il rilascio. Quando
l’ID è presente, il tag esterno non viene richiesto prima dell’accettazione.
Il consenso concede soltanto `analytics_storage`; le categorie Ads restano
negate. `sc_analytics_consent_record` conserva scelta, versione e istante per
sei mesi; una scelta senza prova valida, scaduta, futura o incoerente con
`sc_analytics_consent` richiede nuovamente il consenso. Il periodo non si rinnova
a ogni visita. I cookie GA sono limitati all’host, con durata massima 180 giorni
e rinnovo automatico disattivato.

Il rifiuto non carica il tag. La revoca disabilita la proprietà, nega il
consenso, elimina i cookie `_ga*`, `_gid` e `_gat*` dall’host e ricarica una
pagina che aveva già inizializzato il tag. Le variazioni e cancellazioni delle
preferenze sono sincronizzate con le altre schede tramite `storage`. In caso
di storage non scrivibile la scelta resta valida nella pagina corrente; una
revoca tenta anche di rimuovere le vecchie preferenze e non ricarica su una
vecchia accettazione non sovrascritta. Gli altri cookie applicativi restano
invariati. Le CTA verificano la stessa prova valida tramite
`window.scAnalyticsConsent.isAccepted()`, senza affidarsi alla sola stringa
`accepted` né inviare URL di destinazione.

Il comando «Preferenze cookie» è disponibile anche nella privacy, ma quella
pagina non contiene metadati di misurazione e non inizializza GA, nemmeno dopo
accettazione. Admin e pagine operative/private restano esclusi. Mappe Google e
Instagram si aprono soltanto su richiesta tramite collegamento; nessun iframe
Maps o feed Behold viene caricato automaticamente. La nuova informativa dei
moduli usa versione `2026-12-13`; le versioni storiche registrate restano intatte.

Questa preparazione non configura un ID sul servizio operativo e non pubblica
il ramo completo. Attivazione e collaudo sul dominio restano passaggi distinti;
la presente sezione descrive il sito completo, non certifica lo stato della vetrina.

In produzione non esistono fallback Gmail per server SMTP o destinatario
amministrativo: ogni valore deve essere configurato esplicitamente. Canonical,
Open Graph, dati strutturati e link assoluti nelle email usano
`PUBLIC_BASE_URL`, così una richiesta arrivata dal sottodominio Render non lo
trasforma nell'origine pubblica del sito.

In produzione i log vengono inviati soltanto a stdout/stderr per Render. Non
viene creato `app.log`; le operazioni email registrano ID interni e tipo di
errore, non indirizzi dei destinatari. Non inserire mai token, password,
contenuto dei questionari o dati identificativi nei log.

### Timestamp e fuso orario

Gli istanti tecnici e di audit (`creato_il`, `aggiornato_il`, invii, risoluzioni,
archiviazioni e scadenze relative) sono salvati nelle colonne `DateTime` come
UTC senza offset, secondo una convenzione applicativa unica compatibile con
SQLite e PostgreSQL. L'area admin li interpreta come UTC e li converte con
`ZoneInfo('Europe/Rome')`; l'etichetta visibile `CET` o `CEST` mantiene
distinguibili anche le due occorrenze della stessa ora durante il ritorno
all'ora solare. Le date e gli orari civili scelti per appuntamenti, corsi e
attività restano invece valori locali italiani. Non impostare `TZ` sul server
come sostituto di questa conversione.

I timestamp storici creati sul servizio Render vengono interpretati come UTC:
non serve riscrivere le righe né modificare lo schema. Dopo ogni deploy
verificare nell'admin almeno un istante noto e, nei test automatici, entrambi i
passaggi CET/CEST.

## Modelli principali

- `Admin`: utente dell'area riservata.
- `Appuntamento`: prenotazione sanitaria, relativo stato e presa visione dell’informativa raccolta dal modulo.
- `CallSonno`: richiesta breve, stato, slot Calendar e invito al questionario.
- `QuestionarioSonno`: risposte private raccolte soltanto dopo la call.
- `Corso`: singola data di corso/laboratorio.
- `Persona`, `RecapitoPersona`: anagrafica Pazienti 2.0 attiva e relativi recapiti normalizzati; dal cutover sono l'unica destinazione delle nuove scritture amministrative.
- `CalendarPatientDecision`: riferimento tecnico e decisione amministrativa che collega o esclude un evento Calendar per una persona, senza copiarne titolo, orario, descrizione o note. Il vincolo parziale consente un solo collegamento `linked` per evento; le esclusioni `rejected` restano specifiche per persona.

- `PersonaCorso`: anagrafica legacy mantenuta temporaneamente in sola lettura per i record precedenti; non riceve nuove righe dopo il cutover D-117.
- `ConsensoPrivacyPaziente`: tabella storica che conserva stato e data della presa visione associata alla specifica pratica; ogni riga punta a una sola anagrafica, legacy oppure v2.
- `AutorizzazioneImmagini`: consenso facoltativo per una singola persona, con finalità, canali, responsabilità genitoriale, versione dell’informativa e revoca.
- `IscrizioneCorso`: richiesta collegata, quando possibile, a corso e persona.
- `PercorsoAccompagnamento`: edizione del corso nascita completo.
- `IncontroAccompagnamento`: incontro di una specifica edizione.
- `PresenzaAccompagnamento`: registro presenze.
- `RegistroEvento`: log di email, sincronizzazioni ed errori parziali.
- `AttivitaAdmin`, `NotaAdmin`: prossime azioni e note cronologiche.
- `EmailOperativa`: copia esatta di destinatario, oggetto, corpo ed esito fino al termine applicabile alla pratica collegata.
- `PropostaSlot`, `BloccoAgenda`: proposte accettabili e pause/chiusure sincronizzate.
- `RegistroModifica`: audit amministrativo minimizzato.
- `CollegamentoPersona`: collegamento legacy mantenuto in sola compatibilità di lettura; le nuove associazioni usano le FK Pazienti 2.0 sulle pratiche.

La revisione `e8b1c4d7a902` può essere annullata soltanto prima della prima
decisione Calendar-paziente. Se la tabella contiene anche una sola riga, il
downgrade si interrompe per non eliminare collegamenti, esclusioni e audit.

Le regole di prodotto e i conteggi posti sono descritti in `SITE_MAP_AND_FLOWS.md`.

## Conservazione privacy

La revisione Alembic `b7d2e4f6a810` introduce la tracciabilità delle autorizzazioni immagini, del consenso specifico ai dati della gravidanza, della consegna in presenza dell’informativa ai terzi e dell’anonimizzazione. Il job giornaliero applica termini distinti senza cancellare i riepiloghi operativi:

- 6 mesi dalla chiusura per ricontatti senza prenotazione e richieste aziendali;
- 12 mesi dalla conclusione per iscrizioni a corsi, percorsi nascita e consulenze educative sul sonno;
- 24 mesi dalla conclusione per i dati organizzativi degli appuntamenti sanitari.

Alla scadenza vengono rimossi recapiti, codici fiscali, note, questionari, token e dati extra identificativi; corso, data, stato, posti e conteggi restano disponibili in forma anonima. Note amministrative e dettagli tecnici collegati vengono rimossi o minimizzati. Le copie email seguono lo stesso termine della pratica, salvo il termine di 24 mesi per le tipologie senza un termine più breve. Le autorizzazioni immagini restano separate perché devono documentare il consenso finché l’immagine è utilizzabile e la revoca interrompe ogni nuovo utilizzo.

La procedura tratta soltanto pratiche concluse, annullate, archiviate o attività terminate da almeno il relativo periodo. Documentazione sanitaria e fiscale soggetta a obblighi autonomi non viene rappresentata dalle tabelle organizzative anonimizzate e deve restare nei sistemi professionali competenti. Ogni esecuzione che modifica dati crea un evento aggregato `privacy`, privo di dati personali.

## Stati

- Appuntamenti: `In attesa`, `Confermato`, `Concluso`, `Assente`, `Annullato`.
- Call sonno: `In attesa`, `Confermata`, `Annullata`, `Conclusa`.
- Iscrizioni corso: `Nuova`, `Contattato`, `Confermato`, `Lista attesa`, `Invitato`, `Annullato`.
- Corsi: `Aperto`, `Completo`, `Chiuso`, `Annullato`, `Concluso`.
- Percorsi nascita: `Bozza`, `Aperto`, `Chiuso`, `Concluso`.

Le richieste corso senza data usano `tipo_richiesta = ricontatto`, mostrato in admin come `Da ricontattare`; non è uno stato aggiuntivo. Conservano il normale stato iniziale `Nuova`, occupano zero posti e proseguono poi negli stati corso già elencati. Il modulo unico della homepage registra anche la tematica scelta senza richiedere i dati amministrativi di un'iscrizione.

### Mail operative delle iscrizioni corso

- L’invio di un modulo pubblico o privato salva la richiesta in stato `Nuova` e manda soltanto l’alert interno a `MAIL_ADMIN_RECIPIENT`; non invia una ricevuta al partecipante.
- Per una richiesta collegata a una data, l’email del partecipante è obbligatoria perché costituisce il canale della successiva conferma.
- Il passaggio admin a `Confermato` invia la mail con corso, edizione e tipo di partecipazione. Un secondo passaggio sullo stesso stato non reinvia nulla.
- Il passaggio ad `Annullato` e lo spostamento individuale verso un’altra edizione inviano le relative comunicazioni. Lo spostamento di una richiesta ancora `Nuova` chiarisce che il posto resta non confermato.
- Il passaggio dell’intera edizione a `Annullato`, anche dal modulo di modifica, registra il timestamp di archiviazione, elimina l’evento Calendar e invia automaticamente l’avviso ai soli partecipanti `Confermato`; ripetere lo stesso stato non reinvia la mail. Il comando `Archivia` applica lo stesso flusso. Se manca il `google_event_id` locale, il sistema cerca prima l’evento tramite le proprietà private `studioEntity` e `studioEntityId`, evitando di dichiarare conclusa la cancellazione mentre l’evento remoto esiste ancora.
- Gli stati `Lista attesa` e `Invitato` non ricevono email: quando si libera un posto viene creata un’attività admin per il contatto telefonico. Il passaggio successivo a `Confermato` invia la normale conferma del posto.
- La modifica organizzativa di un’edizione viene salvata anche senza selezionare l’invio ai destinatari; la checkbox controlla soltanto gli aggiornamenti ordinari e non la persistenza o la sincronizzazione Calendar. L’avviso dovuto all’annullamento dell’intera edizione è automatico e indipendente dalla checkbox.
- Stato e nuova edizione vengono salvati prima dell’invio SMTP. Un errore email non annulla l’operazione: resta tracciato in `EmailOperativa` e `RegistroEvento` e viene mostrato nell’admin.

## Google Calendar e Arzamed

- Lettura e scrittura usano Google Calendar API con un unico account di
  servizio e lo scope limitato agli eventi. Non viene usato alcun URL iCal.
- La lettura chiede a Google le singole occorrenze degli eventi nell'intervallo
  giornaliero, comprese le ricorrenze espanse, e usa una cache controllata da
  `CALENDARIO_CACHE_SECONDI`.
- Ogni operazione costruisce un trasporto HTTP autenticato distinto: nessun
  client `httplib2` viene condiviso fra thread, richieste web e scheduler. Il
  timeout è limitato da `GOOGLE_CALENDAR_TIMEOUT_SECONDI` e le route web non
  eseguono retry sincroni prolungati.
- Le letture concorrenti della stessa giornata vengono accorpate. Dopo un
  errore, il circuito sospende temporaneamente nuovi tentativi e usa, quando
  disponibile, una copia non più vecchia di
  `CALENDARIO_CACHE_STALE_SECONDI`. Cache e circuito sono locali al processo;
  un futuro aumento dei worker richiederà un coordinamento condiviso oppure
  accetterà un tentativo per ciascun processo.
- Lo stesso account di servizio crea o aggiorna eventi quando appuntamenti o
  corsi vengono confermati; le call sonno vengono invece inserite subito come
  provvisorie per bloccare lo slot anche in Arzamed.
- Gli eventi creati in Arzamed espongono su Google Calendar inizio e fine
  effettivi, che il sito usa integralmente per rilevare i conflitti. Una
  richiesta sanitaria dal sito blocca inizialmente 30 minuti; prima di
  confermarla l'admin deve scegliere la durata effettiva, da 1 a 480 minuti. Il
  valore viene salvato in `Appuntamento.duration_minutes` e
  determina conflitti, disponibilità e fine dell'evento Calendar.
- L'account di servizio deve avere sul solo calendario operativo il permesso di
  modificare gli eventi, non quello di gestire la condivisione.
- Un conflitto con un evento Calendar impedisce la conferma di quell'intervallo,
  ma non elimina la richiesta: l'admin riceve un avviso e può modificarla. Un
  errore secondario durante la successiva scrittura Calendar non annulla invece
  la conferma già salvata.
- Ogni ora il job riprova prima le pratiche attive in stato `da_sincronizzare`, `errore` o `mancante` e invia all’amministratore un’unica email riepilogativa se ha effettuato almeno un tentativo. Se manca il `google_event_id`, cerca prima una corrispondenza tramite le proprietà private della pratica per non duplicare un evento creato prima di un timeout. Subito dopo, la riconciliazione confronta titolo, inizio e fine degli eventi collegati; `404/410` e una risposta con `status="cancelled"` indicano entrambi eliminazione esterna.
- L’ingresso in `/admin` esegue lo stesso confronto soltanto quando l’ultimo controllo del processo è più vecchio di `CALENDARIO_RICONCILIAZIONE_ADMIN_SECONDI`. Usa client isolato, timeout e circuito di D-080; un errore o una risposta non valida mostra un avviso ma non impedisce l’apertura dell’admin. Il deploy corrente usa un worker; con più worker la finestra resta locale al processo come la cache Calendar.
- Gli stati `difforme` ed `eliminato_esternamente` aprono un avviso prioritario, restano esclusi da autoretry, sincronizzazione in blocco e chiusura manuale generica. Una modifica temporale accettata da Calendar ricontrolla disponibilità, aggiorna il database, registra l’audit, riallinea il titolo canonico e invia l’email di spostamento. Un evento eliminato viene ricreato con nuovo ID senza email oppure porta al normale annullamento con email. `Decidi dopo` non modifica la pratica e non chiude l’anomalia.
- Gli eventi non creati dal sito vengono mostrati in agenda con titolo e orario, senza importarli né attribuirli automaticamente ad Arzamed. Non esiste un identificativo Arzamed nel database finché non sarà disponibile un’integrazione diretta stabile.

## Errori parziali

Il dato principale ha priorità:

- una prenotazione non deve andare persa se l'email fallisce;
- un'iscrizione non deve andare persa se Calendar fallisce;
- un corso non deve scomparire per un errore di sincronizzazione.

Dopo il salvataggio, gli errori secondari devono essere registrati in `RegistroEvento`. Quando l'errore riguarda un'azione admin, mostrare un avviso comprensibile senza fingere che l'intera operazione sia fallita.

Un errore Calendar non deve propagarsi come errore HTTP del sito: la pratica
locale resta salvata, la sincronizzazione passa in stato di errore e il primo
job orario utile ritenta automaticamente la scrittura. Il ciclo invia una sola
email con esito riuscito, fallito o parziale; un fallimento viene riprovato nel
ciclo successivo. In assenza di una copia
Calendar ancora valida, la disponibilità continua a includere i dati locali ma
non deve essere considerata una prova che Arzamed sia libero.

## Sicurezza

- CSRF manuale tramite `_csrf_token` di sessione; verificare ogni nuovo form che modifica dati.
- Rate limiting almeno su prenotazione e login.
- Cookie sicuri in produzione.
- Nessun segreto hardcoded.
- Nessun dato personale nei log oltre ciò che è realmente necessario.
- Confermare che la CSP autorizzi soltanto origini indispensabili.
- Proteggere route private e admin con autenticazione e controllo degli identificativi.
- Il lancio usa un solo account, senza ruoli o assegnazioni. La sessione permanente scade dopo 60 minuti di inattività e il login conserva il limite di cinque tentativi al minuto.

### Credenziale admin iniziale

Non esistono credenziali predefinite. In locale il primo amministratore si crea
con `flask --app app create-admin`, che richiede una password di almeno 16
caratteri. Su un database di produzione vuoto l'avvio richiede entrambe le
variabili `ADMIN_BOOTSTRAP_USERNAME` e `ADMIN_BOOTSTRAP_PASSWORD`; se una manca,
l'applicazione si arresta. Dopo il primo accesso riuscito, rimuovere entrambe le
variabili dal gestore dei segreti: l'account resta nel database e gli avvii
successivi non ne dipendono.

## Database e migrazioni

La baseline Alembic `56dda7f5137f` crea lo schema iniziale; la revisione corrente
del repository è `d4a7c2e9f610`, mentre l'ultima revisione verificata nella
preproduzione privata resta `d91e6b4f2a30` finché non viene eseguito un nuovo
deploy. Le revisioni aggiungono qualificazione, UTM e stato dei promemoria email
alla call sonno, rimuovono i campi del precedente promemoria WhatsApp, aggiungono
la durata effettiva, introducono la regia operativa admin, normalizzano le
difformità dei database SQLite legacy, portano `iscrizione_corso.data_corso` da
20 a 255 caratteri, rendono facoltativo `persona_corso.telefono` e introducono
schema, backfill e cutover di Pazienti 2.0. Un nuovo database, SQLite o
PostgreSQL, si prepara esclusivamente con:

```bash
flask --app app db upgrade
flask --app app db check
```

L'importazione di `app.py` non crea tabelle. `db.create_all()` resta confinato
agli helper di test e non viene usato per avviare o far evolvere staging e
produzione.

Per ogni modifica futura ai modelli:

1. generare `flask --app app db migrate -m "descrizione"` su un database di sviluppo aggiornato;
2. revisionare manualmente upgrade, downgrade, vincoli, nullability e valori esistenti;
3. provare upgrade su database vuoto e su una copia sintetica o anonimizzata rappresentativa;
4. eseguire `flask --app app db check` e la suite completa;
5. applicare la migrazione in staging prima della produzione.

Per adottare un database SQLite legacy già identico allo schema della baseline,
fare prima un backup e confrontare lo schema, quindi usare `flask --app app db
stamp head`. Il comando registra soltanto la revisione e non modifica le
tabelle. Se lo schema non è già allineato, eseguire prima le migrazioni una
tantum pertinenti su una copia e verificarne i dati. Non applicare direttamente
la baseline con `upgrade` a tabelle preesistenti.

Per database SQLite legacy, eseguire una sola volta e nell'ordine:

```bash
python3 migrazione_google_event_id.py
python3 migrazione_corsi_google_event_id.py
python3 migrazione_gestione_iscritti_corsi.py
python3 migrazione_registro_eventi.py
python3 migrazione_call_sonno.py
```

Non eseguire migrazioni una tantum alla cieca su dati reali. Fare prima un backup e verificare lo schema.

`migrazione_call_sonno.py` è idempotente anche quando `call_sonno` o
`questionario_sonno` esistono già: aggiunge soltanto le colonne additive
mancanti, conserva le righe presenti e non attribuisce retroattivamente la
presa visione dell’informativa, che resta falsa se non era stata registrata.


Se un database legacy possiede già le tabelle ma `alembic_version` è vuota,
identificare prima la revisione realmente rappresentata dallo schema, crearne
una copia e usare `stamp <revisione>` prima di `upgrade`. Non usare `stamp
head` per aggirare colonne mancanti: registra uno stato falso e non le crea.

La baseline è stata verificata generando anche SQL PostgreSQL e con prove
automatiche di upgrade ripetuto su database vuoto e adozione di uno schema
rappresentativo popolato. Non usare `db.create_all()` per database operativi.

## Backup e ripristino PostgreSQL

### Ripristino del backup reale Mac — 11 dicembre 2026

Autorizzazione specifica del committente: ripristinare su questo Mac un backup
reale in isolamento, non riportare dati personali e rimuovere la copia
temporanea al termine. È un’eccezione circoscritta al divieto ordinario di
accesso ai backup, non un’autorizzazione a leggere `.env`, database operativo,
credenziali o altri archivi. La chiave di recupero è stata utilizzata soltanto
dallo strumento age locale, senza mostrarne il contenuto.

Alle **13:08 circa, Europe/Rome**, è stata ripristinata la copia Mac creata il
**10 dicembre alle 22:00:02** (completamento del job alle 22:00:08). Manifest,
dimensione e SHA-256 dell’archivio cifrato di **179276 byte** coincidono. La
chiave privata disponibile corrisponde al destinatario pubblico configurato;
decifratura autenticata age riuscita. Non sono stati prodotti nuovi backup né
contattati Render, Healthchecks, SMTP o Calendar.

Procedura una tantum, senza importare l’applicazione:

1. Directory temporanea privata sul Mac, permessi 700; dump decifrato con
   permessi 600. Nessuna copia della chiave di recupero.
2. PostgreSQL **18.4** temporaneo, cluster nuovo e socket Unix nella directory
   privata, nessun listener TCP. Ambiente dei processi senza `DATABASE_URL`,
   configurazioni PostgreSQL ereditate o password del database operativo.
3. Restore con `--exit-on-error --single-transaction --no-owner --no-privileges`
   su database nuovo dedicato. Esito 0; **363 voci TOC**, **32 tabelle pubbliche**,
   revisione Alembic **`f4a2d9c61305`**.
4. Confronto dei blocchi COPY estratti dall’archivio con un nuovo dump del
   database ripristinato: **32 tabelle e 387 record** con conteggi e hash del
   contenuto identici, confrontati soltanto nel processo locale. Nessun record,
   hash dei record o informazione identificativa è stato stampato o conservato.
5. **Zero vincoli non validati** nello schema pubblico. Il checksum dell’archivio
   cifrato originale è invariato dopo la prova.
6. Arresto del cluster e rimozione del database, del dump decifrato e dei log
   temporanei. Assenza della directory verificata nuovamente dopo la pulizia.
   Nessuna cancellazione o variazione al backup originale, alla chiave o ai job.

Il primo tentativo nel sandbox di esecuzione si è fermato in `initdb`, dopo
aver verificato e decifrato l’archivio; i temporanei sono stati rimossi anche
in quel caso. Il successivo tentativo con permessi di esecuzione adeguati ha
completato restore, confronto e pulizia in circa **1,43 secondi**. Il tempo
riguarda una copia piccola: non certifica l’RTO di un database futuro più grande.

**Chiuso il collaudo di ripristino del backup reale Mac selezionato.** Non
certifica continuità dopo stop/riavvio, stato corrente del PC Windows, PITR
Render o corrispondenza con modifiche operative successive alla copia. Non
sono state ripristinate proprietà e ACL del server Render: il recupero dei
record e dello schema applicativo va distinto dal successivo ripristino di
ruoli, accessi e configurazione del servizio. Nessun avvio Flask, migrazione,
invio email, operazione Calendar o deploy.

### Livelli di protezione

1. **Render PITR:** obbligatorio prima dei dati reali. Sul workspace Hobby il database PostgreSQL a pagamento conserva una finestra point-in-time di 3 giorni. Un ripristino genera un nuovo database da verificare prima di cambiare `DATABASE_URL`.
2. **Export logico locale:** due job indipendenti Mac/Windows, dump custom cifrato age e SHA-256 (D-126–D-128). Stato corrente e procedure sono nella sezione seguente; il precedente script OpenSSL resta solo per compatibilità storica.
3. **Export Render manuale:** creare un export dalla sezione Recovery prima di migrazioni rischiose o interventi straordinari; Render conserva questi export per 7 giorni, quindi scaricarli se devono durare più a lungo.

Il database gratuito resta soltanto uno staging storico con dati fittizi e non
viene aggiornato né promosso. Il 23 agosto è stato creato il PostgreSQL pagato,
nuovo e senza dati commerciali o sanitari, previsto da D-061 e
`render.production.yaml`; il pannello Recovery ha confermato una finestra PITR
di tre giorni. Prima dei dati reali resta obbligatorio affiancargli l'export
logico cifrato esterno.

### Obiettivi e conservazione

- backup locale: Windows alle 21:00, Mac alle 22:00, con controllo dell'esito il mattino successivo;
- giornalieri: 14 giorni;
- settimanali: 8 settimane, copia della domenica;
- mensili: 12 mesi, copia del primo giorno del mese;
- restore test: mensile e prima di migrazioni o modifiche distruttive;
- RPO esterno: massimo 24 ore; PITR copre perdite più recenti nella propria finestra;
- RTO obiettivo: ripristino del servizio entro 8 ore lavorative.

Il PC può svolgere il ruolo di destinazione esterna perché è controllato
dall'attività, ma non è l'unica protezione: deve affiancare il PITR Render. Sono
obbligatori FileVault, password dell'account, aggiornamenti, cartella non
condivisa pubblicamente, spazio libero monitorato e una copia offline della
password di cifratura. I backup contengono dati personali e potenzialmente
sanitari anche se cifrati; non vanno sincronizzati su servizi personali non
valutati.

### Riscontro locale del 13 novembre 2026

Verifica in sola lettura di pianificazione e metadati operativi, senza avviare
export, leggere archivi o credenziali, inviare segnali o modificare Calendar:

- Mac: LaunchAgent caricato, ultimo codice di uscita 0, 72 esecuzioni registrate;
  pianificazione alle 22:00, all'accesso e ogni ora. Ultimo backup dichiarato
  `success/completato` nei metadati: 12 novembre 2026 alle 21:02:43 UTC
  (22:02:43 italiane). Anche il monitor riporta `success` per la stessa copia.
  `backup.py` e `install.py` installati nella cartella operativa privata sono
  identici alle rispettive copie nel progetto. Questa verifica non è un nuovo
  controllo di integrità o restore dell'archivio.
- Windows: restano valide le evidenze storiche sotto riportate; stato corrente
  dell'attività e ultimo backup non osservati. Non è disponibile accesso diretto
  al PC e la dashboard Healthchecks richiede una nuova autenticazione. Non
  dedurre continuità delle copie dalla sola installazione del 22 ottobre.

Gli script installati sulle macchine funzionano indipendentemente dal repository
del sito. Il push Nexi `88dc413` ha escluso gli script backup già non versionati;
il successivo consolidamento del 13 novembre include sorgenti Mac/Windows,
monitor e test, lasciando fuori archivi e credenziali. Non modifica le copie
installate o la pianificazione operativa.

Verifiche del consolidamento: 28 test backup superati, 5 prove native opt-in
saltate; suite completa 542 superati e 12 saltati, test JavaScript 55 superati.
I quattro errori precedenti erano nel test del retry Mac: la data simulata
dell'archivio veniva confrontata con l'orologio reale usato per lo stato di
completamento. Il test ora controlla anche tale orologio; nessuna modifica al
programma operativo di backup. Le prove native richiedono PowerShell o un
PostgreSQL temporaneo dedicato e non attestano lo stato corrente del PC Windows.

### Attivazione documentata Mac e Windows — 22 ottobre 2026

Le due macchine eseguono export indipendenti: non si replicano a specchio e non
richiedono porte aperte tra le reti. Il PC Windows normalmente acceso sostiene
l'obiettivo della copia entro 24 ore; il Mac può essere spento o in stop.
Le due reti non attestano due sedi fisiche distinte. Le copie online non sono
immutabili né sostituiscono PITR e chiave di recupero separata.

- **Windows:** il committente ha riportato BitLocker attivo, backup cifrato e
  controllo integri, decifratura riuscita e restore locale isolato con 28
  tabelle; database di collaudo eliminato. L'attività `SCStudioBackup`, account
  Windows corrispondente al profilo che ha configurato DPAPI, è pianificata alle
  21:00. Avvio da Task Scheduler del 21 ottobre 23:43:19: risultato 0 e stato
  `success`. Restano da provare esecuzione dopo disconnessione/riavvio; avviso
  remoto a 72 ore attivo come descritto sotto. Procedura:
  [pacchetto Windows](../scripts/windows-backup/README.md).
- **Mac:** FileVault confermato attivo; client PostgreSQL 18.4 e age 1.3.2
  disponibili. Pacchetto [macOS](../scripts/macos-backup/README.md) installato
  nella cartella privata `~/Library/Application Support/SCStudioBackup`.
  Collaudo sintetico completo dump/cifratura/decifratura/restore riuscito su
  PostgreSQL temporaneo, senza dati reali o chiave privata esistente. Primo
  backup reale cifrato riuscito il 22 ottobre, controllo locale di integrità
  superato e password dedicata salvata nel Portachiavi con inserimento locale
  del committente. LaunchAgent attivato alle 22:00: primo controllo automatico
  concluso con codice 0, export saltato perché già coperto dal backup manuale.
  Collaudo aggiuntivo del 22 ottobre: nuovo export reale eseguito da un job
  `launchd` temporaneo in background, accesso al Portachiavi senza inserimento
  interattivo, archivio integro, una sola esecuzione e codice 0; job temporaneo
  rimosso, pianificazione notturna invariata. Un primo job di collaudo con
  `launchctl submit` era stato rilanciato da macOS e ha creato copie aggiuntive
  valide: rimosso e sostituito per la verifica da un plist con `KeepAlive=false`.
  Nessuna copia reale cancellata. La prima esportazione alla scadenza delle
  22:00, il recupero fisico dopo stop/riavvio e il restore del nuovo archivio
  reale Mac non sono ancora collaudati.
- **Rete Render:** aggiunta con autorizzazione la sola regola `/32` dell'IP
  pubblico corrente del Mac, conservando invariata la regola Windows. Nessuna
  apertura indiscriminata. Con IP dinamici aggiornare solo la regola puntuale
  dopo verifica. Usare `studio_backup`, TLS `verify-full` e credenziali protette
  da DPAPI/Portachiavi, mai nei job o nella documentazione.

Il nuovo Mac usa la stessa chiave **pubblica** age del Windows. La chiave
privata di recupero, già copiata separatamente secondo conferma del committente,
non viene letta dalla procedura di backup. Pianificazione Mac prevista con
LaunchAgent: 22:00 locali, verifica all'accesso e tentativi orari solo se dovuti.
In stop recupera al risveglio; da spento non esegue e riparte solo dopo login.
Nessuna modifica alle impostazioni energetiche globali. Per gli avvisi remoti
vedere la sezione seguente; verificare comunque `logs/status.json` e `--check`.

Entrambe le destinazioni hanno ora una copia reale riuscita; non è ancora
attestata la continuità delle esecuzioni dopo stop/riavvio. Nessuna operazione su Calendar; nessun
avvio dell'applicazione durante dump e restore isolati. A5 (ex R5) resta aperta per i
collaudi mancanti e il controllo operativo degli errori.

Il collaudo autonomo Mac comprende 18 prove dedicate, incluso il ciclo reale
di strumenti PostgreSQL/age con dati sintetici e confronto dopo restore su
database isolato. Guasti simulati di Portachiavi, dump, verifica e cifratura
preservano la copia precedente, puliscono i temporanei e consentono un nuovo
tentativo riuscito; spazio insufficiente blocca prima di leggere credenziali.
Verificate anche corruzione, conservazione protetta, mutua esclusione,
scadenze/ora legale e permessi. Queste prove non attestano la consegna di un
avviso remoto. Non è stata interrotta la rete reale,
né messo il Mac in stop o riavviato. Il PostgreSQL temporaneo è stato arrestato
al termine; applicazione e Calendar non sono stati avviati.

### Monitor remoto dei backup — D-129

Su richiesta del committente sono stati creati nell'account Healthchecks dello
studio due controlli indipendenti, `Backup Mac` e `Backup Windows`, con periodo
71 ore e tolleranza 1 ora: avviso dopo 72 ore senza segnale di un nuovo backup
riuscito anche su una sola macchina. Integrazione email alla casella Gmail
dello studio già verificata, **solo down**; report mensili/settimanali/giornalieri
e reminder ripetuti disattivati, nessuna email di ripristino. Non è un reminder
di calendario e non interviene su Calendar.

Stato: servizio esterno configurato; Mac collegato e attivo dopo nuovo backup
reale riuscito, segnale confermato dal client e visibile in Healthchecks.
Email tecnica di prova inviata: Healthchecks riporta `Delivered`; ricezione
effettiva nella casella confermata dal committente. Windows aggiornato con i tre
file aggiuntivi verificati tramite SHA-256, URL protetto con DPAPI e prova
manuale riuscita. Il committente ha poi aggiornato l'azione dell'attività
esistente, riconfermando localmente la password dello stesso account Microsoft.
La modifica senza credenziale era stata rifiutata e verificata come non
applicata; nessuna attività è stata cancellata o ricreata. Definizione precedente
conservata in `config/SCStudioBackup-before-monitor.xml` sul PC, non nel repository.

Collaudo Windows tramite avvio dell'attività del 22 ottobre alle 00:49:34 locali:
stato finale `Ready`, `LastTaskResult=0`, nuovo backup `success/completato` alle
00:49:35 locali e monitor `success` alle 00:49:41; prossima esecuzione alle
21:00 del 22 ottobre. Esiti locali riportati dal committente tramite AnyDesk;
nessun accesso diretto dell'agente al PC. Verifica diretta della dashboard
Healthchecks: entrambi i controlli verdi, segnale Windows recente e distinto
da quello Mac. Entrambi i monitor sono quindi armati e attivi. Non è stato
simulato un guasto reale di tre giorni o un riavvio fisico delle macchine.
Un eventuale nuovo controllo `Never` non è armato: non inviare segnali fittizi.

Per preservare le correzioni già applicate sul PC, l'aggiornamento Windows è
un'aggiunta separata: `Backup-Monitored.ps1`, `StudioMonitor.psm1`,
`Enable-Monitor.ps1`. Non sovrascrive il backup o il modulo originali. Dopo
configurazione DPAPI e nuovo backup/segnale verificati, sostituire nell'unica
azione del task esistente il file `Backup.ps1` con `Backup-Monitored.ps1`,
conservando account, opzioni, eseguibile, orario e cartella di lavoro.
Collaudo sintetico del wrapper su PowerShell 7: nuovo successo invia il
segnale; errore e successo senza nuova data non lo inviano; codice di uscita
del vecchio backup preservato. Sintassi dei sette file PowerShell verificata.
Questa prova non certifica DPAPI o la rete sul PC Windows.

I client inviano un POST HTTPS vuoto soltanto dopo una nuova copia con codice
0, non per controlli di integrità, esecuzioni saltate o singoli errori. Il
monitor vede IP/orario ma non riceve dati clinici, log, credenziali database o
contenuti degli archivi. URL univoci protetti nel Portachiavi Mac o con DPAPI
Windows, mai nel repository o nei job. Timeout breve, TLS verificato e nessun
reindirizzamento. Errori di consegna in `logs/monitor.json`, senza invalidare
il backup. Nessun reinvio di vecchi successi che sposti in avanti le 72 ore.
Il guasto del monitor può produrre un avviso prudenziale anche con backup
locale riuscito: confrontare sempre lo stato locale. Conservazione in avviso
(codice 2) non invia segnali: regola conservativa finché l'esito non torna 0.

Procedure: [Mac](../scripts/macos-backup/README.md#avviso-remoto-dopo-72-ore),
[Windows](../scripts/windows-backup/README.md#avviso-remoto-opzionale-dopo-72-ore--aggiornamento-22-ottobre).
Gate iniziale del monitor superato: nuovi export, segnali distinti ricevuti e
email tecnica consegnata e confermata. Verificare nel normale esercizio le
scadenze delle 21:00 Windows e delle 22:00 Mac; restano separati i collaudi
fisici dopo stop/riavvio e il restore dell'archivio reale Mac.

### Procedura storica OpenSSL Mac (non usare per i nuovi archivi age)

Le istruzioni seguenti e la vecchia sezione di preparazione descrivono lo stato
precedente a D-128, non quello operativo corrente riportato sopra. Il restore
OpenSSL è esclusivamente per file `.enc`; per `.age` seguire i pacchetti dedicati.

Installare una versione di client PostgreSQL uguale o più recente del server.
Sul Mac di gestione sono stati installati PostgreSQL 18.4 e i relativi
`pg_dump`, `pg_restore` e `psql` tramite Homebrew. Scegliere una cartella
dedicata il cui percorso termini obbligatoriamente con `sc-studio-backups`.

Salvare l'URL esterno Render e una password di cifratura casuale di almeno 20
caratteri nel Portachiavi macOS, senza inserirli nella cronologia della shell:

```bash
security add-generic-password -U -s sc-studio-render-database-url -w
security add-generic-password -U -s sc-studio-backup-password -w
```

I comandi chiedono il valore in modo interattivo. Conservare la password di
cifratura anche offline, separata dal PC: senza di essa i backup sono
irrecuperabili.

Esecuzione manuale, usando un percorso di esempio da sostituire:

```bash
BACKUP_ROOT=/percorso/sc-studio-backups scripts/backup_postgres.sh
```

Programmare lo stesso comando ogni giorno alle 21:00 con `launchd`, usando
`StartCalendarInterval`, dopo la creazione del database Render. Il job non deve
contenere segreti: gli script li leggono dal Portachiavi. Se il Mac dorme,
l'esecuzione programmata viene recuperata al risveglio; se è spento non è
garantito il recupero prima della successiva scadenza. Prevedere un controllo
all'accesso e un nuovo tentativo quando rete e destinazioni sono disponibili.
Controllare data e checksum dell'ultimo file ogni mattina. Log e notifiche
automatiche vengono configurati insieme al database reale, senza registrare
l'URL di connessione.

### Ridondanza fisica confermata; automazione ancora da configurare

Aggiornamento del 21 ottobre 2026: il pacchetto Windows e le istruzioni sono in
[`scripts/windows-backup/README.md`](../scripts/windows-backup/README.md),
secondo D-127. Implementa configurazione locale protetta da DPAPI, cifratura age
autenticata, backup PostgreSQL, integrita, conservazione e verifica di decifratura.
Non installa job, non abilita connessioni Render e non configura notifiche email
o remote. Il nucleo ha superato il collaudo sintetico su macOS/PowerShell e
PostgreSQL temporaneo; ACL, DPAPI, TLS e pianificazione vanno verificati sul PC
Windows. Non equivale a un backup reale gia attivo. Il vecchio script macOS
OpenSSL mantiene il suo formato; non usarlo per decifrare archivi `.age`.

D-126 conferma per ora Mac e un computer Windows dedicato ai backup, collegato
a un'altra rete, senza introdurre il backup S3 proposto in chat. Il committente
ha confermato Windows 11 Pro 25H2, normalmente acceso e connesso. Entrambi usano
la memoria interna: non sono richiesti supporti USB. Restano da definire
percorsi, disponibilità del Mac e accessi sicuri.

Con le reti separate, la configurazione ora raccomandata è eseguire due backup
indipendenti direttamente da Render, uno su ciascun computer. Il secondo non
dipende così dall'accensione del Mac e non occorrono cartelle condivise o porte
aperte tra le due reti. Questo modifica la precedente proposta di replica dal
Mac, non un sistema già installato. Ogni macchina necessita di client PostgreSQL,
accesso sicuro al database e cifratura locale; preferire credenziali dedicate e
limitate, da autorizzare separatamente. Non salvare segreti nei file dei job.

Il Mac usa `launchd`; Windows dispone ora del pacchetto dedicato, ancora da
installare e configurare con Utilità di pianificazione, recupero delle esecuzioni
mancate e nuovi tentativi su errore. Lo script Bash macOS non è un job Windows.
Usare cartelle private non sincronizzate automaticamente in iCloud/OneDrive,
con cifratura del disco e del singolo archivio, conservazione e controllo dello
spazio su entrambe le destinazioni. Le copie devono essere datate e verificate,
non sincronizzate a specchio. Gli orari possono essere sfalsati ma non sono
ancora concordati. Il blocco automatico dell'applicazione non è richiesto.

Il pacchetto Windows implementa pubblicazione della cartella completata,
checksum, controllo dello spazio e verifica della copia entro 24 ore. Prima
di automatizzare restano il collaudo sul PC e la configurazione di tentativi
e monitoraggio degli errori. Non dichiarare riuscita la
ridondanza finché entrambe le destinazioni non sono verificate. Avvisi eseguiti
solo su un PC spento non possono notificare il guasto mentre è spento; il
controllo operativo dell'ultima copia resta necessario.

Le due reti non dimostrano da sole due sedi fisiche distinte. La password di
decifratura va conservata in modo recuperabile ma separato dai file. Due copie
online non equivalgono a una copia offline/immutabile; il PITR resta un livello
separato. Gli accessi di rete al database richiedono una verifica dedicata: il
Blueprint prevede `ipAllowList: []`; non aprire automaticamente PostgreSQL a
Internet per abilitare i due client. Con IP dinamici occorre concordare un
accesso controllato, non autorizzare indiscriminatamente tutti gli indirizzi.

Prima del GO servono un backup reale riuscito, la verifica delle copie e un
restore su un database isolato, con applicazione, scheduler, email e Calendar
disattivati finché non sia predisposto un ambiente di collaudo sicuro. Nessun
backup reale, accesso al Portachiavi o job è stato attivato con questa revisione
documentale o con la preparazione del pacchetto. Non sono autorizzate operazioni
su Calendar.

### Ripristino

Creare sempre un database PostgreSQL vuoto e distinto. Non ripristinare sopra il
database operativo. Salvare temporaneamente il relativo URL nel Portachiavi:

```bash
security add-generic-password -U -s sc-studio-restore-database-url -w
scripts/restore_postgres.sh /percorso/sc-studio-backups/daily/NOME.dump.enc
```

Lo script verifica SHA-256, rifiuta destinazioni con tabelle, decifra in una
cartella temporanea con permessi restrittivi, usa `pg_restore` in una transazione
e conta le tabelle ripristinate. Dopo il restore verificare almeno revisione
Alembic, conteggi per tabella, login amministrativo e un flusso fittizio; solo
allora cambiare `DATABASE_URL`. Rimuovere dal Portachiavi l'URL temporaneo quando
non serve più.

### Evidenza del restore test iniziale

Il 20 luglio 2026 è stato eseguito un test completo su PostgreSQL 18.4 locale
temporaneo con soli dati sintetici: migrazione Alembic, dump custom, cifratura,
checksum, ripristino in database vuoto e verifica finale. Risultato: 12 tabelle
pubbliche, una riga admin sintetica, una prenotazione sintetica e revisione
`56dda7f5137f` correttamente recuperate. Server, database e backup temporanei
sono stati eliminati dopo il test.

## PAZ-A2 — backfill identità Pazienti 2.0 (solo per database non vuoti)

> Stato operativo: PAZ-A2 è integrata e verificata con dati sintetici su SQLite
> e PostgreSQL. Non è mai stata eseguita su dati esterni e non va avviata sul
> database Render dichiarato vuoto: in quel caso PAZ-A3 deve chiudersi come
> preflight senza scritture, secondo D-117.

### Sicurezza dei database di test

La configurazione applicativa `testing` usa **sempre** `sqlite:///:memory:` e
ignora qualunque `DATABASE_URL` presente nella shell o nel file `.env`. Questa
regola è intenzionale: la suite principale usa `db.create_all()` e
`db.drop_all()` e non deve mai poter raggiungere un database esterno.

Il gate PostgreSQL PAZ-A2 usa una configurazione distinta, selezionata soltanto
dalla suite opt-in:

```bash
FLASK_ENV=paz_a2_postgres_testing \
PAZ_A2_TEST_DATABASE_URL='postgresql+psycopg://.../database_usa_e_getta' \
pytest -q tests/test_patient_a2_postgres.py
```

Regole obbligatorie:

- usare esclusivamente `PAZ_A2_TEST_DATABASE_URL`; non usare `DATABASE_URL` per
  questo gate;
- il database deve essere dedicato ai test e usa-e-getta;
- la suite deve verificare esplicitamente `postgresql` come dialetto e lo schema
  casuale atteso prima di migrazioni/apply;
- non usare mai database di sviluppo condiviso, staging o produzione;
- in assenza della variabile dedicata i test PostgreSQL A2 devono risultare
  skip, non ripiegare su un database ordinario.

### Gate prima di dry-run/apply

Prima di qualunque esecuzione A2 autorizzata su una copia controllata:

```bash
flask --app app db upgrade
flask --app app db check
pytest
pytest -q tests/test_patient_a2_postgres.py   # con database test dedicato

git diff --check
```

Verificare inoltre HEAD Git/build revision, head Alembic e che
`Appuntamento.persona_id`, `CallSonno.persona_id` e
`IscrizioneCorso.persona_v2_id` siano ancora tutti NULL.

### Dry-run e apply

Il dry-run è il comportamento predefinito e produce un piano firmato:

```bash
flask --app app patients backfill-identities \
  --dry-run \
  --plan-file /percorso/privato/paz-a2-plan.json \
  --report-file /percorso/privato/paz-a2-dry-run-report.json
```

L'apply richiede un piano esistente e valido:

```bash
flask --app app patients backfill-identities \
  --apply \
  --plan-file /percorso/privato/paz-a2-plan.json \
  --report-file /percorso/privato/paz-a2-apply-report.json
```

Non usare flag o procedure per aggirare firma, TTL, revisione codice, blocker,
fingerprint source/target o lock transazionale.

### Custodia e retention degli artefatti

Piano e report sono artefatti pseudonimi riservati:

- devono essere creati fuori da directory pubbliche e non vanno committati;
- il piano usa permessi `0600`, scrittura atomica e rifiuto dei symlink;
- piano e report non devono contenere nomi, CF, telefoni, email, note o altri
  valori identificativi in chiaro;
- il piano viene eliminato dopo un apply riuscito;
- se l'apply fallisce, conservare il piano solo per il tempo strettamente
  necessario alla diagnosi, con limite operativo iniziale di 24 ore;
- non includere questi artefatti nei backup ordinari o nella documentazione.

`SECRET_KEY` deve essere stabile e adeguata: una chiave effimera o troppo corta
blocca la produzione/applicazione di un piano verificabile.

### Errori, report e recovery post-commit

Gli errori dell'apply devono attraversare il confine CLI soltanto come codici
sanitizzati; non devono essere esposti messaggi SQL, statement, parametri o
catene di eccezioni contenenti PII.

Quando esiste già un piano valido, il failure report indica almeno `run_id`,
`error_code` e una fase stabile (`preflight`, `lock`, `revalidation`, `write` o
`audit`). Il report viene prodotto solo dopo il rollback della transazione di
backfill.

L'audit di successo è committato nella stessa transazione del backfill. Se,
dopo quel commit, falliscono esclusivamente la scrittura del report o la
cancellazione del piano, **non** tentare rollback del backfill già riuscito:

1. verificare l'evento di successo `pazienti_v2` e i conteggi minimizzati;
2. verificare lo stato DB con una nuova sessione;
3. rigenerare/conservare manualmente solo l'artefatto operativo necessario;
4. eliminare il piano quando la diagnosi è conclusa;
5. non rilanciare automaticamente lo stesso piano che prevedeva scritture:
   dopo un apply riuscito deve risultare `STALE_TARGET`.

### Confini della tranche

PAZ-A2 non deve:

- inferire `nome`/`cognome`;
- creare minori o `RelazionePersona`;
- copiare note legacy;
- deduplicare o fondere persone;
- valorizzare FK delle pratiche;
- modificare route/UI;
- eseguire cutover o cleanup legacy.

## PAZ-A3/A4 — preflight e cutover diretto sul database Render vuoto

Il deploy resta un'operazione separata e richiede approvazione esplicita. Il
controllo di database vuoto deve avvenire **prima** di qualunque migration A1/A4.
Il Blueprint di produzione/preproduzione esegue quindi il gate read-only come
prima operazione del `preDeployCommand`:

```bash
python patient_cutover_preflight.py --allow-applied
flask --app app db upgrade
flask --app app db check
flask --app app bootstrap-admin
```

Al primo cutover `patient_cutover_preflight.py` non importa `app.py`: legge
soltanto `alembic_version`, metadati dello schema e `COUNT(*)`, senza selezionare
né stampare PII e senza eseguire scritture. Accetta esclusivamente le revisioni
pre-A1 note della catena Render da `d91e6b4f2a30` a `c9e1f4a7b260`; lo schema
deve essere coerente con quella fase e i conteggi di anagrafiche, pratiche,
collegamenti e consensi devono essere tutti zero **prima** che `db upgrade` possa
partire.

`--allow-applied` non aggira il controllo del primo cutover. Serve soltanto a
rendere idempotente il hook nei deploy successivi: quando la revisione è già
`d4a7c2e9f610` o una revisione post-A4 esplicitamente riconosciuta, il gate
verifica che lo schema previsto per quella revisione sia completo e restituisce
`status: cutover_gia_applicato` senza pretendere che un database ormai in uso
torni vuoto. Il comando Flask `flask --app app patients preflight-cutover` resta
disponibile come controllo diagnostico stretto: a revisione A4 esegue anche i
conteggi e quindi segnala un database non vuoto.

Correzione locale del 14 novembre 2026: un tentativo di deploy ha riportato
`PAZ_A3_REVISIONE_NON_VALIDA` con database alla revisione Nexi sonno
`f3c8a1b6d902`, prima di eseguire `db upgrade`. Il gate riconosce ora sia questa
revisione sia `b7e2d9c4a601` del collaudo corsi, oltre ad A4 e Calendar.
Richiede le tabelle post-A4 previste per ciascuna revisione; revisioni sconosciute
e schemi incompleti restano bloccati. Un test confronta l'elenco riconosciuto con
l'intera catena Alembic successiva ad A4, così una nuova migrazione richiede anche
l'aggiornamento del gate. La sequenza di pre-deploy resta invariata: non usare
`stamp`, downgrade o rimozione del controllo per risolvere questo errore.
La correzione e i test locali non attestano un nuovo deploy Render riuscito.
Verifica locale: 41 test integrati/migrazioni superati; suite completa con
587 superati e 12 saltati. Aggiunta anche la prova esplicita che
`--allow-applied` non ammetta un database pre-A1 non vuoto: 20 test mirati del
gate superati dopo quest'ultima aggiunta. Nessuna operazione sul database Render.

Se la revisione non è ammessa, lo schema è inatteso, il preflight non è
eseguibile o anche un solo conteggio del primo cutover è diverso da zero:

1. interrompere il deploy/collaudo;
2. non eseguire automaticamente PAZ-A2 o altre scritture correttive;
3. identificare se i record sono sintetici o reali senza copiarli nei log;
4. decidere separatamente se svuotare il database di test oppure applicare il
   percorso controllato A2/A3 per un database da preservare.

Con preflight verde, il collaudo privato A4 usa esclusivamente dati sintetici e
verifica almeno:

- creazione, modifica, ricerca e scheda di una persona in Pazienti 2.0;
- collegamento di appuntamento, call sonno e iscrizione corso alle FK v2 in
  **tutti** i percorsi che portano una pratica allo stato confermato;
- stop esplicito e rollback se un codice fiscale identifica più anagrafiche
  attive;
- assenza di nuove righe in `persona_corso` e `collegamento_persona`;
- storico e consensi senza dati personali nei log;
- logout e pulsante Indietro del browser, con nuova autenticazione richiesta;
- resa e uso da tastiera dell'admin a 1440 px e 390 px.
- ricerca locale e Calendar con informativa sulla trasmissione del testo, risultati paginati e nessuna descrizione esterna resa nell’HTML;
- caricamento Calendar su richiesta nella scheda paziente, conferma e rifiuto manuali con CSRF e audit, unicità del collegamento, sola lettura delle anagrafiche archiviate e avviso esplicito per indisponibilità o risposta parziale;
- esclusione e coda operativa idempotente degli eventi creati dal sito ma rimasti privi di collegamento locale.

Al termine eliminare i record sintetici prima di qualunque uso reale. Dopo la
prima identità v2 non usare il downgrade Alembic A4: il rollback strutturale non
può ricostruire in modo sicuro lo stato applicativo successivo al cutover. Un
eventuale reset del database vuoto o un deploy correttivo richiedono una
decisione esplicita. PITR e backup cifrato restano obbligatori prima del primo
dato reale.

## Comandi locali

```bash
source venv/bin/activate
pip install -r requirements.txt
python3 -m flask --app app db upgrade
python3 -m flask --app app run
pytest
git diff --check
```

Aggiornare `requirements.txt` solo quando cambia realmente una dipendenza e controllare le differenze prodotte.

## Checklist di deploy

La sequenza corrente è in [PRE_GO_LIVE_CHECKLIST.md](PRE_GO_LIVE_CHECKLIST.md). Al primo cutover il preflight deve sempre precedere `db upgrade`; con schema A4 già applicato non si richiede un nuovo database vuoto. I controlli seguenti restano riferimenti tecnici, non una riapertura del lavoro PayPal sospeso.

- Stato Git pulito e commit identificabile.
- Tutti i test superati.
- Migrazioni provate su una copia dei dati.
- Backup e procedura di ripristino verificati.
- `FLASK_ENV=production`, `SECRET_KEY` stabile e segreti configurati.
- `PUBLIC_BASE_URL` coincide con il dominio definitivo ed è indipendente
  dall'host `onrender.com`.
- Credenziale admin predefinita rimossa o sostituita.
- HTTPS e cookie sicuri verificati.
- Email reali testate con mittente corretto.
- Promemoria email delle call collaudati a 24h e 2h, inclusa la prevenzione dei duplicati.
- Lettura e scrittura Calendar testate con permessi minimi.
- Riconciliazione Calendar testata su modifica e cancellazione originate da Arzamed, più scrittura forzata dopo confronto.
- Giornata amministrativa simulata completata su desktop e mobile: richieste, urgenze, appuntamenti, corsi, lista d’attesa, attività ed errori.
- GA4 caricato solo dopo consenso.
- Privacy, cookie e policy operative validate.
- Log controllati e privi di dati personali superflui.
- Nome del logo normalizzato in `static/img/logo.png` e coerente con i riferimenti applicativi sui filesystem Linux case-sensitive.
- Controllo visivo desktop/mobile completato.

## Vista mensile e richieste organizzative

Dal 13 agosto 2026 il codice locale include:

- vista mensile dell’agenda, con massimo tre impegni sintetici per giorno, anteprima operativa dopo un secondo di hover e accesso alla vista giornaliera per il dettaglio;
- creazione manuale di appuntamenti anche senza telefono o email, subordinata a conferma esplicita e registrazione dei contatti mancanti nell’audit; gli errori restano nello stesso modulo senza cancellare i valori;
- selezione della data tramite calendario nativo e dell’orario tramite menu separati per ore e minuti, con granularità di cinque minuti;
- modulo pubblico `/aziende-e-gruppi`, limitato a cinque invii al minuto e protetto da CSRF;
- conferma al referente e avviso allo studio tramite la stessa infrastruttura SMTP tracciata;
- attività automatica alla ricezione e sostituzione della prossima attività quando cambia lo stato;
- proposta manuale inviata soltanto dopo conferma esplicita dell’operatore, con copia conservata nel registro email;
- conversione in corso privato con stato `Chiuso`, visibile in agenda e sincronizzato su Calendar ma escluso dalle date pubbliche;
- quiz `/da-dove-parto` eseguito solo nel browser, senza richieste di rete o persistenza delle risposte, con passaggi avanti e indietro che riusano direzione, durata e giunzione visiva delle transizioni laterali del sito.

La tabella è introdotta dalla revisione Alembic `c84f2d1a9e70`, successiva a `a13d8f7c2b40`. Prima di distribuire il codice eseguire `flask db upgrade` su una copia o su un database vuoto, quindi `flask db check`. D-084 prova l'infrastruttura SMTP/Calendar condivisa nella preproduzione privata, ma non il flusso organizzativo qui descritto: conversione, capienza, comunicazioni e Calendar del corso riservato conservano un collaudo specifico.

## Dati esclusi dalla documentazione

Non aggiungere a `docs/`:

- contenuto di `.env`;
- database o backup reali;
- JSON degli account di servizio;
- elenchi iscritti, pazienti o partecipanti;
- feedback non anonimizzati o prove di consenso.


### Confronto commissioni Scalapay/Alma — 11 dicembre 2026

Ricerca su fonti ufficiali, nessuna registrazione, richiesta commerciale o
integrazione avviata. Per D-156 sono interessati i soli percorsi da 200 e
320 EUR; la mirata resta a 75 EUR e non è rateizzabile.

[Alma, listino italiano](https://almapay.com/it-IT/prezzi): offerta standard
fino a un milione di euro di fatturato, senza installazione o canone mensile.
Commissioni interamente a carico dello studio, senza spese al cliente:

| Piano | Percentuale pubblicata | Commissione su 200 EUR | Commissione su 320 EUR |
|---|---:|---:|---:|
| Due rate | 3,60% | 7,20 EUR | 11,52 EUR |
| Tre rate | 3,80% | 7,60 EUR | 12,16 EUR |
| Quattro rate | 4,60% | 9,20 EUR | 14,72 EUR |

Calcoli delle sole percentuali, senza eventuali imposte o altre condizioni
contrattuali. Il listino ammette variazioni per rischio e maggiorazioni per
American Express e carte aziendali. La tariffa effettiva del conto è da
confermare; [CGV Alma, articolo 8.3](https://almapay.com/it-IT/legale/termini-e-condizioni).

[Scalapay, costi esercenti](https://merchant-help.scalapay.com/hc/it/articles/38240367839261-Quanto-costa-attivare-Scalapay): la fonte ufficiale rinvia a registrazione e
successiva comunicazione email di costi personalizzati. Nessuna percentuale
pubblica confermata; nessun costo ipotizzato né confronto quantitativo
presentato come preventivo. Il costo al cliente delle rate non equivale alla
commissione dell’esercente.

L’ammissibilità della consulenza sonno, l’esclusività del percorso rateale,
le commissioni effettive e il funzionamento del conto non sono certificati da
questa ricerca. Il successivo chiarimento [D-156](DECISIONS.md#d-156--importi-sonno-e-formule-ammesse-alla-rateizzazione) conferma Nexi e PayPal per il sito; questo confronto non avvia integrazioni Scalapay o Alma.

## Migrazione delle verifiche recapiti — 12 dicembre 2026

Il ramo completo introduce `a157c012d901`, successiva a `f4a2d9c61305`: aggiunge `patient_contact_review` con indice univoco delle proposte pendenti. Nessun recapito o ordine storico viene modificato dalla migrazione. Il preflight riconosce entrambe le revisioni e richiede la nuova tabella quando la revisione è già applicata.

Migrazione e `flask db check` vanno eseguiti su un database sintetico o una copia autorizzata. Questa sessione non applica la migrazione al database locale operativo né al servizio pubblico. Prima del futuro rilascio del ramo completo occorrerà applicare la migrazione con la normale procedura di backup e deploy, su ordine esplicito. La vetrina resta invariata.

Comportamento amministrativo approvato: [D-157](DECISIONS.md#d-157--verifiche-amministrative-e-correzioni-della-revisione-completa).

### Preparazione GA4 per la vetrina — 12 dicembre 2026

Il committente ha richiesto di iniziare la configurazione Analytics già con la
vetrina. Questa preparazione non autorizza il deploy del sito completo o una
modifica a `main`. Usare lo stesso stream web del dominio definitivo anche dopo
il passaggio al sito completo, mantenendo distinti i clic dalle richieste concluse.

Configurazione salvata e verificata nell’interfaccia Google il 12 dicembre 2026:

- Account Google titolare scelto dal committente: `sc.studioinfermieristico@gmail.com`.
- Account Analytics: `SC Studio` (`420261338`); proprietà:
  `S.C. Studio Infermieristico` (`569469098`).
- Stream web: `SC Studio`, `https://scstudioinfermieristico.it/`;
  ID stream `16537396955`, ID misurazione **`G-28DCWD5XPG`**.
  Questi identificativi non sono credenziali.
- Fuso `Europe/Rome`, valuta EUR; nessun collegamento Ads, Google Signals,
  dati forniti dagli utenti o personalizzazione pubblicitaria. Condivisioni
  facoltative dei dati disattivate.
- Misurazione avanzata disattivata: niente raccolta automatica di interazioni
  con moduli, ricerche, download o URL dei link esterni. Le visualizzazioni sono
  inviate dalla configurazione del tag, con URL e titolo controllati dal sito.
- Conservazione eventi e dati utente: due mesi, senza rinnovo su nuova attività.
- Dati granulari di posizione/dispositivo disattivati; personalizzazione annunci
  non consentita in tutte le 307 regioni. Google Signals non attivato; i dati
  forniti dagli utenti risultano non disponibili per la categoria `Salute`.
- Dimensione personalizzata salvata: `Nome CTA`, ambito Evento, parametro
  `conversion_name`, per leggere il nome della CTA. `conversion_click` misura soltanto intenzione: non marcarlo
  come iscrizione, acquisto o richiesta completata. Gli eventi di completamento
  saranno progettati e collaudati con i relativi flussi del sito completo.
- Non aggiungere filtri distruttivi immediati: verificare prima il traffico di
  prova e quello interno con filtri in stato di test.

Protezioni predisposte localmente nel ramo completo: elenco chiuso di pagine
pubbliche in `ANALYTICS_PUBLIC_PAGES`; ID assente sulle altre pagine e sui POST,
con la sola eccezione della privacy per i controlli del consenso, senza metadati
di misurazione. [Allineamento del 13 dicembre](#consenso-analytics).
Admin, prenotazioni, questionari, offerte private, richieste di interesse e
aziende, esiti e pagine non trovate sono esclusi. Le CTA inviano soltanto nome
statico e percorso pubblico; non inviano URL di destinazione, testo dei moduli,
identificativi personali o token. `page_location` è costruito dall'origine
pubblica e dal percorso ammesso, senza query/frammenti; il referrer è limitato
alla sola origine. I nuovi cookie GA sono limitati all'host; la revoca imposta
anche il flag di disabilitazione della proprietà caricata.

Stato aggiornato: account, proprietà e stream creati; il committente ha completato
il passaggio dei termini nell’interfaccia durante la configurazione. La home GA4
segnala che non sono stati ricevuti dati e lo stream segnala raccolta non attiva.
ID non impostato sul servizio operativo e nessun deploy eseguito. Prima della
raccolta reale restano validazione dell’informativa/configurazione, pubblicazione
della sola integrazione autorizzata e collaudo nel dominio definitivo. Lo snippet
generico proposto da Google non va incollato direttamente nei template: usare
l’integrazione esistente subordinata al consenso e alle pagine ammesse. Applicare una
patch circoscritta alla vetrina soltanto con autorizzazione pertinente, preservando
il vincolo su `main` e senza distribuire per questo il ramo completo. Non serve
rendere pubblico il sito completo per iniziare la preparazione GA4.

Riferimenti tecnici: [configurazione dei parametri GA4](https://developers.google.com/analytics/devguides/collection/ga4/reference/config),
[eventi della misurazione avanzata](https://support.google.com/analytics/answer/9216061),
[consenso base](https://developers.google.com/tag-platform/security/guides/consent?consentmode=basic).

## Collaudo locale gestione corsi, 16 dicembre 2026

Solo ramo `codex/sito-completo`, dati sintetici e integrazioni simulate. Nessun deploy o modifica alla vetrina. Per ogni comando: `PYTHON_DOTENV_DISABLED=1 FLASK_SKIP_DOTENV=1 FLASK_ENV=testing`; non caricare `.env` o database reali.

Catena additiva: `a157c012d901` → `b416c0a12001` (incassi/correzioni) → `c516c0a12001` (inviti/riserva recupero). Il preflight riconosce entrambe le nuove revisioni; le migrazioni non convertono le condizioni storiche. Prima di un rilascio autorizzato usare backup, preflight, upgrade e db check; un downgrade dopo scritture richiede una valutazione esplicita di conservazione delle evidenze.

Prove locali: `venv/bin/pytest -q --disable-warnings` **989 passati, 16 saltati** (ultimo collaudo completo dopo la correzione finale dei cambi stato generici su posizioni con incassi/assenze registrati; regressioni corsi dedicate **81 passate**, gate PostgreSQL prenotazioni e incassi ripetuti **2 passati**); `node --test tests/js/*.test.js` **84 passati**. Gate con `BOOKING_TEST_DATABASE_URL` impostato esclusivamente su PostgreSQL temporaneo e schema eliminabile: `tests/test_booking_postgres.py tests/test_course_receipts_postgres.py tests/test_course_recovery_postgres.py tests/test_migrations.py tests/test_patient_integrated_regressions.py`, **53 passati**. Include gare posti, inviti/completamento/rinuncia, incasso/correzione, preflight e roundtrip delle due migrazioni additive con verifica schema. Il roundtrip è provato su SQLite vuoto; i gate PostgreSQL verificano le transazioni concorrenti, non un ripristino di produzione.

Browser Chrome locale a 1440/390: cinque sezioni, filtri e tastiera; popup saldo, storico correzioni, attesa/associazione calendario e modulo privato recupero. Verificati inoltre recuperi svezzamento con due bambini e allergie/metodo, campi Academy BLS-D, label/focus/tastiera e contenimento; storico correzioni e destinatario effettivo del calendario controllati dopo il salvataggio con `tests/browser/admin-course-dynamic-recovery-qa.py`. Fixture ripetibile `tests/browser/admin-course-fixture.py` su loopback 5080, con `QA_WIDTH=1440` o `390` per `tests/browser/admin-course-final-qa.py`; riavviare la fixture fra le larghezze per ripristinare lo stato sintetico. La navigazione completa usa `tests/browser/admin-course-navigation.py` e fixture di fase 1 su 5079. Evidenze e limiti dettagliati nel registro locale `.superpowers/sdd/2026-12-16-admin-course-operations/task-6-report.md`.

SMTP simulato non prova consegna reale, inbox o assenza di duplicati dopo crash fra consegna e commit. Calendar, gateway, invii reali, pubblicazione condizioni e distribuzione non verificati né attivati. I controlli pubblici automatico/attesa/annullo e promemoria sono coperti dai test applicativi; revisione indipendente finale conclusa: unico rilievo sui cambi stato generici corretto e ricontrollato senza rilievi aperti nella correzione. Restano distinti i gate live di rilascio.

## Verifiche tecniche del refactoring del 16 dicembre 2026

Il punto di ingresso resta `app:app` con un solo worker. Il ramo completo
richiede le versioni aggiornate di Werkzeug e Pillow in `requirements.txt`.
Le dipendenze in `requirements-ci.txt` servono per il collaudo.
I [controlli di accettazione](REFACTOR_ACCEPTANCE.md) descrivono i comandi
e gli ambienti temporanei da usare. La sola estrazione ORM conserva lo schema. La coda
richiede la migrazione descritta sotto. Prima della distribuzione controllare il [job di chiusura](READ_ONLY_ADMIN.md)
e i promemoria dei questionari. Non mantenere in parallelo processi che usano
versioni diverse del protocollo di scrittura dell’agenda.

Il collaudo locale ha usato PostgreSQL 18.4 su socket privati e SQLite.
Su entrambi i database vuoti `flask db upgrade` seguito da `flask db check`
non ha rilevato divergenze. Le prove degli script di backup hanno usato
record sintetici e chiavi temporanee. PowerShell 7.7.1 su macOS con i binari
PostgreSQL locali esposti anche con suffisso `.exe` verifica gli script,
senza attestare DPAPI, Windows PowerShell o Task Scheduler su Windows.

In Chrome a 390 e 1440 px, home, FAQ, privacy, prenotazione, ricerca admin
e scheda paziente hanno restituito 200 con un solo h1 e senza overflow
orizzontale. I due pulsanti di diagnostica hanno focus visibile e altezza
44 px. Richieste esterne bloccate e Calendar simulato.

### Recupero delle notifiche agenda

Il ramo completo richiede la revisione additiva `d716c0a12001` dopo
`c516c0a12001`. Prima del cambio di versione fermare i processi di scrittura,
verificare preflight, backup e ripristino, applicare le migrazioni e
controllare lo schema. Avviare un solo worker con scheduler attivo in
modalità completa. Con scheduler disattivato manca il recupero periodico.
Provare l’interruzione e la ripresa solo con servizi simulati.

Per un avviso `agenda_delivery`, aprire la pratica e controllare il tipo di
azione. Confrontare il registro email con la conferma del fornitore oppure
verificare la corrispondenza dell’evento Calendar. Se l’esito resta incerto,
lasciare l’avviso aperto. Evitare la sincronizzazione manuale in blocco
durante la verifica. Documentare l’esito senza dati personali e usare
**Segna risolto**. La chiusura non reinvia l’email. Per Calendar riabilita
il normale riallineamento automatico della pratica.

Il downgrade si interrompe con invii in attesa, in corso o da verificare.
Non eliminare le righe per aggirarlo. Prima di ruotare la chiave applicativa
verificare le azioni pendenti perché l’impronta dipende dalla chiave.
Per i limiti vedere [transazioni agenda](AGENDA_TRANSACTIONS.md).

### Recupero delle notifiche dei corsi

L’estensione richiede `e816c0a12001` dopo `d716c0a12001`. Aggiunge il contesto
tecnico degli invii e l’istante di riserva dei posti per gli inviti D-159.
Seguire backup, preflight, upgrade e db check prima di un rilascio autorizzato.
Il job `recover_agenda_deliveries` esistente recupera anche questi invii,
soltanto nel sito completo. Con scheduler disattivato manca il recupero
periodico. Il downgrade è bloccato da invii dei corsi aperti o da riserve
attive con invio incerto. [Procedura, flussi coperti e limiti](COURSE_NOTIFICATIONS.md).

### Recupero di promemoria e comunicazioni del percorso nascita

Prima del rilascio del ramo completo applicare `f916c0a12001` dopo
`e816c0a12001`, con backup, preflight e confronto dello schema. Il job
`recover_agenda_deliveries` esistente recupera anche questi invii. Mantenere
lo scheduler attivo nel sito completo. Le finestre e la procedura di verifica
sono nella [fonte competente](COURSE_NOTIFICATIONS.md#promemoria-e-comunicazioni-del-percorso-nascita).

Il downgrade è bloccato dalla presenza di notifiche con il tipo di entità
esteso. Il collaudo ha usato SQLite e PostgreSQL temporanei, con servizi
simulati e un server SMTP di loopback per le prove già presenti. Nessuna
migrazione o chiamata a integrazioni operative fa parte di questo intervento.

### Sincronizzazioni Calendar persistenti di corsi e incontri

Il ramo completo registra le operazioni nella coda prima del commit principale.
Non occorre una revisione ulteriore rispetto a `f916c0a12001`. Prima del rilascio
verificare la catena già richiesta, i collegamenti storici e il job periodico
secondo la [procedura dedicata](COURSE_CALENDAR.md). Gli esiti incerti richiedono
verifica sulla voce della coda. Non cancellare evidenze per sbloccare gli invii.
Il collaudo autonomo resta su servizi simulati e non autorizza chiamate live.
