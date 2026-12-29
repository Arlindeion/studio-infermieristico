# Registro delle decisioni

Le decisioni precedenti sono registrate retrospettivamente nel luglio 2026 perché inizialmente vivevano nelle conversazioni e in `AGENTS.md`.

Allineamento al 22 ottobre 2026: per operatività e prossimi passi prevale [ROADMAP.md](ROADMAP.md); le decisioni storiche restano datate, non attestazioni correnti. D-128–D-129 aggiornano backup/monitor; D-130 ricontatto ed età sonno; D-131 dominio privato, non GO; D-132 roadmap di sviluppo. Evidenze e limiti in [VERIFICHE_RILASCIO_2026-10-22.md](VERIFICHE_RILASCIO_2026-10-22.md).

## D-001 — Crescita controllata

- Stato: approvata.
- Decisione: privilegiare valore percepito, qualità dei contatti e sostenibilità personale rispetto al volume.
- Motivo: capacità di investimento contenuta e obiettivo di work/life balance.
- Conseguenza: test manuali e piccoli prima di automazioni, pagamenti o campagne estese.

## D-002 — Due pilastri commerciali

- Stato: approvata.
- Decisione: corsi in presenza e consulenza del sonno sono i due pilastri visibili; le prestazioni infermieristiche restano prenotabili ma secondarie nella gerarchia promozionale.
- Motivo: i corsi sono validati e il sonno consente l'espansione nazionale.

## D-003 — Landing verticale sul sonno

- Stato: approvata.
- Decisione: `/consulenze-online` tratta il sonno infantile 0-12 mesi e non mescola ciuccio, spannolinamento e routine generiche.
- Motivo: una pagina verticale è più chiara per il traffico freddo e permette di validare un servizio alla volta.

## D-004 — Due formule per il sonno

- Stato: sostituita da D-033.
- Decisione: consulenza mirata da 75 € per un solo problema circoscritto; percorso personalizzato da 180 € come offerta principale quando più fattori si influenzano.
- Motivo: offrire una soglia d'ingresso senza svalutare il percorso completo.
- Da verificare: domanda nazionale, appropriatezza e disponibilità a pagare.

## D-005 — Call gratuita prima del pagamento

- Stato: approvata.
- Decisione: call conoscitiva gratuita di circa 20 minuti prima di proporre o far pagare una consulenza.
- Motivo: qualificare il contatto ed evitare servizi non appropriati.

## D-006 — Gerarchia della homepage

- Stato: approvata.
- Decisione: una promessa nel hero, massimo due CTA e sequenza definita in `SITE_MAP_AND_FLOWS.md`.
- Motivo: evitare l'effetto catalogo e rendere leggibile la priorità commerciale.

## D-007 — Palette salvia dello studio

- Stato: approvata.
- Decisione: usare `#B1BBA5` come salvia identitario, con il sistema cromatico documentato in `BRAND_SYSTEM.md`.
- Motivo: è il colore reale dello studio e offre maggiore riconoscibilità rispetto a verdi più scuri o sanitari.

## D-008 — Testo scuro nell'header

- Stato: approvata.
- Decisione: header salvia con navigazione e logo scuri, non bianchi.
- Motivo: il contrasto del bianco sul salvia è insufficiente; il verde scuro è più leggibile e coerente.

## D-009 — Fotografia reale come elemento distintivo

- Stato: approvata.
- Decisione: mantenere Selene e le attività reali come centro dell'identità; evitare stock generici e illustrazioni casuali.
- Motivo: credibilità sanitaria, fiducia e riconoscibilità personale.

## D-010 — Titolo breve della homepage

- Stato: approvata.
- Decisione: usare `S.C. Studio Infermieristico` nel titolo della scheda browser della homepage.
- Motivo: è identitario e resta leggibile nello spazio ridotto della scheda.

## D-011 — Prezzi non dominanti sul sito

- Stato: approvata come principio generale; aggiornata da D-033 per la landing sonno.
- Decisione: comunicare prima valore e appropriatezza; mostrare i prezzi soprattutto nei materiali destinati a famiglie già interessate. Per la consulenza del sonno, D-033 introduce l'eccezione esplicita dei tre prezzi visibili prima della prenotazione.
- Motivo: l'obiettivo iniziale è generare contatti qualificati, non competere sul prezzo.

## D-012 — Flussi separati

- Stato: approvata.
- Decisione: mantenere distinti prenotazione sanitaria, iscrizione corsi, percorso nascita, consulenza sonno e aziende/gruppi.
- Motivo: ogni flusso ha stati, capienza, informazioni e conferme differenti.

## D-013 — Settembre come obiettivo flessibile

- Stato: sostituita da D-025.
- Decisione: puntare all'inizio di settembre 2026 senza trattarlo come scadenza pubblica rigida.
- Motivo: permettere un lancio grafico coerente anche se alcuni automatismi inizialmente rimandano al contatto diretto.

## D-014 — Architettura tecnica conservativa

- Stato: approvata.
- Decisione: mantenere Flask/Jinja server-side, JavaScript vanilla e SQLAlchemy PostgreSQL-ready senza framework frontend o dipendenze non necessarie.
- Motivo: semplicità operativa e manutenzione sostenibile.

## D-015 — Feed Instagram nella homepage

- Data: 2026-07-15.
- Stato: approvata.
- Decisione: mantenere il feed Instagram come prova secondaria delle attività reali, dopo metodo e testimonianze e prima delle prestazioni e della CTA finale.
- Motivo: mostrare continuità, corsi e vita reale dello studio senza competere con i percorsi commerciali principali.
- Conseguenze: il collegamento diretto al profilo resta visibile anche se il feed esterno non viene caricato; Behold resta documentato nella privacy e autorizzato dalla Content Security Policy.
- Collegamenti: `SITE_MAP_AND_FLOWS.md`, `CONTENT_AND_ASSETS.md`, `templates/privacy.html`.

## D-016 — Gradienti e ombre come strumenti visivi

- Data: 2026-07-15.
- Stato: approvata.
- Decisione: gradienti e ombre sono ammessi quando sostengono gerarchia, profondità o leggibilità e restano coerenti con palette e componenti esistenti.
- Motivo: un divieto generale non rispecchiava più il linguaggio visivo effettivo della homepage e delle pagine commerciali.
- Conseguenze: la manutenzione CSS elimina effetti soltanto insieme a componenti non più usati; nuovi effetti vanno comunque verificati rispetto ai token e agli stili equivalenti già presenti.
- Collegamenti: `AGENTS.md`, `BRAND_SYSTEM.md`, `static/css/`.

## D-017 — CSS modulare per responsabilità

- Data: 2026-07-15.
- Stato: approvata.
- Decisione: sostituire il foglio monolitico con moduli distinti per token, fondamenta, componenti condivisi, homepage, consulenza del sonno e amministrazione.
- Motivo: rendere esplicito l'ambito di ogni regola e ridurre il rischio di sovrapposizioni durante le modifiche future.
- Conseguenze: `base.html` carica sempre token, base e componenti; i moduli della homepage, della consulenza e dell'amministrazione vengono caricati soltanto dagli endpoint pertinenti. Gli adattamenti responsive restano vicini al relativo ambito e non si aggiungono sezioni versionate in coda ai file.
- Collegamenti: `AGENTS.md`, `BRAND_SYSTEM.md`, `templates/base.html`, `static/css/`.

## D-018 — Trasparenze centralizzate nei token

- Data: 2026-07-16.
- Stato: approvata.
- Decisione: mantenere ogni colore `rgba()` in `tokens.css` e richiamarlo negli altri moduli tramite variabili con convenzione `--famiglia-aXX`.
- Motivo: evitare varianti alpha duplicate o quasi identiche disperse tra componenti, gradienti e ombre.
- Conseguenze: i moduli applicativi non contengono valori `rgba()` letterali; un test automatico impedisce di reintrodurli e verifica che ogni token alpha utilizzato sia definito.
- Collegamenti: `AGENTS.md`, `BRAND_SYSTEM.md`, `static/css/tokens.css`, `tests/test_app.py`.

## D-019 — Header orientato ai due percorsi principali

- Data: 2026-07-16.
- Stato: approvata.
- Decisione: mantenere l'header salvia con naming e navigazione scuri e rendere immediatamente distinguibili `Corsi` come percorso prioritario in studio e `Consulenza sonno` come percorso online 0–12 mesi. Il simbolo anatomico usa il tratto bianco solo dentro un campo verde profondo compatto, mai direttamente sul salvia. `Corsi` usa un piccolo pannello funzionale verde azione con testo bianco, mentre il sonno resta su salvia chiaro con testo scuro. La casetta con il cuore mantiene l'accesso esplicito alla homepage. La linea rossa funziona come indicatore della sezione attiva e dell'elemento esplorato; su mobile i due percorsi aprono il pannello di navigazione prima dei collegamenti secondari.
- Motivo: rendere la gerarchia commerciale leggibile senza trasformare la navigazione in un catalogo e usare la firma del filo rosso come feedback funzionale, non ornamentale.
- Conseguenze: l'header è condiviso da tutte le pagine pubbliche, le prestazioni restano visibili ma secondarie e il menu corsi raccoglie i soli accessi principali senza modificare i flussi di iscrizione. Apertura, chiusura, focus, tastiera e movimento ridotto sono gestiti in `menu-mobile.js`.
- Collegamenti: `BRAND_SYSTEM.md`, `SITE_MAP_AND_FLOWS.md`, `CONTENT_AND_ASSETS.md`, `templates/base.html`, `static/css/base.css`, `static/js/menu-mobile.js`.

## D-020 — Prenotazione e qualificazione della call sonno

- Data: 2026-07-16.
- Stato: approvata.
- Decisione: la landing sonno porta a una prenotazione breve dedicata. La call dura circa 20 minuti, mentre lo slot tecnico di 30 minuti include 10 minuti finali di margine e viene salvato e bloccato subito come `In attesa` anche su Google Calendar. Diventa confermato soltanto con l'email di Selene entro il giorno lavorativo successivo. Un eventuale nuovo orario viene concordato prima al telefono e salvato come già accettato. Il questionario approfondito resta sul sito, privato e accessibile tramite token soltanto dopo la call e la scelta della formula.
- Motivo: ridurre l'attrito prima del primo contatto, evitare sovrapposizioni con Arzamed e raccogliere dati approfonditi solo quando servono realmente.
- Conseguenze: `/prenota-call-sonno` non condivide modello o stati con le prestazioni sanitarie; WhatsApp è secondario per gli indecisi; non esiste una proposta di modifica in attesa di accettazione; il salvataggio principale precede email e Calendar.
- Collegamenti: `SITE_MAP_AND_FLOWS.md`, `OPERATIONS.md`, `CONTENT_AND_ASSETS.md`, `app.py`.

## D-021 — Landing sonno editoriale e compatta

- Data: 2026-07-16.
- Stato: approvata, aggiornata da D-033 per la presentazione delle formule.
- Decisione: organizzare `/consulenze-online` come landing `call-first`: difficoltà riconoscibili, accesso immediato al calendario, metodo essenziale, domande e CTA finale. La presentazione originaria di due formule soltanto nominate è sostituita da D-033, che rende confrontabili tre formule e relativi prezzi senza chiedere alla famiglia di scegliere prima del contatto. Mantenere la fotografia reale di Selene nella hero e riservare un secondo spazio fotografico dentro la sezione sul metodo.
- Motivo: rendere la pagina più fresca, leggibile e mirata, riducendo ripetizioni e carico cognitivo senza adottare codici visivi estranei all'identità sanitaria.
- Conseguenze: la CTA `Scegli l’orario della call` compare nella hero, subito dopo il riconoscimento del problema e alla fine. Nel blocco centrale l'azione occupa più spazio della rassicurazione sulle formule e non compete con un secondo collegamento WhatsApp. Le FAQ usano una composizione editoriale compatta a due colonne su desktop e controlli `details` chiaramente interattivi; su mobile pannello 0–12, fotografie e spaziature vengono ridotti per anticipare la call. Le tre formule sono presentate dopo il primo passaggio call-first con una gerarchia editoriale, non come card equivalenti. La seconda immagine usa `consulenza-sonno-neonato.jpg`, con proporzioni e testo alternativo definitivi; le fotografie selezionate risultano autorizzate anche per social e inserzioni. Bricolage Grotesque, Atkinson Hyperlegible, palette salvia e linea rossa restano gli elementi distintivi.
- Collegamenti: `BRAND_SYSTEM.md`, `CONTENT_AND_ASSETS.md`, `templates/consulenze_online.html`, `static/css/consulenza.css`.

## D-022 — Ritagli morbidi per le fotografie della homepage

- Data: 2026-07-16.
- Stato: approvata.
- Decisione: alleggerire le fotografie principali della homepage con sagome asimmetriche a bordi morbidi, ispirate a ritagli manuali. La hero usa un secondo livello salvia leggermente sfalsato; le immagini dei due pilastri usano forme alternate e più contenute.
- Motivo: valorizzare la fotografia reale e dare ritmo alla pagina senza ripetere l'arco della landing sonno o introdurre decorazioni estranee al brand.
- Conseguenze: le forme non devono coprire volti, mani o manufatti significativi; non vengono applicate automaticamente a calendari, feed esterni o immagini puramente funzionali. La linea rossa conserva un ruolo funzionale e non accompagna ogni ritaglio.
- Collegamenti: `BRAND_SYSTEM.md`, `CONTENT_AND_ASSETS.md`, `static/css/homepage.css`.

## D-023 — Homepage orientata ai corsi con percorsi leggibili

- Data: 2026-07-16.
- Stato: approvata.
- Decisione: mantenere corsi e consulenza del sonno come due accessi principali, rendendo i corsi visivamente prioritari con azione piena e collocando date e percorso nascita prima delle prove secondarie. Quando non esistono date, il calendario viene sostituito da uno stato vuoto compatto che raccoglie l'interesse; quando le date esistono, si apre sul primo mese utile. Prestazioni infermieristiche restano in una fascia separata e secondaria.
- Motivo: evitare che una card colorata o un calendario vuoto contraddicano la gerarchia commerciale e ridurre la lunghezza senza eliminare metodo e testimonianze autorizzate.
- Conseguenze: le CTA dirette alla call usano il nome coerente `Scegli l’orario della call`; link, date e controlli del calendario rispettano tastiera e target touch; il widget Instagram mantiene il proprio rendering nativo e il collegamento diretto al profilo resta sempre visibile; su mobile la fiducia iniziale usa una griglia 2×2.
- Collegamenti: `PROJECT_BRIEF.md`, `SITE_MAP_AND_FLOWS.md`, `templates/homepage.html`, `static/css/homepage.css`, `static/js/calendario.js`.

## D-024 — Sistema editoriale delle schede in homepage

- Data: 2026-07-16.
- Stato: superata dalla D-037 il 2026-07-28 per il redesign a scene singole.
- Decisione: estendere alla homepage il linguaggio contemporaneo dell'header attraverso schede asimmetriche, tab funzionali, superfici carta e salvia chiaro, ombre contenute e fotografie reali con ritagli morbidi. Le schede non devono essere tutte equivalenti: corsi resta il pannello più ampio e con CTA piena, sonno mantiene un trattamento secondario, prestazioni resta una fascia compatta.
- Motivo: aumentare riconoscibilità, profondità e qualità percepita senza trasformare la homepage in un catalogo di componenti ripetuti.
- Conseguenze: il corso di accompagnamento alla nascita usa una grande scheda verde chiaro separata dall'header salvia e un pannello carta autonomo per i cinque professionisti; metodo e testimonianze distinguono sequenza e prova sociale; calendario, Instagram e CTA finali condividono geometrie e bordi senza manipolare il rendering interno dei servizi esterni. La linea rossa segnala priorità o relazione soltanto nei punti funzionali.
- Collegamenti: `BRAND_SYSTEM.md`, `SITE_MAP_AND_FLOWS.md`, `templates/homepage.html`, `static/css/homepage.css`.

## D-025 — Gate interno del 15 settembre

- Data: 2026-07-16.
- Stato: approvata.
- Decisione: considerare riuscito il lancio al 15 settembre 2026 soltanto in presenza di due risultati congiunti: sito tecnicamente pronto e sicuro e prima campagna pubblicitaria online/social pronta a partire con la nuova identità grafica.
- Motivo: collegare il lavoro di prodotto alla capacità reale di iniziare l'acquisizione, senza ridurre il lancio a un restyling.
- Conseguenze: il 15 settembre è un checkpoint interno, non una scadenza pubblica; sicurezza, privacy, affidabilità dei dati e collaudo dei flussi restano condizioni non rinviabili; `ROADMAP.md` separa i criteri tecnici e commerciali del gate.
- Collegamenti: `PROJECT_BRIEF.md`, `ROADMAP.md`, `OPERATIONS.md`.

## D-026 — Test di tre mesi per la consulenza del sonno

- Data: 2026-07-16.
- Stato: approvata per la fase di validazione; budget, creatività e soglia di capacità sono stati definiti successivamente da D-035.
- Decisione: promuovere per tre mesi la consulenza del sonno 0-12 mesi attraverso annunci e contenuti social che portano alla scelta diretta dello slot. Il servizio resta nazionale; Abruzzo e regioni confinanti possono essere un limite tattico iniziale della distribuzione pubblicitaria soltanto per controllare la spesa. WhatsApp resta secondario per chi è indeciso.
- Motivo: raccogliere evidenze sull'intera fascia coperta dalla formazione di Selene, ridurre l'attrito tra annuncio e call e costruire prove specifiche per un servizio che non dispone ancora di testimonianze proprie.
- Conseguenze: l'obiettivo interno è arrivare ad almeno tre testimonianze reali, autorizzate e pubblicabili al mese sulla consulenza del sonno; non si promettono risultati e non si usano testimonianze di altri servizi. Il funnel misura almeno slot prenotato, call confermata, call svolta, formula scelta e consenso alla testimonianza. Budget, checkpoint, creatività iniziali e arresto a dieci call settimanali non sono più questioni aperte: sono disciplinati da D-035 e dai documenti di campagna; i costi effettivi restano invece da validare con il test.
- Collegamenti: `PROJECT_BRIEF.md`, `SITE_MAP_AND_FLOWS.md`, `CONTENT_AND_ASSETS.md`, `locandine.md`.

## D-027 — Dominio operativo indipendente dalla trattativa

- Data: 2026-07-20.
- Stato: approvata; l’alternativa condizionata è chiusa da D-074.
- Decisione: registrare `scstudioinfermieristico.it` come dominio controllato direttamente dall'attività e procedere con staging e lancio senza dipendere dalla trattativa per `studioinfermieristico.it`. La trattativa termina entro il 15 agosto 2026 e l'offerta non supera 50 euro. Se il dominio generico viene acquisito con trasferimento completo, potrà diventare il dominio principale e `scstudioinfermieristico.it` reindirizzerà ad esso; altrimenti `scstudioinfermieristico.it` resta il dominio definitivo.
- Motivo: proteggere il naming approvato `S.C. Studio Infermieristico`, evitare che un dominio in vendita condizioni il calendario del progetto e mantenere contenuto il costo di un vantaggio soprattutto mnemonico, non determinante per la SEO.
- Conseguenze: `scstudioinfermieristico.it` è stato registrato il 20 luglio 2026 ed è sotto il controllo diretto dell'attività, con rinnovo automatico, autenticazione a due fattori, blocco trasferimento, protezione dei dati e DNSSEC attivi. La casella `info@scstudioinfermieristico.it` è operativa su Zimbra Starter; invio e ricezione sono stati provati e SPF, DKIM e DMARC risultano validi. Lo staging iniziale usa l'indirizzo Render; canonical, Analytics e materiali di lancio vengono configurati sul dominio definitivo dopo l'esito della trattativa, senza posticipare le attività tecniche.
- Collegamenti: `BRAND_SYSTEM.md`, `ROADMAP.md`, `OPERATIONS.md`.

## D-028 — URL pubblico del corso di accompagnamento

- Data: 2026-07-20.
- Stato: approvata.
- Decisione: usare `/corso-accompagnamento-nascita` come URL pubblico della pagina editoriale del corso e mantenere `/prima-della-nascita` soltanto come redirect permanente.
- Motivo: allineare l'indirizzo al naming approvato del servizio e distinguerlo dal modulo privato di iscrizione al percorso completo.
- Conseguenze: navigazione e mappa del sito puntano al nuovo URL; i collegamenti già condivisi continuano a funzionare tramite redirect `301`.
- Collegamenti: `BRAND_SYSTEM.md`, `SITE_MAP_AND_FLOWS.md`, `app.py`, `templates/base.html`.

## D-029 — Infrastruttura Render per staging e produzione

- Data: 2026-07-20.
- Stato: sostituita in parte da D-061 per la topologia di produzione; restano valide le regole sullo staging gratuito.
- Decisione: usare Render nella regione di Francoforte con un Web Service Flask e PostgreSQL nella stessa regione. Lo staging iniziale usa istanze gratuite, URL `onrender.com`, HTTPS gestito, autenticazione HTTP applicativa e blocco globale dell'indicizzazione; il dominio pubblico non viene collegato durante lo staging. Prima della scadenza del database gratuito, l'ambiente destinato alla produzione passa almeno a Web Service Starter e PostgreSQL Basic-256mb con storage adeguato.
- Motivo: ottenere rapidamente un ambiente PostgreSQL realistico e accessibile ai soli tester, conservando un percorso di upgrade diretto e senza acquistare hosting duplicato presso il registrar.
- Conseguenze: il database gratuito scade 30 giorni dopo la creazione e non contiene dati reali; il 30 luglio 2026 l'attività ha confermato di non avervi mai inserito dati di pazienti, famiglie o minori. Il servizio gratuito non viene usato per collaudare SMTP sulle porte bloccate. I segreti restano nelle variabili Render, l'auto-deploy è disattivato e ogni pubblicazione è intenzionale. L'HTTPS dei domini Render e personalizzati è gestito dalla piattaforma. Il dominio principale e i redirect restano disciplinati da D-027.
- Aggiornamento: la previsione originaria di portare a pagamento le risorse di staging non è più in vigore. D-061 impone Web Service e PostgreSQL nuovi, vuoti e separati per la produzione; lo staging gratuito non viene promosso, copiato o usato per dati reali.
- Collegamenti: `OPERATIONS.md`, `ROADMAP.md`, `render.yaml`.

## D-030 — Backup PostgreSQL gestito ed esterno

- Data: 2026-07-20.
- Stato: approvata.
- Decisione: prima di accettare dati reali, usare un database Render a pagamento con point-in-time recovery e affiancargli un backup logico giornaliero cifrato sul PC controllato direttamente dall'attività. Conservare 14 giorni di copie giornaliere, 8 settimane di copie settimanali e 12 mesi di copie mensili; eseguire un restore test almeno ogni mese e prima di modifiche rischiose.
- Motivo: il database gratuito non offre backup; il solo PC locale non protegge da indisponibilità, guasti o errore umano su Render, mentre il solo PITR conserva una finestra breve e resta presso lo stesso fornitore.
- Conseguenze: il PC deve avere FileVault, account protetto, spazio monitorato e disponibilità durante l'esecuzione. URL del database e password di cifratura restano nel Portachiavi macOS; la password di recupero ha una copia offline separata. I dump sono cifrati prima della conservazione, accompagnati da checksum e ripristinabili soltanto in un database vuoto. RPO esterno massimo 24 ore e obiettivo RTO entro 8 ore lavorative.
- Collegamenti: `OPERATIONS.md`, `ROADMAP.md`, `scripts/backup_postgres.sh`, `scripts/restore_postgres.sh`.

## D-031 — Listino infermieristico ricercabile per tipologia

- Data: 2026-07-21.
- Stato: approvata; la sola regola sulla durata uniforme è sostituita da D-062.
- Decisione: organizzare `/prestazioni-infermieristiche` nelle quattro tipologie del listino approvato, usando sezioni espandibili e una ricerca client-side progressiva. La prima tipologia resta aperta all’arrivo e l’intero contenuto rimane consultabile senza JavaScript.
- Motivo: rendere leggibile un catalogo di oltre trenta prestazioni anche su mobile, senza trasformare la pagina in una griglia di card equivalenti o nascondere le informazioni ai dispositivi assistivi.
- Conseguenze: il form `/prenota` usa un unico selettore gerarchico: su desktop il passaggio del mouse o il focus sulla tipologia apre il relativo sottomenu; su dispositivi touch la tipologia si apre al tocco. Subito prima dell’invio mostra un riepilogo con prestazione, categoria e tariffa indicativa in studio. Ogni richiesta blocca inizialmente 30 minuti; D-062 disciplina la durata effettiva scelta dall'admin prima della conferma. Le prestazioni a domicilio restano fuori dalla prenotazione diretta e richiedono valutazione manuale; tariffe variabili, materiali, distanza e prescrizione sono chiariti prima dell’azione. Il filtro apre soltanto le tipologie con risultati e comunica il numero di corrispondenze.
- Collegamenti: `CONTENT_AND_ASSETS.md`, `SITE_MAP_AND_FLOWS.md`, `templates/prestazioni_infermieristiche.html`, `static/css/prestazioni.css`, `static/js/prestazioni-filter.js`.

## D-032 — WhatsApp solo come contatto contestuale

- Data: 2026-07-21.
- Stato: approvata; aggiornata dalla D-053 e dalla D-057.
- Decisione: non mostrare un widget WhatsApp globale. Il contatto resta disponibile soltanto nei punti in cui il flusso lo prevede: persone indecise sulla consulenza del sonno, aziende o gruppi e persone che non trovano una data adatta. Quando esiste il modulo specifico per l'interesse ai corsi, questo resta l'azione principale.
- Motivo: evitare una CTA concorrente e indistinta accanto ai moduli dedicati per prestazioni, corsi e call sul sonno.
- Conseguenze: le CTA WhatsApp contestuali sono tracciate singolarmente; la barra mobile compare soltanto nelle pagine con una prossima azione specifica e non rinvia alla pagina corrente.
- Collegamenti: `SITE_MAP_AND_FLOWS.md`, `templates/base.html`, `static/js/conversion-tracking.js`.

## D-033 — Tre formule sonno e prezzi visibili

- Data: 2026-07-21.
- Stato: approvata per la fase di lancio.
- Decisione: presentare prima della prenotazione `Consulenza mirata` a 75 €, `Percorso sonno personalizzato` a 180 € e `Percorso sonno con affiancamento` a 320 €. Il percorso base comprende tre call da 60-75 minuti e diario; quello con affiancamento aggiunge 60 giorni di WhatsApp, dal lunedì al venerdì, con massimo tre confronti raggruppati a settimana e risposta entro il giorno lavorativo successivo. Entrambi durano orientativamente 60 giorni e devono chiudersi entro 75 salvo indisponibilità di Selene.
- Motivo: evitare sorprese economiche prima della call, distinguere il valore dell'assistenza asincrona e mantenere il carico coerente con un compenso lordo minimo di 25-30 € l'ora.
- Conseguenze: la landing resta `call-first` ma rende confrontabili contenuti e prezzi; la call gratuita dura 20 minuti e non eroga consulenza. Dopo i primi cinque percorsi vengono misurati tempo di call, diario e messaggi prima di confermare o correggere i prezzi. La credenziale pertinente è definita dalla D-052.
- Collegamenti: `PROJECT_BRIEF.md`, `SITE_MAP_AND_FLOWS.md`, `CONTENT_AND_ASSETS.md`, `templates/consulenze_online.html`, `static/css/consulenza.css`.

## D-034 — Pagamento, cancellazione e recesso delle consulenze sonno

- Data: 2026-07-21.
- Stato: approvata sul piano commerciale; testo contrattuale da validare.
- Decisione: pagamento anticipato tramite collegamento privato e conferma del posto al pagamento; l'accettazione finale del caso spetta a Selene. Se la rateizzazione esterna non è concessa, il percorso base usa 75 € + 75 € + 30 €; il percorso con affiancamento usa 145 € + 145 € + 30 €, includendo due blocchi WhatsApp anticipati da 70 €. La parte WhatsApp interrotta si valorizza pro quota a 70 € / 30 giorni. Cancellazione e riprogrammazione tardive comportano il 50%; il no-show perde la quota; è concesso un solo spostamento. L'indisponibilità di Selene consente riprogrammazione oppure rimborso della parte non erogata. Il servizio può essere regalato, ma il contratto viene accettato da un genitore o tutore: chi firma dichiara la propria responsabilità genitoriale o tutela e, in caso di responsabilità condivisa, di avere informato e ottenuto il consenso dell'altro genitore; l'affido esclusivo viene dichiarato sulla base del relativo provvedimento.
- Motivo: collegare pagamenti e rimborsi a componenti riconoscibili del servizio e proteggere il tempo riservato senza applicare automaticamente la perdita totale per un preavviso tardivo.
- Conseguenze: per appuntamenti del lunedì la scadenza gratuita è venerdì alle 18; da martedì a sabato è 24 ore prima, anticipata alle 18 dell'ultimo giorno lavorativo se cade in un festivo. Prima dell'attivazione servono condizioni validate, richiesta esplicita di avvio entro il termine di recesso e presa d'atto coerente con l'effettiva esecuzione del servizio.
- Collegamenti: `SITE_MAP_AND_FLOWS.md`, `ROADMAP.md`, futuro checkout privato.

## D-035 — Qualificazione, promemoria e campagna Meta del sonno

- Data: 2026-07-21.
- Stato: approvata per qualificazione e campagna; tutte le clausole sui promemoria WhatsApp sono superate dalla D-036.
- Decisione: la prenotazione raccoglie soltanto i dati necessari a verificare fascia 0-12 mesi, ruolo di genitore/tutore, difficoltà, durata, obiettivo, comprensione del perimetro educativo e presa visione dei prezzi. Le call sono disponibili anche il sabato. Email e calendario prevengono le assenze; WhatsApp è facoltativo, usa template organizzativi neutrali e non contiene informazioni del bambino. La campagna iniziale è nazionale su Meta/Instagram, con tetto di 200 €, checkpoint dopo 100 € e due creatività iniziali su risvegli frequenti e addormentamento con forte supporto.
- Motivo: aumentare la percentuale di call effettivamente svolte, evitare richieste fuori ambito e apprendere dal primo budget senza suddividerlo fra servizi o pubblici diversi.
- Conseguenze: KPI canonici sono costo per call prenotata, presenza, costo per call svolta, conversione call svolta → cliente e costo effettivo per cliente. Gli annunci vengono rallentati a 10 call settimanali. Meta riceve eventi soltanto dopo consenso. Il fallback email, la coesistenza e l'eventuale secondo numero descritti nella decisione originaria non sono più operativi: la D-036 ha eliminato integralmente l'automazione WhatsApp dei promemoria.
- Collegamenti: `PROJECT_BRIEF.md`, `SITE_MAP_AND_FLOWS.md`, `OPERATIONS.md`, `CONTENT_AND_ASSETS.md`, `app.py`.

## D-036 — Promemoria delle call soltanto via email

- Data: 2026-07-22.
- Stato: approvata.
- Decisione: eliminare i promemoria automatici WhatsApp e inviare le notifiche organizzative delle call esclusivamente via email, mantenendo i controlli a 24 ore e 2 ore e la prevenzione dei duplicati. WhatsApp resta soltanto un contatto umano contestuale e il canale incluso nel percorso sonno con affiancamento.
- Motivo: evitare la complessità operativa, tecnica e autorizzativa della WhatsApp Business Platform per una funzione coperta in modo adeguato dall'email.
- Conseguenze: il modulo non richiede un consenso WhatsApp; configurazione, template, credenziali, codice di invio e campi database della precedente automazione vengono rimossi. Non occorrono più Coexistence, un secondo numero o un provider WhatsApp per gestire i promemoria.
- Collegamenti: `SITE_MAP_AND_FLOWS.md`, `ROADMAP.md`, `OPERATIONS.md`, `templates/prenota_call_sonno.html`, `app.py`.

## D-037 — Regia scroll della homepage differenziata per dispositivo

- Data: 2026-07-28.
- Stato: approvata; ritmo desktop aggiornato dalla D-044, guida laterale dalla D-045, livelli hero dalla D-046, numero di scene dalla D-048 e footer dalla D-050 il 2026-07-29.
- Decisione: trattare la homepage come una sequenza di sette scene autonome, oppure otto quando esistono date future: apertura, corsi, sonno, eventuali date, nascita, metodo, attività e scelta finale. Quando lo snap è attivo, ogni scena occupa esattamente lo spazio visibile sotto l'header e non richiede né consente uno scorrimento interno; il footer mantiene invece altezza e scorrimento naturali. Corsi e sonno hanno due scene editoriali distinte, con priorità visiva ai corsi. La linea rossa laterale indica la scena attiva. Il parallax fotografico resta circoscritto all'apertura.
- Motivo: far corrispondere ogni arresto dello scroll a un solo argomento e a una sola schermata, eliminando l'ambiguità di uno snap che conteneva sezioni più alte del viewport.
- Conseguenze: snap e guida laterale si attivano soltanto da 1024 px di larghezza e 640 px di altezza, con movimento non ridotto. All'ingresso la guida si costruisce con una cucitura rossa temporanea, seguita dall'apertura progressiva dei tre capitoli e dal segno della scena attiva; la cucitura scompare al termine e non diventa una seconda linea decorativa permanente. Tra 640 e 840 px la composizione riduce spazi e dimensioni fotografiche per conservare una scena per schermata; sotto una delle due soglie, con `prefers-reduced-motion` o senza JavaScript, la homepage torna a essere una pagina continua e tutti i contenuti restano visibili. La guida scompare quando entra il footer naturale. I livelli fotografici definitivi della hero sono descritti nella D-046.
- Collegamenti: `BRAND_SYSTEM.md`, `CONTENT_AND_ASSETS.md`, `templates/homepage.html`, `static/css/homepage.css`, `static/js/home-scroll-motion.js`.

## D-038 — Passaggio di luce tra gli organi della homepage

- Data: 2026-07-28.
- Stato: superata dalla D-039 il 2026-07-28.
- Decisione: collegare le prime tre scene con quattro accensioni puntuali sugli organi reali nelle fotografie: cuore in mano nella hero, cuore e cistifellea sulla parete nella scena corsi, cistifellea in mano nella scena sonno. Su desktop un impulso percorre la linea rossa della guida laterale quando cambia la scena; su mobile resta soltanto l'accensione locale. L'effetto si attiva una volta all'arrivo, senza oscillazioni, particelle o cicli continui.
- Motivo: trasformare gli organi all'uncinetto in un filo narrativo riconoscibile e proprio dello studio, mantenendo il movimento legato al contenuto invece di aggiungere una decorazione generica.
- Conseguenze: dopo il confronto dei 143 originali disponibili restano i tre scatti correnti, perché formano la sequenza più chiara. Con `prefers-reduced-motion` l'evidenziazione è statica e la linea non viaggia; il significato e la navigazione non dipendono dall'animazione.
- Collegamenti: `BRAND_SYSTEM.md`, `CONTENT_AND_ASSETS.md`, `templates/homepage.html`, `static/css/homepage.css`, `static/js/home-scroll-motion.js`.

## D-039 — Filo materico continuo come regia della homepage

- Data: 2026-07-28.
- Stato: superata dalla D-040 il 2026-07-28.
- Decisione: sostituire il punto luce con un unico filo rosso materico che nasce dal cuore della hero e segue lo scroll. I raccordi compaiono soltanto durante il passaggio fra scene e si cancellano in senso inverso, così i testi non vengono attraversati. Sono escluse figure simboliche o decorative: il filo compie soltanto gesti fisici, con un giro incompleto attorno a ciascun organo e una curva morbida fra cuore e cistifellea nella scena corsi. Il filo passa davanti e dietro agli organi tramite maschere SVG. L'header reagisce alla scena e la navigazione laterale usa etichette e brevi tratti, senza una seconda linea continua.
- Motivo: rendere percepibile un movimento che attraversa le scene e trasformare il manufatto all'uncinetto in una regia propria dello studio, invece di applicare un'animazione locale trasferibile a qualunque fotografia.
- Conseguenze: il prototipo usa SVG, CSS e JavaScript vanilla, senza Three.js o nuove dipendenze. Il filo digitale combina trefolo irregolare, ombra stretta, variazioni tonali e fibre spezzate; la micro-apertura dura circa mezzo secondo e viene mostrata una volta per sessione. Su mobile il filo termina dopo le prime tre scene; con movimento ridotto le figure sono statiche e lo snap viene disattivato. Per la massima fedeltà materica serviranno comunque fotografie macro del filo reale. Prima di estendere il sistema alle altre cinque scene vanno validati ritmo, spessore, forme e resa del materiale.
- Collegamenti: `BRAND_SYSTEM.md`, `CONTENT_AND_ASSETS.md`, `ROADMAP.md`, `templates/homepage.html`, `static/css/homepage.css`, `static/js/home-scroll-motion.js`.

## D-040 — Staffetta degli organi e profondità fotografica

- Data: 2026-07-28.
- Stato: ripristinata e rifinita dalla D-043 il 2026-07-29.
- Decisione: rimuovere integralmente il filo dalla homepage. Nei passaggi hero-corsi e corsi-sonno un ritaglio fotografico dell'organo parte dalla posizione reale nella scena uscente, segue una traiettoria breve e confluisce nella posizione reale della scena entrante, con dissolvenza fra i due scatti. Dalla scena sonno in poi il passaggio usa una profondità fotografica più sobria: la scena uscente arretra e perde leggermente fuoco mentre quella entrante torna alla scala naturale. All'arresto dello snap non resta alcun livello sovrapposto.
- Motivo: conservare gli organi all'uncinetto come elemento distintivo, assegnando al movimento una destinazione evidente e rimuovendo segni grafici che interferivano con fotografie e testi.
- Conseguenze: l'effetto usa CSS e JavaScript vanilla e ritaglia dinamicamente le fotografie già presenti, senza duplicare asset. La staffetta è riservata al desktop con snap; mobile mantiene lo scroll libero e il movimento ridotto disattiva sia staffetta sia profondità. Il percorso deve funzionare nello stesso modo anche tornando allo snap precedente.
- Collegamenti: `BRAND_SYSTEM.md`, `CONTENT_AND_ASSETS.md`, `ROADMAP.md`, `templates/homepage.html`, `static/css/homepage.css`, `static/js/home-scroll-motion.js`.

## D-041 — Snap desktop con ritmo coreografico

- Data: 2026-07-29.
- Stato: superata dalla D-042 il 2026-07-29.
- Decisione: sostituire la durata non controllabile dello snap nativo con una regia JavaScript limitata alla homepage desktop. Rotella, trackpad, tastiera e navigazione laterale avanzano fra le scene con accelerazione e frenata morbide; un passaggio singolo dura circa 1,05 secondi, mentre i salti fra scene lontane sono limitati a 1,38 secondi. Durante il tragitto lo snap CSS viene sospeso e riattivato soltanto sul punto di arresto esatto.
- Motivo: lasciare il tempo di leggere la staffetta degli organi e la profondità fotografica, evitando sia l'arresto brusco deciso dal browser sia una navigazione lenta e vischiosa.
- Conseguenze: un gesto produce un solo avanzamento di scena e gli ulteriori impulsi vengono assorbiti fino al termine del passaggio. Mobile conserva lo scroll nativo libero; `prefers-reduced-motion` disattiva sia la regia sia lo snap. Link, pulsanti e campi mantengono il comportamento da tastiera previsto.
- Collegamenti: `DECISIONS.md` D-037 e D-040, `templates/homepage.html`, `static/css/homepage.css`, `static/js/home-scroll-motion.js`.

## D-042 — Staffetta tipografica tra le prime scene

- Data: 2026-07-29.
- Stato: superata dalla D-043 il 2026-07-29.
- Decisione: usare le parole dei titoli come unico passaggio animato tra le prime quattro scene. `fare` diventa `preparati`, `contano` diventa `insieme` e `insieme` confluisce nel primo giorno cliccabile del calendario. Se non esistono corsi programmati, l'ultimo passaggio termina sulla parola `data` dello stato vuoto. Durante il movimento la parola originale lascia il posto a un livello tipografico temporaneo che cambia posizione, dimensione e testo, poi torna a essere contenuto reale nella scena successiva.
- Motivo: collegare le scene attraverso il tono editoriale dello studio senza sovrapporre fotografie ritagliate, sfocature o segni grafici ai contenuti.
- Conseguenze: lo snap torna nativo e non intercetta rotella, trackpad o tastiera. La staffetta compare soltanto durante lo scorrimento desktop e scompare agli arresti; mobile e movimento ridotto mantengono testi normali e nessun livello volante. Il titolo dei corsi diventa `Arrivare preparati ai momenti che contano.` per dare alle due parole una funzione naturale nella frase.
- Collegamenti: `BRAND_SYSTEM.md`, `CONTENT_AND_ASSETS.md`, `ROADMAP.md`, `templates/homepage.html`, `static/css/homepage.css`, `static/js/home-scroll-motion.js`, `static/js/calendario.js`.

## D-043 — Ripristino del sistema ibrido con organi scontornati

- Data: 2026-07-29.
- Stato: approvata; ritmo aggiornato dalla D-044 il 2026-07-29.
- Decisione: ripristinare la staffetta fotografica della D-040 e rimuovere integralmente la staffetta tipografica. Il cuore e la cistifellea non viaggiano più dentro medaglioni o ritagli circolari: ogni inquadratura usa una sagoma dedicata che segue il profilo del manufatto. Il ritaglio mantiene i pixel della fotografia originale e usa soltanto un'ombra aderente al contorno. Dalla scena sonno in poi resta la profondità fotografica della D-040.
- Motivo: mantenere gli organi all'uncinetto come firma visiva senza mostrare il fondo bianco della fotografia dentro una forma estranea all'oggetto.
- Conseguenze: le sagome sono definite nel codice con `clip-path` separati per cuore e cistifellea nelle rispettive fotografie. Non servono nuovi asset o immagini generate. La staffetta è riservata al desktop e scompare agli arresti. Mobile e movimento ridotto non mostrano né staffetta né profondità.
- Collegamenti: `DECISIONS.md` D-040 e D-042, `CONTENT_AND_ASSETS.md`, `ROADMAP.md`, `templates/homepage.html`, `static/css/homepage.css`, `static/js/home-scroll-motion.js`.

## D-044 — Ritmo coreografico calibrato sul sistema ibrido

- Data: 2026-07-29.
- Stato: implementata; comportamento rappresentativo verificato a 1440 e 390 px.
- Decisione: rallentare i passaggi fra gli snap desktop con una durata di 0,85 secondi e una curva sinusoidale continua. Un gesto di rotella, trackpad o tastiera avanza di una sola scena; gli impulsi residui vengono assorbiti fino all'arresto. I salti richiesti dalla navigazione laterale restano più brevi di 1,15 secondi anche quando attraversano più scene.
- Motivo: rendere leggibile la traiettoria degli organi e dare respiro ai passaggi di profondità senza riproporre la sensazione vischiosa del precedente prototipo da 1,05 secondi.
- Conseguenze: durante il tragitto lo snap CSS viene sospeso e riattivato sul punto di arresto esatto. Scroll, staffetta e profondità condividono un solo ciclo di rendering; geometrie fotografiche e punti di arresto vengono misurati prima del passaggio, evitando ricalcoli di layout durante l'animazione. Gli organi seguono direttamente la curva dello snap, con dissolvenza estesa fra le due fotografie e ridimensionamento affidato a trasformazioni composite anziché a variazioni di larghezza e altezza. Mobile conserva lo scroll libero; `prefers-reduced-motion` mantiene il comportamento nativo e disattiva gli effetti. Link, pulsanti e campi non vengono intercettati dalla navigazione da tastiera.
- Collegamenti: `DECISIONS.md` D-037, D-041 e D-043, `ROADMAP.md`, `static/css/homepage.css`, `static/js/home-scroll-motion.js`.

## D-045 — Guida laterale organizzata per capitoli

- Data: 2026-07-29.
- Stato: implementata; comportamento rappresentativo verificato a 1440 e 390 px.
- Decisione: organizzare la navigazione laterale della homepage in tre capitoli: `Orientarsi` per apertura, corsi, sonno e date; `Conoscere` per nascita, metodo e attività; `Scegliere` per la scena finale. Corsi e sonno mantengono tacche più evidenti anche quando non sono attivi. Il nome della scena corrente fa parte della riga della guida, senza un riquadro sospeso.
- Motivo: rendere visibile la gerarchia del racconto e impedire che otto indicatori equivalenti attribuiscano lo stesso peso ai due pilastri commerciali, alle prove di fiducia e alla scelta finale.
- Conseguenze: il capitolo corrente viene aggiornato insieme alla scena; hover e focus continuano a mostrare il nome di ogni destinazione. La guida resta disponibile soltanto nel layout desktop con snap e non modifica lo scroll libero mobile.
- Collegamenti: `DECISIONS.md` D-037, `ROADMAP.md`, `templates/homepage.html`, `static/css/homepage.css`, `static/js/home-scroll-motion.js`.

## D-046 — Livelli fotografici definitivi della hero

- Data: 2026-07-29.
- Stato: implementata; comportamento rappresentativo verificato a 1440 e 390 px.
- Decisione: mantenere composizione e intensità del parallax della hero, sostituendo il fondale prototipale e la sagoma SVG con due livelli ricavati dall'originale `SELENE-16.jpg` a 6000×4000 px. Il fondale conserva colore e grana della parete dello scatto; il primo piano usa una maschera fotografica per-pixel di Selene.
- Motivo: evitare che il parallax faccia percepire Selene come una figura ritagliata e conservare i dettagli irregolari di capelli e spalle che un tracciato geometrico non può seguire.
- Conseguenze: il fallback resta la fotografia completa a 1920×1280; con JavaScript attivo vengono caricati un JPEG di fondale e un WebP trasparente della stessa misura. Non cambiano testi, proporzioni, intensità del movimento o comportamento mobile. L'originale ad alta risoluzione resta fuori dal repository.
- Collegamenti: `DECISIONS.md` D-037, `CONTENT_AND_ASSETS.md`, `ROADMAP.md`, `templates/homepage.html`, `static/css/homepage.css`.

## D-047 — Credenziali fuori dalla scena corsi

- Data: 2026-07-29.
- Stato: approvata.
- Decisione: rimuovere dalla scena corsi la fascia con `Infermiera OPI Pescara`, `Attività pratiche` e `In presenza`. Formato e luogo diventano l'intestazione `Corsi pratici in presenza · Montesilvano`; l'iscrizione OPI resta verificabile nei contenuti dedicati al profilo professionale, senza essere presentata come elemento distintivo dell'offerta.
- Motivo: l'iscrizione all'Ordine è una credenziale necessaria della professione, non un beneficio differenziante; pratica e luogo erano già comunicati dalla fotografia e dai testi. La fascia duplicava informazioni e assumeva l'aspetto di una tabella amministrativa.
- Conseguenze: la scena corsi contiene una sola gerarchia formata da fotografia, intestazione, titolo, descrizione, corsi e azione. Non viene introdotto un tratto rosso sostitutivo privo di funzione; lo spazio recuperato migliora il respiro della schermata anche sui laptop compatti.
- Collegamenti: `BRAND_SYSTEM.md`, `CONTENT_AND_ASSETS.md`, `ROADMAP.md`, `templates/homepage.html`, `static/css/homepage.css`.

## D-048 — Scene editoriali adattive e movimento legato al contenuto

- Data: 2026-07-29.
- Stato: approvata.
- Decisione: organizzare la scena corsi in due famiglie, `Sicurezza` e `Nascita e crescita`, senza trasformare i quattro collegamenti in schede equivalenti. La scena Date viene renderizzata, inclusa nella guida e caricata con il relativo JavaScript soltanto quando esistono date future non annullate; negli altri casi la raccolta di interesse conclude la scena corsi. La squadra del percorso nascita diventa una firma continua lungo un solo asse. Metodo e prova vengono riuniti nella sequenza `Ascolto` → `Mettiamo ordine` → `Scegliamo il passo` → `Strumenti che restano`, con una sola testimonianza completa in homepage.
- Motivo: ridurre l'effetto catalogo e amministrativo, mantenere una schermata per snap e fare in modo che ogni elemento della homepage contribuisca al racconto invece di occupare spazio per completezza formale.
- Conseguenze: la homepage contiene sette scene quando il calendario è vuoto e otto quando sono disponibili date. Dopo la staffetta degli organi, ogni transizione usa lo stesso principio di scala, fuoco e completamento progressivo applicato al contenuto della scena: bordo del calendario, fotografia del team, linea del metodo, feed delle attività e separazione delle due scelte finali. Mobile mantiene composizione completa e scroll libero; il movimento ridotto mostra immediatamente ogni elemento nello stato finale. Il secondo feedback del percorso nascita viene conservato nella pagina dedicata al corso.
- Collegamenti: `SITE_MAP_AND_FLOWS.md`, `CONTENT_AND_ASSETS.md`, `ROADMAP.md`, `templates/homepage.html`, `templates/prima_della_nascita.html`, `static/css/homepage.css`, `static/css/accompagnamento.css`, `static/js/home-scroll-motion.js`.

## D-049 — Feed Instagram vivo e senza cornice concorrente

- Data: 2026-07-29.
- Stato: approvata.
- Decisione: mostrare automaticamente gli ultimi sei post Instagram con il layout flessibile di Behold: tre colonne quadrate su desktop e due colonne in rapporto 4:5 su mobile. I contenuti hanno angoli al 20%, overlay `#7C9A7E`, nessun bordo e aprono la galleria interna. La cornice verde, l'ombra e gli angoli asimmetrici del contenitore del sito vengono rimossi.
- Motivo: il feed deve raccontare la realtà aggiornata dello studio. I ritagli molto arrotondati sono già il gesto visivo caratterizzante; una seconda sagoma attorno all'intera griglia ne indeboliva la lettura.
- Conseguenze: il sito non forza dimensioni o trasformazioni interne del widget e mantiene soltanto il contenitore necessario al movimento della scena. Aggiornamenti e ordine dei post restano gestiti da Behold; la scena conserva titolo, contesto e collegamento al profilo Instagram.
- Collegamenti: `CONTENT_AND_ASSETS.md`, `templates/homepage.html`, `static/css/homepage.css`.

## D-050 — Scelta finale e footer come epilogo naturale

- Data: 2026-07-29.
- Stato: approvata.
- Decisione: trasformare l'ultimo snap in due campi asimmetrici, con circa tre quinti dello spazio destinati ai corsi e due quinti alla consulenza del sonno. Ogni campo contiene una frase concreta e una sola azione; un ritaglio reale degli organi dalla fotografia dei corsi chiude il racconto visivo. Le prestazioni infermieristiche diventano una riga secondaria sotto le due scelte. Il footer non è più un punto di snap, mantiene altezza naturale e fa scomparire la guida laterale quando entra nella finestra.
- Motivo: evitare che la chiusura ripeta semplicemente la hero, rispettare la gerarchia commerciale e impedire che informazioni legali e recapiti occupino un'intera schermata vuota.
- Conseguenze: lo snap desktop termina sulla scelta finale e il successivo gesto di scorrimento entra nel footer con comportamento nativo. Su mobile il testo precede le fotografie nei due pilastri, le scelte si impilano, la galleria Instagram resta su due colonne e il footer conserva il flusso naturale. La linea rossa segnala soltanto l'inizio dei tre capitoli del racconto mobile.
- Collegamenti: `BRAND_SYSTEM.md`, `SITE_MAP_AND_FLOWS.md`, `CONTENT_AND_ASSETS.md`, `templates/homepage.html`, `static/css/homepage.css`, `static/js/home-scroll-motion.js`.

## D-051 — Un linguaggio comune con regie diverse nelle pagine interne

- Data: 2026-07-29.
- Stato: implementata; resa rappresentativa verificata a 1440 e 390 px.
- Decisione: estendere alle pagine interne il ritmo editoriale, la scala tipografica, i ritagli fotografici e l'uso funzionale della linea rossa introdotti dalla nuova homepage, mantenendo però lo scroll libero. Le pagine pubbliche vengono distinte in tre modalità: narrative per servizi e contenuti, operative per moduli e questionari, di esito per conferme. Le pagine narrative mostrano un sottile avanzamento di lettura sotto l'header e una sola entrata morbida per ogni capitolo; i moduli usano superfici calme senza progressione coreografica; le conferme sono trattate come punti di arrivo. La CTA mobile fissa si ritira quando la stessa azione o la sua destinazione sono già visibili.
- Motivo: rendere riconoscibile lo stesso studio in tutti i percorsi senza trasferire lo snap dove la persona deve leggere, confrontare, usare ancore, correggere errori o compilare campi. Lo snap resta quindi una firma esclusiva della homepage.
- Conseguenze: `Chi sono`, FAQ, directory corsi e privacy abbandonano l'aspetto a griglia di schede a favore di composizioni editoriali; landing sonno, nascita, corsi e prestazioni conservano le loro gerarchie specifiche ma condividono movimento e avanzamento. Sotto 640 px lo scroll resta nativo e le composizioni si impilano; `prefers-reduced-motion` elimina le entrate. Admin, login e homepage non caricano il modulo delle pagine interne.
- Collegamenti: `BRAND_SYSTEM.md`, `SITE_MAP_AND_FLOWS.md`, `ROADMAP.md`, `templates/base.html`, `static/css/internal-pages.css`, `static/js/internal-page-motion.js`.

## D-052 — Credenziale pertinente e riferimento prudente alla SIDS

- Data: 2026-07-29.
- Stato: approvata.
- Decisione: presentare Selene nella landing `/consulenze-online` come `infermiera e consulente del sonno infantile`, spostando fuori dalla pagina il Master in Management per le funzioni di coordinamento. Non mostrare nella landing la durata di 127 ore della formazione. Nominare la SIDS nella meta description e in una domanda frequente dedicata al sonno sicuro, usando la formulazione `riduzione del rischio` e collegando le indicazioni del Ministero della Salute.
- Motivo: la qualifica sul sonno è direttamente pertinente al servizio, mentre il Master documenta il profilo generale ma può essere interpretato come una specializzazione sul sonno. Il riferimento alla SIDS risponde a un tema importante per le famiglie senza usare paura, promesse di prevenzione o affermazioni oltre il perimetro educativo della consulenza.
- Conseguenze: metadati, dati strutturati e testo visibile della landing usano la stessa qualifica. La pagina `/chi-sono` resta invariata; le credenziali complete sono registrate nella documentazione interna per un eventuale intervento successivo.
- Collegamenti: `CONTENT_AND_ASSETS.md`, `PROJECT_BRIEF.md`, `templates/consulenze_online.html`.

## D-053 — Supporto dopo la nascita fuori dal perimetro pubblico

- Data: 2026-07-29.
- Stato: approvata.
- Decisione: mantenere il contenuto dedicato a eventuali servizi dopo la nascita come bozza interna, senza route pubblica, collegamenti di navigazione o indicizzazione. La pagina potrà essere ripresa soltanto dopo aver definito offerta, confini, flusso e azione principale.
- Motivo: il contenuto anticipa servizi futuri che non fanno parte dell'offerta attuale e non deve sembrare prenotabile o disponibile prima della loro approvazione.
- Conseguenze: `/dopo-la-nascita` risponde con 404; il contatto WhatsApp per richieste generiche dopo la nascita non è più un punto previsto dal flusso corrente. Il template resta nel repository come bozza non raggiungibile.
- Collegamenti: `SITE_MAP_AND_FLOWS.md`, `ROADMAP.md`, `app.py`, `templates/dopo_la_nascita.html`.

## D-054 — Una sola persona grammaticale nei testi di percorso

- Data: 2026-07-29.
- Stato: approvata.
- Decisione: rivolgere i testi pubblici a una persona con il `tu`, usando `la tua famiglia` quando è necessario includere il nucleo familiare. Conservare il plurale soltanto nelle testimonianze, nei contenuti destinati realmente a coppie o gruppi e nelle azioni che Selene compie insieme alla persona. Rendere inoltre esplicita la funzione dei collegamenti: `Scopri` apre una pagina di dettaglio, mentre l'iscrizione viene nominata solo quando l'azione porta al relativo modulo.
- Motivo: evitare passaggi involontari tra singolare e plurale, soprattutto nella pagina `Chi sono`, e fare in modo che ogni pulsante anticipi correttamente ciò che succede dopo il clic.
- Conseguenze: homepage, `Chi sono`, directory corsi, consulenza del sonno, questionario, call, FAQ e prestazioni usano la stessa voce. La bozza disattivata `/dopo-la-nascita` resta esclusa dalla revisione. La precedente indicazione di non modificare `Chi sono` registrata in D-052 è superata soltanto per questa correzione editoriale.
- Collegamenti: `CONTENT_AND_ASSETS.md`, `templates/homepage.html`, `templates/chi_siamo.html`, `templates/iscrizione_corsi.html`, `templates/consulenze_online.html`.

## D-055 — Nessun vicolo cieco nei percorsi attivi

- Data: 2026-07-29.
- Stato: approvata.
- Decisione: chiudere la pagina `Chi sono` con due azioni principali, corsi e consulenza del sonno, e mantenere le prestazioni infermieristiche come collegamento secondario. Ogni pagina di conferma deve offrire almeno una via di ritorno; se un modulo privato non è disponibile, il recapito mostrato deve essere utilizzabile direttamente.
- Motivo: chi arriva in fondo a una pagina deve capire quale azione può compiere senza dover tornare all'header o cercare un recapito nel footer.
- Conseguenze: `Chi sono` non usa una barra fissa e non introduce un contatto WhatsApp generico. La conferma del percorso nascita torna alla homepage e il numero della pagina privata chiusa diventa un collegamento telefonico. Privacy resta priva di CTA commerciale perché è una pagina legale aperta dai moduli.
- Collegamenti: `SITE_MAP_AND_FLOWS.md`, `CONTENT_AND_ASSETS.md`, `templates/chi_siamo.html`, `templates/conferma_iscrizione_accompagnamento.html`, `templates/iscrizione_accompagnamento_privata.html`.

## D-056 — Le pagine si susseguono come scene

- Data: 2026-07-29.
- Stato: implementata.
- Decisione: usare una transizione orizzontale controllata tra tutte le pagine pubbliche dello stesso sito. La homepage occupa idealmente il lato sinistro del racconto: entrando in un percorso la destinazione arriva da destra; tornando alla homepage, anche con una navigazione indietro ripristinata dalla cache del browser, la home viene rivelata da sinistra. La pagina richiesta compare direttamente dietro un sottile bordo rosso: la linea coincide con il bordo fisico della nuova schermata e ne trascina testi, immagini e superfici, invece di attraversare lo schermo da sola o aprire un ritaglio statico. Non esiste una schermata intermedia. L'header resta il riferimento stabile e, quando lo snap desktop è attivo, usa la stessa altezza di 76 px nella homepage e nelle pagine interne. La regia vale per CTA, logo, navigazione principale, menu mobile, footer e collegamenti interni nei contenuti. Ancore nella stessa pagina, collegamenti esterni e area amministrativa mantengono il comportamento standard.
- Motivo: ogni passaggio interno deve continuare lo stesso racconto, indipendentemente dal punto da cui la persona sceglie il percorso. Il bordo rosso rende leggibile il confine in movimento e conserva la funzione di guida assegnata alla firma del brand.
- Conseguenze: Flask continua a servire pagine complete e non viene introdotto un router client-side. Per i collegamenti pubblici idonei, uno script prepara una copia isolata e non interattiva della destinazione, senza eseguirne gli script, e la fa scorrere sopra la pagina corrente: il vecchio contenuto scompare quindi in modo progressivo, seguendo il bordo rosso. L'anteprima conserva l'intero viewport e lo spazio occupato dall'header, rendendo invisibile soltanto la sua copia sotto l'header stabile: misure `vh`, ritagli fotografici e posizione dei contenuti coincidono così con il documento definitivo. Se il link contiene un'ancora verso un'altra pagina, anche la copia viene posizionata sul bersaglio, evitando un passaggio dalla hero prima del contenuto richiesto. Il movimento può iniziare quando CSS, font e immagini del primo viewport sono pronti, senza attendere mappe o contenuti esterni collocati più in basso; la hero della homepage usa già nell'anteprima la stessa composizione fotografica a livelli della pagina caricata. Concluso il movimento, la navigazione reale sostituisce la copia senza ripetere l'entrata orizzontale né la rivelazione dei contenuti già visibili; le animazioni dei capitoli successivi restano disponibili durante lo scroll. Tornando alla homepage, il filo attivo nell'header si apre da destra verso sinistra e l'indicatore delle scene esegue la propria apertura a cucitura, invece di apparire istantaneamente. La preparazione richiede una richiesta HTML aggiuntiva per clic; se non termina entro il tempo previsto o non è disponibile, il collegamento apre comunque la destinazione e usa l'entrata direzionale semplice. La stessa entrata di riserva gestisce la cronologia del browser. Il sistema usa soltanto codice client e asset statici: non aggiunge processi, dipendenze o servizi a pagamento e non cambia il piano Render approvato, pur producendo un modesto aumento di richieste HTML e banda. Questa regia sostituisce la View Transition API nativa, che poteva annullare l'animazione in modo non deterministico. `prefers-reduced-motion` esclude l'effetto e lascia la navigazione immediata; errori JavaScript o CSS non impediscono ai collegamenti di funzionare.
- Collegamenti: `templates/base.html`, `static/css/page-transitions.css`, `static/js/page-transitions.js`.

## D-057 — Un modulo minimo per l'interesse ai corsi

- Data: 2026-07-29.
- Stato: implementata.
- Decisione: quando la homepage non contiene date future, la CTA `Lascia il tuo interesse` apre direttamente un modulo unico di ricontatto. La persona sceglie tra disostruzione pediatrica e tagli sicuri, BLSD, accompagnamento alla nascita, laboratori per l'infanzia e gioco e sviluppo. Il modulo richiede nome, telefono, tematica e consenso privacy; email e note restano facoltative. Non vengono richiesti codice fiscale, dichiarazioni per le prove pratiche o altri dati propri dell'iscrizione.
- Motivo: passare dalla CTA alla directory dei corsi aggiungeva un passaggio senza aiutare chi vuole soltanto conoscere la prossima data. Un ricontatto non è ancora un'iscrizione e deve rispettare il principio di minimizzazione dei dati.
- Conseguenze: la richiesta viene salvata nello stesso gestionale dei corsi con tipo `Da ricontattare`, zero posti occupati e tematica visibile nel titolo. Lo studio riceve l'alert email; la conferma chiarisce che una futura proposta di data non vincola all'iscrizione. I moduli specifici dei singoli corsi restano disponibili per contenuti, date aperte e richieste contestuali.
- Collegamenti: `SITE_MAP_AND_FLOWS.md`, `CONTENT_AND_ASSETS.md`, `templates/interesse_corsi.html`, `app.py`.

## D-058 — La CTA informativa sul sonno apre il confronto delle formule

- Data: 2026-07-29.
- Stato: implementata e verificata a 1440×666 e 390×844 px.
- Decisione: nello snap sonno della homepage la CTA `Scopri la consulenza` apre direttamente la sezione `#formule` di `/consulenze-online`, dove sono presentate consulenza mirata, percorso personalizzato e percorso con affiancamento. Il collegamento secondario `Prima parliamone` continua invece ad aprire la prenotazione della call gratuita.
- Motivo: le due azioni devono mantenere funzioni diverse. `Scopri` serve a comprendere e confrontare l'offerta; la call è il passo successivo per chi desidera parlarne o scegliere uno slot.
- Conseguenze: la transizione tra pagine posiziona anche l'anteprima su `#formule`, con il titolo libero dall'header sticky; non mostra prima la hero o la CTA della call e non produce un secondo salto dopo il caricamento. Il fallback senza animazione conserva il normale comportamento dell'ancora.
- Collegamenti: `SITE_MAP_AND_FLOWS.md`, `CONTENT_AND_ASSETS.md`, `templates/homepage.html`, `templates/consulenze_online.html`, `static/js/page-transitions.js`.

## D-059 — Preproduzione privata esplicita e origine pubblica canonica

- Data: 2026-07-29.
- Stato: implementata nel codice; da attivare e collaudare su Render.
- Decisione: mantenere `APP_ENV=staging`, Basic Auth e `noindex` durante il collaudo a pagamento di SMTP e Calendar, abilitando gli invii reali soltanto con `STAGING_LIVE_INTEGRATIONS=true` e configurazione completa. In produzione richiedere `PUBLIC_BASE_URL` come origine HTTPS esplicita e usare tale origine per canonical, Open Graph, dati strutturati e link assoluti nelle email.
- Motivo: il piano gratuito deve restare incapace di inviare email per errore, mentre la preproduzione deve poter collaudare le integrazioni senza aprire il sito. L'host della richiesta non è una fonte affidabile per la SEO quando il sottodominio Render resta raggiungibile.
- Conseguenze: i fallback Gmail vengono eliminati; preproduzione e produzione rifiutano configurazioni SMTP diverse da Zimbra approvato o prive del secret file Calendar. Il dominio definitivo resta disciplinato da D-027 e viene inserito come valore esterno senza hardcoding nel codice.
- Collegamenti: `config.py`, `app.py`, `templates/base.html`, `templates/consulenze_online.html`, `OPERATIONS.md`, `ROADMAP.md`.

## D-060 — Health check operativo fuori dai limiti applicativi

- Data: 2026-07-29.
- Stato: implementata e verificata su Render.
- Decisione: mantenere `/healthz` fuori dalla Basic Auth dello staging e renderlo esente dai limiti globali di Flask-Limiter, conservando la verifica della connessione al database e la risposta `503` in caso di errore.
- Motivo: Render interroga l'endpoint ogni cinque secondi durante l'avvio. Il limite applicativo generale di 50 richieste l'ora esaurisce quindi la quota del monitor, produce falsi `429` e provoca riavvii periodici di un servizio altrimenti funzionante.
- Conseguenze: le route pubbliche e sensibili mantengono i propri limiti; soltanto l'endpoint tecnico, che non legge né modifica dati applicativi, resta sempre raggiungibile dal monitor. Il deploy `8a4ad84` ha superato 55 richieste consecutive con risposta `200` e nessun nuovo `429`; anche il riavvio successivo alla rimozione dei segreti bootstrap ha mantenuto il controllo stabile.
- Collegamenti: `app.py`, `tests/test_app.py`, `OPERATIONS.md`, `ROADMAP.md`.

## D-061 — Produzione separata e preparazione senza spesa

- Data: 2026-07-29.
- Stato: approvata; configurazione preparata, non applicata.
- Decisione: mantenere lo staging gratuito esistente come ambiente privato e creare, soltanto dopo un futuro ordine esplicito, un Web Service Starter e un PostgreSQL Basic-256mb nuovi e separati per la produzione. Il database gratuito non viene promosso né copiato. La prima accensione delle risorse definitive mantiene `APP_ENV=staging`, Basic Auth, `noindex`, email soppresse, integrazioni reali disattivate, nessun dominio e database non raggiungibile dall'esterno.
- Motivo: un database vuoto e risorse isolate riducono il rischio di trasferire dati sintetici, configurazioni di prova o credenziali dello staging e rendono più chiari rollback, collaudo e cutover.
- Conseguenze: `render.production.yaml` è un Blueprint distinto e non collegato al Blueprint attuale; contiene piani a pagamento ma non produce effetti senza selezione e sincronizzazione manuali. Il 29 luglio il pannello indicava un minimo di 13,30 USD al mese prima di eventuali imposte; il costo va riletto prima della creazione. `main` deve coincidere con il commit approvato prima dell'uso. Email reali, Calendar, DNS, passaggio a `APP_ENV=production` e apertura pubblica conservano autorizzazioni separate. Il database blocca inizialmente ogni accesso esterno; il backup locale richiederà in seguito una sorgente IP stabile e strettamente autorizzata.
- Collegamenti: `render.production.yaml`, `render.yaml`, `OPERATIONS.md`, `ROADMAP.md`, D-027, D-029, D-030, D-059.

## D-062 — Durata effettiva scelta alla conferma delle prestazioni

- Data: 2026-07-29.
- Stato: approvata, implementata e verificata localmente; collaudo reale ancora richiesto.
- Decisione: una richiesta sanitaria proveniente dal sito blocca provvisoriamente 30 minuti. Prima di confermarla Selene indica manualmente nell'admin la durata effettiva, come già fa creando un appuntamento in Arzamed. La durata viene salvata con l'appuntamento e determina l'intervallo occupato nel database e l'orario di fine su Google Calendar.
- Motivo: Arzamed pubblica su Google Calendar l'inizio e la fine effettivi e le prestazioni possono richiedere tempi diversi anche all'interno della stessa tipologia; un catalogo di durate fisse non rappresenterebbe il lavoro reale.
- Conseguenze: la conferma viene rifiutata se la durata manca, non è compresa tra 1 e 480 minuti, supera l'orario di apertura o si sovrappone a richieste, call, corsi o eventi Calendar. Le righe esistenti ricevono 30 minuti tramite migrazione; ogni modifica successiva può aggiornare la durata e l'evento collegato. Il 29 luglio il flusso ha superato i test automatici e il controllo dell'admin a 1440×900 e 390×844 px; durante il collaudo è stata corretta anche la precedenza CSS che nascondeva le card appuntamento su mobile.
- Collegamenti: `app.py`, `templates/admin.html`, `templates/modifica_appuntamento.html`, `migrations/versions/4d8b2c7a91e6_durata_effettiva_appuntamento.py`, `SITE_MAP_AND_FLOWS.md`, `OPERATIONS.md`, `ROADMAP.md`.

## D-063 — Revoca Analytics effettiva

- Data: 2026-07-29.
- Stato: implementata; validazione legale ancora necessaria.
- Decisione: non caricare GA4 prima dell'accettazione esplicita. Una scelta rifiutata o revocata deve impostare a `denied` le categorie Analytics e Ads, impedire nuovi eventi di conversione e far scadere soltanto i cookie riconducibili a Google Analytics. La presenza di `window.gtag` non equivale al consenso: ogni evento di conversione verifica anche la scelta salvata.
- Motivo: la revoca deve produrre un effetto tecnico immediato nella pagina corrente e non soltanto impedire il caricamento nelle visite successive.
- Conseguenze: `GOOGLE_ANALYTICS_ID` resta assente dagli ambienti operativi fino alla validazione professionale; la suite JavaScript verifica assenza di richieste prima del consenso, accettazione, rifiuto, valori salvati non validi, revoca e conservazione dei cookie non Analytics.
- Collegamenti: `static/js/analytics-consent.js`, `static/js/conversion-tracking.js`, `tests/js/analytics-consent.test.js`, `SITE_MAP_AND_FLOWS.md`, `OPERATIONS.md`, `ROADMAP.md`.

## D-064 — Staging stabile su main con deploy manuali

- Data: 2026-07-29.
- Stato: implementata nel codice e applicata al Web Service il 2026-07-30; il collegamento del Blueprint è stato poi revocato dalla D-066.
- Decisione: fare seguire al Blueprint e al Web Service di staging il branch `main`, mantenendo `autoDeployTrigger` disattivato. Il branch identifica la linea stabile del progetto; il commit effettivamente distribuito continua a essere scelto e verificato prima di ogni deploy manuale.
- Motivo: i branch di lavorazione precedenti non devono restare configurazione permanente dell'ambiente condiviso e non devono creare divergenza tra pannello Render e Blueprint.
- Conseguenze: al momento dell'allineamento Blueprint e Web Service puntavano a `main`, con Auto Sync e auto-deploy disattivati. L'approvazione della modifica di branch nel Blueprint avviò comunque un deploy del commit `e4fea38`; l'esecuzione fu annullata e il deploy live rimase `8a4ad84`. Le sincronizzazioni Blueprint vanno quindi trattate come operazioni capaci di avviare un deploy anche quando i nuovi commit non lo fanno automaticamente. L'allineamento non modificò piani, dominio, integrazioni o segreti. Lo stato successivo è quello della D-066: Blueprint disconnesso, Web Service ancora su `main`.
- Collegamenti: `render.yaml`, `OPERATIONS.md`, `ROADMAP.md`.

## D-065 — L'ultima disponibilità può accogliere una coppia

- Data: 2026-07-29.
- Stato: sostituita e precisata da D-072.
- Decisione: per i corsi individuali una richiesta di coppia occupa due posti ma resta accettabile quando, al momento dell'invio, il corso ha ancora un solo posto disponibile. Dopo il salvataggio la data non accetta altre richieste. Le iscrizioni annullate non occupano posti e possono rendere nuovamente disponibile la data.
- Motivo: l'eccezione sull'ultimo posto è una scelta operativa esplicita dell'attività, non un errore di capienza da bloccare automaticamente.
- Conseguenze: la contestazione sul limite inderogabile non è più valida nei termini formulati: 14 è la capienza nominale tipica e 15 è l’esito massimo dell’iscrizione automatica in quel caso, non un divieto assoluto per l’operatore. La regola completa e la lista d’attesa sono disciplinate da D-072.
- Collegamenti: `app.py`, `tests/test_app.py`, `SITE_MAP_AND_FLOWS.md`, `ROADMAP.md`.

## D-066 — Revoca del Sync Hook tramite disconnessione del Blueprint

- Data: 2026-07-30.
- Stato: approvata dall'attività e implementata.
- Decisione: disconnettere il Blueprint dello staging dopo che il relativo Sync Hook è stato visualizzato durante un controllo operativo e non può più essere considerato affidabile. Mantenere Web Service e PostgreSQL esistenti, senza ricollegare il Blueprint fino a una finestra di deploy controllata.
- Motivo: Render non espone una rotazione isolata del Sync Hook; la disconnessione ne revoca l'uso senza eliminare le risorse gestite.
- Conseguenze: al termine della disconnessione lo staging non era più gestito dal Blueprint, il Web Service restava collegato a `main`, il database era intatto e il deploy live era ancora `8a4ad84`. La disconnessione non avviò deploy e il controllo immediatamente successivo di `/healthz` restituì `200`. Nella stessa giornata il database fu poi migrato e il deploy manuale `148ec36` riallineò codice e schema, come registrato in `OPERATIONS.md` e `ROADMAP.md`. Il futuro ricollegamento deve verificare il piano proposto e considerare la prima sincronizzazione capace di avviare un deploy.
- Collegamenti: `render.yaml`, `OPERATIONS.md`, `ROADMAP.md`.

## D-067 — Google Calendar API unica per lettura e scrittura

- Data: 2026-07-30.
- Stato: approvata dall'attività, implementata e verificata con un test reale controllato; configurazione nell'ambiente Render autorizzato e prove end-to-end ancora da completare.
- Decisione: usare un unico account di servizio e Google Calendar API per leggere gli impegni sincronizzati da Arzamed e per creare, modificare o cancellare gli eventi del sito. Eliminare l'URL iCal dalla configurazione.
- Motivo: il calendario Google operativo è già il collante bidirezionale con Arzamed e la scrittura richiede comunque un'identità API. Usare la stessa integrazione anche in lettura riduce segreti e percorsi di errore duplicati.
- Conseguenze: l'account Google dello studio resta proprietario del calendario; l'app usa un'identità tecnica separata con accesso limitato agli eventi del solo calendario operativo. La lettura API espande le ricorrenze, conserva una cache per giorno e riusa la copia scaduta in caso di errore. Il 30 luglio 2026 sono stati verificati progetto Cloud, API, identità tecnica, chiave e condivisione del calendario con permesso di modifica degli eventi. Un test reale controllato ha completato autenticazione, lettura, creazione, rilettura e cancellazione immediata di un evento sintetico. Il JSON resta escluso da Git e non documentato; mancano ancora l'inserimento sicuro nell'ambiente Render autorizzato e il collaudo completo dei flussi con Calendar ed email reali.
- Collegamenti: `app.py`, `config.py`, `render.production.yaml`, `OPERATIONS.md`, `ROADMAP.md`.

## D-068 — La casella Zimbra riceve gli avvisi amministrativi

- Data: 2026-07-30.
- Stato: approvata dall'attività; da configurare nella preproduzione privata.
- Decisione: usare `info@scstudioinfermieristico.it` come valore di `MAIL_ADMIN_RECIPIENT`, oltre che come casella mittente approvata.
- Motivo: le notifiche operative del sito devono arrivare nella casella ufficiale già presidiata e collaudata, senza introdurre un secondo indirizzo o inoltri non necessari.
- Conseguenze: nuove prenotazioni, richieste di call, iscrizioni e ricontatti inviano l'avviso interno alla casella Zimbra dello studio. Il valore viene inserito soltanto nell'ambiente autorizzato; non abilita invii nello staging gratuito e non modifica `MAIL_SUPPRESS_SEND`.
- Collegamenti: `OPERATIONS.md`, `config.py`, `app.py`, `render.production.yaml`.

## D-069 — Sistema permanente per la produzione social

- Data: 2026-08-03.
- Stato: approvata dall'attività e documentata.
- Decisione: separare le regole permanenti per i contenuti Instagram e TikTok dai pacchetti settimanali. Il sistema generale disciplina ruoli, stati, fonti, approvazioni, registrazione, montaggio, consegne e misurazione. Ogni cartella settimanale contiene temi, script, CTA, calendario e scelte specifiche.
- Motivo: permettere al creator di riprendere il lavoro senza ricostruire ogni volta il metodo e senza confondere decisioni valide per una settimana con regole durevoli.
- Conseguenze: le nuove settimane partono da un template comune, mantengono un registro delle fonti e vengono riviste a 7 e 30 giorni. Il pacchetto settimanale può derogare al sistema solo in modo esplicito e approvato.
- Collegamenti: `MARKETING_PLAN.md`, `CONTENT_AND_ASSETS.md`, `reels-creator-system/README.md`, `reels-2026-08-03/README.md`.

## D-070 — I tre post fissati occupano gli slot editoriali ordinari

- Data: 2026-08-03.
- Stato: approvata.
- Decisione: distribuire i tre post destinati al fissaggio in tre normali slot editoriali prima del lancio: **Inizia da qui** nella settimana 10-16 agosto, **Corsi pratici a Montesilvano** nella settimana 17-23 agosto e **Consulenza sonno 0-12 mesi online** nella settimana 24-30 agosto. Il 3 settembre si controllano e si fissano definitivamente i tre post. Ciascuno sostituisce il carosello o la fotografia editoriale della settimana e non si aggiunge alla frequenza prevista.
- Motivo: preparare il profilo senza introdurre un quarto contenuto settimanale e senza concentrare tre pubblicazioni istituzionali nello stesso periodo.
- Conseguenze: nelle tre settimane la cadenza resta di due video più il post strategico; il piano marketing registra date e controllo finale, mentre il sistema del creator applica la stessa regola ai calendari futuri.
- Collegamenti: `MARKETING_PLAN.md`, `reels-creator-system/README.md`.

## D-071 — Gli stati esterni sono evidenze datate, non verità correnti

- Data: 2026-08-13.
- Stato: approvata come regola di governo documentale.
- Decisione: ogni affermazione sullo stato esterno di Render, dominio, email, Calendar, profili social, pubblicazioni e piattaforme deve indicare data ed evidenza del controllo. Una verifica storica non prova lo stato corrente; il repository può confermare codice e configurazione dichiarativa, non ciò che è live nei pannelli esterni.
- Motivo: l'audit ha trovato decisioni corrette al momento della registrazione ma formulate come stato presente anche dopo verifiche successive, in particolare i riferimenti al deploy `8a4ad84`, alla configurazione Calendar ancora assente e ai contenuti social soltanto programmati.
- Conseguenze: prima di deploy, apertura pubblica, attivazione di integrazioni o campagna si riconciliano in sola lettura commit live, piano, variabili non sensibili, dominio e ultimo esito disponibile. Uno stato `Programmato` rimasto oltre l'orario previsto diventa `da verificare`, non `Pubblicato`. `ROADMAP.md` distingue la data della revisione documentale dalla data dell'ultima evidenza esterna.
- Collegamenti: `ROADMAP.md`, `OPERATIONS.md`, `CONTENT_AND_ASSETS.md`, `MARKETING_PLAN.md`.

## D-072 — Capienza online, lista d’attesa e deroga amministrativa

- Data: 2026-08-13.
- Stato: approvata e implementata localmente; collaudo end-to-end ancora richiesto.
- Decisione: ogni edizione ha una capienza nominale configurabile. Il sito accetta una richiesta soltanto se, prima dell’invio, i posti occupati sono inferiori alla capienza nominale; una coppia può occupare l’ultimo posto nominale e portare il totale a `capienza + 1`. Raggiunta la capienza nominale, nuove richieste entrano in lista d’attesa. L’admin può sempre superare il limite online, ma deve confermare l’eccezione e registrarne il motivo.
- Motivo: con capienza nominale 14, a 13 adesioni deve restare possibile accettare sia un singolo, arrivando a 14, sia una coppia, arrivando a 15. Il valore 15 limita il flusso automatico del sito in quel caso; non rappresenta un limite fisico inderogabile per l’inserimento manuale.
- Conseguenze: la prima persona in lista d’attesa riceve automaticamente un invito valido 24 ore quando si libera capienza. Le richieste in lista o invitate non occupano posti finché l’invito non viene accettato. L’admin conserva il motivo di ogni superamento del limite online.
- Collegamenti: `app.py`, `templates/admin.html`, `templates/accetta_lista_attesa.html`, `tests/test_app.py`, D-065.

## D-073 — L’area admin è una regia operativa a account singolo

- Data: 2026-08-13.
- Stato: approvata e implementata localmente; collaudo mobile e integrazioni reali ancora richiesti.
- Decisione: organizzare l’admin in Agenda, Richieste, Corsi, Persone, Attività, Errori e Impostazioni. La vista iniziale è l’agenda giornaliera con accesso alla settimana. Tutte le richieste aperte hanno prossima azione e scadenza; quelle scadute restano bloccanti, diventano urgenti e generano un promemoria. Il lancio usa un solo account, sessione inattiva di 60 minuti e tracciamento append-only delle modifiche.
- Motivo: il pannello precedente separava i dati per modulo ma non sosteneva il lavoro quotidiano, la riconciliazione degli errori o il passaggio da richiesta a appuntamento/iscrizione.
- Conseguenze: l’admin crea appuntamenti in stato `In attesa`, pause e chiusure; propone slot con link di accettazione; gestisce stati, note, attività, corsi duplicabili o unificabili, spostamenti, export CSV/PDF e incontri del percorso nascita. Telefono ed email segnalano possibili duplicati ma non uniscono automaticamente; il codice fiscale unisce le persone dei corsi e le altre pratiche vengono collegate manualmente. Multiaccount, ruoli e assegnazioni restano fuori dal lancio.
- Collegamenti: `app.py`, `templates/admin.html`, `templates/admin_dettaglio.html`, `static/css/admin.css`, `migrations/versions/a13d8f7c2b40_strumenti_operativi_area_admin.py`.

## D-074 — `scstudioinfermieristico.it` è il dominio definitivo

- Data: 2026-08-13.
- Stato: approvata.
- Decisione: chiudere come fallita la trattativa per `studioinfermieristico.it` e mantenere `scstudioinfermieristico.it`, già acquistato e controllato dall’attività, come dominio definitivo.
- Motivo: la trattativa non ha prodotto l’acquisizione e non deve più condizionare canonical, configurazione, materiali o calendario di lancio.
- Conseguenze: non esiste più una biforcazione sul dominio principale. Il collegamento DNS e l’apertura pubblica restano azioni esterne soggette ai gate di pre-lancio; questa decisione non prova che il dominio sia già collegato al servizio live.
- Collegamenti: D-027, `OPERATIONS.md`, `ROADMAP.md`.

## D-075 — TikTok sospeso fino a nuova decisione

- Data: 2026-08-13.
- Stato: approvata.
- Decisione: accantonare pubblicazione, adattamenti e misurazione su TikTok fino a data da destinarsi. Instagram resta il canale social operativo; i file TikTok esistenti restano materiale storico, non attività programmata.
- Motivo: evitare che calendari superati e consegne non verificate continuino a essere interpretati come impegni correnti.
- Conseguenze: checklist e piani non devono trattare TikTok come gate di lancio. La riattivazione richiederà una nuova decisione esplicita e un calendario aggiornato.
- Collegamenti: D-069, `MARKETING_PLAN.md`, `CONTENT_AND_ASSETS.md`, `reels-creator-system/README.md`.

## D-076 — Vista mensile, richieste organizzative e quiz entrano nel perimetro di lancio

- Data: 2026-08-13.
- Stato: approvata e implementata localmente; collaudo visuale e integrazioni reali ancora richiesti.
- Decisione: anticipare dal post-lancio tre estensioni. L’admin offre una vista mensile compatta con accesso al dettaglio giornaliero. Aziende e gruppi usano un modulo pubblico e una coda dedicati, con conferma di ricezione, attività generate dai passaggi di stato, proposta email tracciata e conversione in corso riservato. Il quiz `Da dove parto?` orienta verso flussi pubblici già approvati senza inviare o conservare risposte.
- Motivo: queste funzioni riducono tre attriti già visibili prima del lancio: lettura del carico su più settimane, gestione impropria delle richieste organizzative nel modulo individuale e difficoltà di scelta fra offerte diverse.
- Conseguenze: i corsi generati da una richiesta organizzativa hanno stato `Chiuso`, compaiono nell’agenda e in Google Calendar ma non tra le date pubbliche. La richiesta aziendale non conferma disponibilità, data o preventivo. Il quiz non formula diagnosi, non raccoglie dati sanitari e lascia sempre visibili tutte le alternative. Multiaccount, ruoli e pagamenti restano esclusi.
- Collegamenti: `app.py`, `templates/admin.html`, `templates/admin_dettaglio.html`, `templates/richiesta_azienda.html`, `templates/da_dove_parto.html`, `migrations/versions/c84f2d1a9e70_richieste_aziende_e_gruppi.py`, `ROADMAP.md`.


## D-077 — L’admin può creare appuntamenti con contatti incompleti

- Data: 2026-08-13.
- Stato: approvata e implementata localmente; collaudo visuale ancora richiesto.
- Decisione: nella creazione manuale di un appuntamento, telefono ed email sono facoltativi. Se uno o entrambi mancano, l’admin chiede una conferma esplicita prima del salvataggio e registra nell’audit i contatti assenti. Un valore compilato ma non valido resta bloccante. Nome, prestazione, data, ora e durata restano obbligatori.
- Motivo: l’operatore può conoscere l’impegno prima di disporre di tutti i recapiti; rifiutare l’inserimento o svuotare il modulo crea perdita di lavoro senza aumentare l’affidabilità del dato.
- Conseguenze: il modulo conserva i valori quando il server rileva un errore, usa il calendario nativo per la data e menu distinti per ore e minuti con granularità di cinque minuti. I contatti mancanti possono essere integrati successivamente dalla scheda della pratica.
- Collegamenti: `app.py`, `templates/admin.html`, `static/js/admin-azioni.js`, `static/css/admin.css`, `tests/test_app.py`.

## D-078 — L’agenda admin si apre sulla vista mensile

- Data: 2026-08-16.
- Stato: approvata dall’attività e implementata.
- Decisione: aprire `/admin` sulla vista mensile e ordinare i controlli dell’agenda come `Mese`, `Settimana`, `Giorno`. Le viste settimanale e giornaliera restano disponibili tramite parametro esplicito.
- Motivo: offrire all’accesso una lettura immediata del carico complessivo e rendere l’ordine dei controlli coerente con la vista iniziale.
- Conseguenze: questa decisione sostituisce D-073 soltanto nel punto in cui indicava l’agenda giornaliera come vista iniziale. Un valore `vista` assente o non valido apre il mese corrente; gli strumenti operativi esclusi dalla griglia mensile restano disponibili nelle viste settimana e giorno.
- Collegamenti: `app.py`, `templates/admin.html`, `tests/test_app.py`, D-073, D-076.

## D-079 — Le risorse definitive iniziano come preproduzione privata pagata

- Data: 2026-08-23.
- Stato: approvata e implementata.
- Decisione: creare dal Blueprint dedicato un Web Service Starter e un PostgreSQL Basic-256mb da 1 GB in Francoforte, per un costo previsto di 13,30 USD al mese più eventuali imposte, mantenendoli come preproduzione privata con `APP_ENV=staging`, Basic Auth, `noindex`, invii soppressi, integrazioni reali disattivate e nessun dominio personalizzato.
- Motivo: i collaudi SMTP, Calendar e dei flussi end-to-end richiedono risorse separate e a pagamento, ma non giustificano l'apertura pubblica o il cutover di produzione prima della chiusura dei P0.
- Conseguenze: il database gratuito non viene promosso né copiato; Auto Sync e auto-deploy restano disattivati. Dopo il primo accesso amministrativo le variabili `ADMIN_BOOTSTRAP_*` vengono rimosse dal pannello e dal Blueprint, mentre l'account resta nel database. Finché `STAGING_LIVE_INTEGRATIONS=false`, il software non deve autenticare, leggere o scrivere su Google Calendar. Secret file Google, integrazioni reali, backup esterno, deploy successivi, `APP_ENV=production`, DNS e dominio conservano gate distinti.
- Collegamenti: `render.production.yaml`, `OPERATIONS.md`, `ROADMAP.md`, D-030, D-061, D-071.

## D-080 — Google Calendar è una dipendenza degradabile e non condivide trasporti HTTP

- Data: 2026-08-25.
- Stato: approvata e implementata localmente; deploy e nuovo collaudo in preproduzione richiesti.
- Decisione: ogni operazione Google Calendar usa un proprio trasporto HTTP autenticato con timeout breve. Le letture della stessa giornata usano uno snapshot unico, una cache sincronizzata e un solo tentativo concorrente; dopo un errore un circuito breve evita raffiche verso Google e ammette un fallback stale limitato. Le richieste web non eseguono retry sincroni prolungati.
- Motivo: il collaudo con Calendar ID non valido e accessi concorrenti ha causato un crash nativo del worker Gunicorn, perdita dell'health check e `502`. Ridurre soltanto i thread avrebbe nascosto la condivisione non sicura senza rendere Calendar una dipendenza realmente degradabile.
- Conseguenze: un errore Calendar non annulla il dato locale e viene registrato in `RegistroEvento`; il sito e `/healthz` devono restare disponibili. La disponibilità locale durante il circuito non dimostra che Arzamed sia libero. La produzione resta bloccata finché il test concorrente controllato non esclude crash e riavvii dell'istanza.
- Collegamenti: `app.py`, `config.py`, `tests/test_app.py`, `OPERATIONS.md`, `ROADMAP.md`, D-071, D-079.

## D-081 — Le sincronizzazioni Calendar fallite vengono ritentate automaticamente

- Data: 2026-08-25.
- Stato: approvata e implementata localmente; deploy e collaudo reale richiesti.
- Decisione: prima della riconciliazione oraria, il sistema riprova automaticamente le pratiche attive con sincronizzazione `da_sincronizzare`, `errore` o `mancante`. Il ciclo invia all’indirizzo amministrativo una sola email riepilogativa di successo, fallimento o esito parziale quando esiste almeno un tentativo. Gli stati `difforme` ed `eliminato_esternamente` restano esclusi dal retry e richiedono una scelta esplicita dell’operatore.
- Motivo: il dato locale sopravvive già a un guasto Calendar, ma un evento mai creato non deve restare disallineato fino a un intervento manuale dopo il ripristino della dipendenza.
- Conseguenze: il recupero automatico avviene al primo ciclo orario utile, non istantaneamente. Prima di creare un evento privo di `google_event_id`, il retry cerca su Calendar le proprietà private `studioEntity` e `studioEntityId`: se trova una corrispondenza la ricollega e la aggiorna, evitando duplicati quando un precedente `insert` era riuscito ma la risposta era andata persa. Più corrispondenze bloccano il recupero automatico. Dopo il successo gli errori Calendar aperti della pratica vengono chiusi conservandone lo storico; un fallimento resta visibile e viene ritentato nel ciclo successivo senza annullare il dato locale.
- Collegamenti: `app.py`, `tests/test_app.py`, `OPERATIONS.md`, `ROADMAP.md`, D-073, D-080.

## D-082 — Le modifiche umane su Calendar richiedono una decisione prioritaria

- Data: 2026-08-26.
- Stato: approvata, implementata e verificata localmente; deploy e collaudo reale ancora richiesti.
- Decisione: trattare sia `404/410` sia `status="cancelled"` come `eliminato_esternamente`. Gli stati `difforme` ed `eliminato_esternamente` non entrano nell’autoretry e aprono un avviso prioritario al primo ingresso utile nell’admin. L’ingresso esegue una riconciliazione rapida soltanto se il controllo precedente non è abbastanza recente; timeout, circuito e fallback di D-080 restano applicati e l’admin non viene bloccato da Google. `Decidi dopo` nasconde il modal per i soli conflitti già visti nella sessione, lasciando banner, stato e anomalia aperti.
- Motivo: una modifica o cancellazione manuale può essere intenzionale e non può essere interpretata come guasto tecnico. Ricreare automaticamente l’evento o chiudere l’anomalia senza scelta potrebbe contraddire una decisione sanitaria e nascondere il disallineamento.
- Conseguenze: una modifica temporale di appuntamento o call può essere applicata al database soltanto dopo un nuovo controllo di disponibilità, audit ed email di spostamento; i titoli non vengono interpretati per ricavare dati sanitari o anagrafici. La conferma dei dati del sito riscrive Calendar. Un evento eliminato può essere ricreato con un nuovo ID senza nuova email oppure portare all’annullamento tramite il normale workflow con email. Il comando generico `Segna risolto` e la sincronizzazione in blocco sono vietati per questi due stati. Il 26 agosto il modal è stato verificato con dati sintetici a 1440×900 e 390×844 px: nessun overflow di pagina, confronto completo, azioni da almeno 44 px, `Decidi dopo` persistente nella sessione e riproposizione dopo un nuovo login.
- Collegamenti: `app.py`, `config.py`, `templates/admin.html`, `templates/admin_dettaglio.html`, `static/css/admin.css`, `static/js/admin-azioni.js`, `tests/test_app.py`, `SITE_MAP_AND_FLOWS.md`, `OPERATIONS.md`, `ROADMAP.md`, D-073, D-080, D-081.

## D-083 — Gli istanti operativi sono UTC e l’admin li mostra nel fuso italiano

- Data: 2026-08-26.
- Stato: approvata e implementata localmente; verifica dopo il deploy richiesta.
- Decisione: salvare i nuovi timestamp tecnici e di audit come UTC senza offset nelle colonne `DateTime` esistenti e convertirli in `Europe/Rome` soltanto in visualizzazione. I log admin mostrano anche `CET` o `CEST`; date e orari civili di appuntamenti, corsi e attività restano nel fuso italiano.
- Motivo: il server registrava `datetime.now()` nel proprio fuso UTC e l’admin stampava il valore senza conversione, mostrando due ore in meno durante l’ora legale. Salvare ore locali senza offset renderebbe inoltre ambigua l’ora ripetuta al ritorno all’ora solare.
- Conseguenze: i timestamp storici già prodotti dal servizio Render vengono interpretati come UTC e appaiono corretti senza migrazione o riscrittura distruttiva. `ZoneInfo` applica le regole CET/CEST; i test coprono il salto primaverile, le due diverse 02:30 autunnali e il rendering admin. Le scadenze relative e i confronti tecnici usano UTC, mentre le regole del calendario operativo usano la data locale italiana.
- Collegamenti: `app.py`, `templates/admin.html`, `templates/admin_dettaglio.html`, `templates/admin_questionario_sonno.html`, `templates/accetta_lista_attesa.html`, `tests/test_app.py`, `OPERATIONS.md`, `ROADMAP.md`.

## D-084 — Il collaudo reale chiude integrazioni, prestazioni e resilienza condivisa

- Data: 2026-08-26.
- Stato: approvata e verificata nella preproduzione privata.
- Decisione: considerare superato il blocco P0 relativo a SMTP reale, Google Calendar, flusso delle prestazioni sanitarie e resilienza delle integrazioni condivise, sulla base del collaudo controllato svolto dal 24 al 26 agosto 2026 con dati sintetici. In `ROADMAP.md` gli step 8, 9 e 13 passano a `Completato`.
- Motivo: la prova ha verificato consegna e tracciamento delle email, salvataggio locale durante un guasto SMTP, creazione, modifica e cancellazione Calendar senza duplicati, fuso `Europe/Rome`, rilevazione e decisione su modifiche o cancellazioni esterne, recupero automatico dopo indisponibilità e conservazione del dato principale. La build precedente aveva prodotto un `502`, errori TLS e crash del worker con code 139; dopo D-080, D-081 e D-082 il medesimo perimetro è stato riprovato con esito positivo e autoretry reale `1/1` riuscito.
- Conseguenze: le richieste di deploy e collaudo reale ancora indicate negli stati storici di D-080, D-081 e D-082 risultano chiuse da questa evidenza, senza rimuovere la traccia del fallimento iniziale. Tutti gli appuntamenti sintetici sono stati eliminati; log tecnici e audit possono restare come evidenza. Questo esito non completa i flussi specifici di corsi o consulenza sonno, non valida privacy, testi legali, GA4, dominio o campagna e non autorizza `APP_ENV=production`, rimozione di Basic Auth/`noindex`, DNS o apertura pubblica. La verifica post-deploy del timestamp admin prevista da D-083 resta separata.
- Collegamenti: `OPERATIONS.md`, `ROADMAP.md`, D-071, D-079, D-080, D-081, D-082, D-083.

## D-085 — Admin e directory corsi mostrano il contesto operativo

- Data: 2026-08-27.
- Stato: approvata, implementata e verificata localmente a 1440×900 e 390×844 px.
- Decisione: distinguere nella scheda appuntamento lo stato della pratica dallo stato Google Calendar; mostrare nei log e negli errori il nome della persona, del corso o dell’attività accanto all’ID; separare nell’admin la creazione di una nuova edizione dalla gestione corsi e proporre `S.C. Studio Infermieristico` come luogo iniziale modificabile. Nel sito pubblico il quiz `Da dove parto?` riceve un richiamo dedicato nell’header, la CTA della disostruzione diventa `Iscriviti ora` e la directory corsi apre con tutte le edizioni pubbliche future già organizzate, collegate al modulo con data preselezionata.
- Motivo: stati e identificativi privi di contesto rallentano la gestione quotidiana; nello stesso modo, una panoramica per sole tipologie obbliga chi arriva dalla homepage a cercare di nuovo una data già pubblicata.
- Conseguenze: non cambia lo schema dati. I riferimenti dei log vengono risolti al momento della visualizzazione e, se la pratica non esiste più, resta disponibile l’ID storico. La lista pubblica include edizioni future `Aperto` o `Completo`, esclude corsi privati, annullati o archiviati e preseleziona soltanto date ancora aperte. Il collaudo con dati sintetici ha verificato assenza di overflow, leggibilità del richiamo quiz, lista edizioni, pannello nuovo corso, riferimenti negli errori ed etichette di stato appuntamento/Calendar.
- Collegamenti: `app.py`, `templates/admin.html`, `templates/admin_dettaglio.html`, `templates/base.html`, `templates/iscrizione_corsi.html`, `templates/iscrizione_corso.html`, `static/css/admin.css`, `static/css/base.css`, `static/css/internal-pages.css`, `static/js/admin-azioni.js`, `CONTENT_AND_ASSETS.md`, `ROADMAP.md`, `tests/test_app.py`.

## D-086 — L’etichetta dell’edizione corso è un dato descrittivo esteso

- Data: 2026-08-27.
- Stato: approvata e implementata localmente; deploy della migrazione e ripetizione del collaudo PostgreSQL richiesti.
- Decisione: portare `iscrizione_corso.data_corso` da `VARCHAR(20)` a `VARCHAR(255)` nel modello e tramite la revisione Alembic `e2f4a6b8c901`. Rendere inoltre la sticky bar di `base.html` indipendente dal contesto della pagina originaria: quando una pagina 500 deriva da `iscrizione_corso` ma non dispone della variabile `corso`, la barra viene disattivata.
- Motivo: `data_corso` conserva un’etichetta leggibile composta da data, ora e luogo, oltre a valori come `Da ricontattare per prossime date` e `Percorso di 9 incontri`; il limite di 20 caratteri causava `StringDataRightTruncation` al primo inserimento reale su PostgreSQL. Durante lo stesso errore, il template 500 tentava di leggere `corso.has_open_dates` e generava un secondo errore Jinja.
- Conseguenze: l’upgrade amplia la colonna senza trasformare né troncare i valori esistenti. Il downgrade a 20 caratteri non è sicuro dopo il salvataggio di etichette più lunghe e può richiedere una bonifica esplicita dei dati. Prima di riprendere il collaudo corsi bisogna distribuire il codice, applicare `flask db upgrade`, confermare la revisione `e2f4a6b8c901` con `flask db check` e ripetere l’iscrizione singola che aveva prodotto HTTP 500.
- Collegamenti: `app.py`, `templates/base.html`, `migrations/versions/e2f4a6b8c901_estende_data_corso.py`, `tests/test_app.py`, `tests/test_migrations.py`, `OPERATIONS.md`, `ROADMAP.md`, D-085.

## D-087 — Data, luogo e interesse restano azioni distinte nel modulo corsi

- Data: 2026-08-27.
- Stato: approvata, implementata e verificata localmente a 1440×900 e 390×844 px.
- Decisione: mostrare nelle iscrizioni data e ora come unica scelta modificabile e il luogo dell’edizione in un campo separato di sola lettura, aggiornato in base alla data. Quando le date aperte non sono compatibili con le esigenze della persona, presentare sotto i dati dell’edizione un’azione separata `Lascia il tuo interesse`, diretta al modulo minimo di ricontatto con la tematica già preselezionata.
- Motivo: il luogo è una proprietà dell’edizione e non una preferenza dell’iscritto; inserirlo nell’etichetta della data rendeva meno leggibili entrambi i dati. `Nessuna data compatibile` non è una data e non deve apparire nello stesso menu: confonderebbe una richiesta di ricontatto con un’iscrizione e richiederebbe dati amministrativi non necessari.
- Conseguenze: il valore descrittivo completo continua a essere salvato in `iscrizione_corso.data_corso`, quindi email e admin conservano data, ora e luogo. La richiesta d’interesse usa il flusso già minimizzato, non occupa posti e può essere inviata anche quando esistono altre date aperte. Il collaudo responsive ha verificato aggiornamento del luogo, tematica preselezionata, assenza del codice fiscale nel ricontatto e assenza di overflow. Non cambia lo schema dati.
- Collegamenti: `SITE_MAP_AND_FLOWS.md`, `CONTENT_AND_ASSETS.md`, `ROADMAP.md`, `app.py`, `templates/iscrizione_corso.html`, `templates/interesse_corsi.html`, `templates/base.html`, `static/css/components.css`, `static/js/course-registration.js`, `tests/test_app.py`, `tests/js/course-registration.test.js`, D-057, D-086.

## D-088 — La mail al partecipante segue la decisione amministrativa sul posto

- Data: 2026-08-27.
- Stato: approvata, implementata e verificata localmente.
- Decisione: all’invio di un modulo corso, compreso il percorso nascita privato, salvare una richiesta `Nuova` e inviare soltanto l’alert Zimbra allo studio. La pagina di esito dichiara che il posto non è confermato. La mail al partecipante parte sul primo passaggio admin a `Confermato`; annullamento e spostamento individuale inviano le rispettive comunicazioni.
- Motivo: una ricevuta automatica immediata può essere interpretata come conferma del posto prima della verifica dello studio. Stato gestionale e comunicazione devono coincidere, senza duplicare messaggi quando l’admin seleziona nuovamente lo stesso stato.
- Conseguenze: le richieste collegate a una data richiedono l’email; i ricontatti senza data mantengono email facoltativa e flusso minimo. Stato o spostamento vengono persistiti prima di SMTP; un errore di invio non annulla l’operazione ed è registrato in `EmailOperativa` e `RegistroEvento`. Le iscrizioni inserite manualmente già come `Confermato` inviano la stessa mail. Le pagine di conferma pubblica e privata sono state controllate a 1440 x 900 e 390 x 844 px senza overflow; la suite locale passa con 225 test Python e 33 test JavaScript. Non cambia lo schema dati.
- Collegamenti: `SITE_MAP_AND_FLOWS.md`, `CONTENT_AND_ASSETS.md`, `OPERATIONS.md`, `ROADMAP.md`, `app.py`, `templates/iscrizione_corso.html`, `templates/conferma_iscrizione_corso.html`, `templates/conferma_iscrizione_accompagnamento.html`, `templates/admin.html`, `templates/admin_dettaglio.html`, `static/css/components.css`, `tests/test_app.py`, D-057, D-087.

## D-089 — La gestione di un’edizione parte dagli iscritti e gli errori restano nel modulo

- Data: 2026-08-27.
- Stato: approvata, implementata e verificata localmente a 1440×900 e 390×844 px.
- Decisione: aprire i corsi dall’agenda e dalla panoramica direttamente sulla scheda dell’edizione, con la lista dei partecipanti come prima sezione operativa. Nei moduli corso, mostrare l’errore dentro il modulo, portare focus e scroll sul campo evidenziato e conservare i dati inseriti. Per la disostruzione, mostrare i dati del secondo partecipante soltanto con `Coppia`, rendendo obbligatorio il nome e facoltativo il codice fiscale. Il dettaglio del calendario homepage dispone di un comando esplicito di chiusura che restituisce il focus al giorno selezionato.
- Motivo: l’azione più frequente su un corso già programmato è verificare chi partecipa; filtri intermedi, ritorno in cima e campi condizionali sempre visibili rallentano rispettivamente l’operatore e la persona che compila.
- Conseguenze: il collegamento storico `/admin?corso_id=<id>#admin-corsi` continua a filtrare la tabella, ma `Vedi iscritti` e gli eventi agenda usano `/admin/pratica/Corso/<id>#partecipanti-corso`. Il server ignora eventuali dati del secondo partecipante inviati per una partecipazione singola. Il controllo responsive ha verificato lista partecipanti, campi coppia, chiusura del calendario con ritorno del focus ed errore telefono evidenziato senza overflow; la suite passa con 227 test Python e 35 test JavaScript. Non cambia lo schema dati.
- Collegamenti: `SITE_MAP_AND_FLOWS.md`, `CONTENT_AND_ASSETS.md`, `ROADMAP.md`, `app.py`, `templates/admin.html`, `templates/admin_dettaglio.html`, `templates/homepage.html`, `templates/iscrizione_corso.html`, `static/css/admin.css`, `static/css/components.css`, `static/js/calendario.js`, `static/js/course-registration.js`, `tests/test_app.py`, `tests/js/course-registration.test.js`, D-073, D-078, D-087.

## D-090 — L’annullamento dell’edizione avvisa i partecipanti confermati

- Data: 2026-08-27.
- Stato: approvata, implementata e verificata localmente; invio reale ancora da collaudare nel flusso corsi.
- Decisione: quando l’admin archivia un’intera edizione, sia essa un corso o un laboratorio, salvare prima `stato="Annullato"` e `archiviato_il`, quindi rimuovere l’evento Calendar e inviare una mail ai soli partecipanti `Confermato` e non archiviati. Tutte le comunicazioni corso al partecipante riportano i recapiti pubblici approvati `380 631 7175` e `info@scstudioinfermieristico.it`.
- Motivo: l’annullamento dell’edizione riguarda chi possiede già un posto, mentre richieste non confermate, liste d’attesa e pratiche archiviate non devono ricevere un avviso che presuppone l’iscrizione. Calendar e SMTP restano dipendenze secondarie rispetto al dato locale.
- Conseguenze: email mancanti e invii falliti vengono conteggiati e segnalati all’admin; gli errori SMTP restano tracciati in `EmailOperativa` e `RegistroEvento` senza ripristinare il corso. Una richiesta ripetuta su un’edizione già archiviata non reinvia le mail. I test coprono corso, laboratorio, esclusione degli stati non confermati, email mancante, guasto SMTP, recapiti e idempotenza; la suite locale passa con 231 test Python. Non cambia lo schema dati.
- Collegamenti: `app.py`, `templates/admin.html`, `tests/test_app.py`, `SITE_MAP_AND_FLOWS.md`, `ROADMAP.md`, D-073, D-080, D-088.

## D-091 — Navigazione e invio dei moduli hanno limiti distinti

- Data: 2026-08-27.
- Stato: approvata, implementata e verificata localmente; verifica post-deploy ancora richiesta.
- Decisione: sostituire i limiti predefiniti per endpoint con un limite applicativo realmente aggregato per IP di `1000 per hour` e `10000 per day`, escludendo asset statici e `/healthz`. Applicare i limiti specifici delle route miste soltanto ai POST; mantenere `30 per minute` sul GET dell’API orari call sonno. I POST malformati o non validi continuano a contare come tentativi.
- Motivo: aperture, refresh e ritorni a una pagina non sono invii e non devono esaurire la soglia del modulo. `default_limits` separa i contatori per endpoint e non realizza il freno generale descritto; `application_limits` aggrega invece il traffico dinamico tra endpoint, mentre i limiti POST proteggono le operazioni sensibili.
- Conseguenze: un superamento produce una risposta `429` italiana con `Retry-After`; il log conserva endpoint, metodo e soglia senza IP o dati personali. I test verificano configurazione, tutti i decoratori, separazione GET/POST, aggregazione tra endpoint, esclusione degli statici e risposta HTML/JSON. La suite locale passa con 236 test Python. Lo storage resta `memory://` perché il servizio usa un solo worker; più worker o istanze richiederanno uno storage condiviso. Non cambia lo schema dati.
- Collegamenti: `app.py`, `tests/test_app.py`, `OPERATIONS.md`, D-073, D-074.

## D-092 — “Pazienti” è l’anagrafica modificabile dell’admin

- Data: 2026-08-28.
- Stato: approvata, implementata e verificata localmente a 1440×900 e 390×844 px; deploy ancora richiesto.
- Decisione: sostituire la sezione admin `Persone` con `Pazienti` e renderla un’anagrafica operativa: elenco ricercabile, creazione di una scheda anche con recapiti ancora mancanti, modifica di nome, telefono, email, codice fiscale, dati del bambino e note, controllo dei possibili duplicati e accesso allo storico delle pratiche collegate. Una prenotazione o call non collegata può generare esplicitamente una nuova scheda paziente; la scelta di un paziente durante la creazione manuale di un appuntamento salva anche il collegamento.
- Motivo: la ricerca trasversale precedente restituiva pratiche, mentre la rubrica era nascosta negli strumenti dei corsi e non offriva una scheda modificabile. Correggere un recapito richiedeva quindi di intervenire sulla singola pratica senza una fonte anagrafica riconoscibile.
- Conseguenze: la classe e la tabella tecnica `PersonaCorso` restano invariate per evitare una migrazione puramente nominale; la revisione `f4c8a2d7e901` rende però facoltativa la colonna `telefono`, così un recapito può essere aggiunto in seguito. Il codice fiscale continua a impedire duplicati esatti; telefono ed email segnalano possibili duplicati ma non uniscono automaticamente le anagrafiche. Le modifiche aggiornano la scheda paziente e sono registrate indicando soltanto i campi toccati, senza copiare i valori nell’audit. Appuntamenti, call e iscrizioni già registrati mantengono i recapiti originali come fotografia storica. Il collaudo sintetico ha verificato elenco, scheda, campi e target di azione senza overflow a 1440×900 e 390×844 px; la suite passa con 240 test Python e 35 test JavaScript. Questa decisione sostituisce D-073 soltanto nel nome e nel comportamento della sezione `Persone`.
- Collegamenti: `app.py`, `migrations/versions/f4c8a2d7e901_telefono_paziente_opzionale.py`, `templates/admin.html`, `templates/admin_paziente.html`, `templates/admin_dettaglio.html`, `static/css/admin.css`, `static/js/admin-azioni.js`, `README.md`, `OPERATIONS.md`, `ROADMAP.md`, `tests/test_app.py`, `tests/test_migrations.py`, D-073.

## D-093 — Lista d’attesa telefonica e salvataggio corso indipendente dalle email

- Data: 2026-08-28.
- Stato: approvata, implementata e verificata localmente; collaudo reale del flusso corsi ancora richiesto.
- Decisione: non inviare email alle persone che si trovano negli stati `Lista attesa` o `Invitato`. Quando si libera capienza, mantenere la prima persona nello stato corrente e creare un’attività amministrativa per contattarla telefonicamente. Nella modifica di un’edizione, salvare sempre titolo, data, ora, luogo e gli altri campi validi; la selezione `Invia l’aggiornamento` controlla soltanto le email ai destinatari ammessi.
- Motivo: la lista d’attesa viene gestita direttamente al telefono e non deve ricevere inviti, annullamenti o spostamenti automatici. La mancata selezione dei destinatari non è un errore di validazione del corso e non deve annullare una modifica organizzativa già richiesta dall’admin.
- Conseguenze: gli inviti pubblici già emessi prima di questa decisione restano validi fino alla loro scadenza, ma il sistema non ne genera di nuovi. Le persone in attesa sono escluse anche dall’anteprima destinatari e dagli aggiornamenti dell’edizione; il passaggio esplicito a `Confermato` invia la normale conferma. Database e Calendar vengono aggiornati prima e indipendentemente dalle comunicazioni. Questa decisione sostituisce D-072 limitatamente all’invito automatico di 24 ore. Non cambia lo schema dati.
- Collegamenti: `app.py`, `templates/admin_dettaglio.html`, `tests/test_app.py`, `SITE_MAP_AND_FLOWS.md`, `OPERATIONS.md`, `ROADMAP.md`, D-072, D-088, D-090.

## D-094 — I font del brand sono serviti dal sito

- Data: 2026-08-28.
- Stato: approvata, implementata e verificata localmente a 1440×900 e 390×844 px.
- Decisione: distribuire Atkinson Hyperlegible 400/700 e Bricolage Grotesque 500/600/700/800 come file WOFF2 locali, caricati da un modulo `fonts.css` condiviso dal sito pubblico e dal login admin. Conservare nel repository origine, revisione e licenza OFL delle due famiglie.
- Motivo: il rendering tipografico non deve dipendere da richieste a Google Fonts; il self-hosting riduce le dipendenze esterne e mantiene sotto il controllo del sito i file effettivamente utilizzati.
- Conseguenze: famiglie e pesi approvati non cambiano. `base.html` e `login.html` precaricano i due file usati nel primo rendering; la Content Security Policy limita font e fogli di stile del brand a `'self'` e non ammette più `fonts.googleapis.com` o `fonts.gstatic.com`. Il controllo browser ha verificato famiglie calcolate, caricamento completato, assenza di overflow ed errori console su homepage e login; la suite locale passa con 243 test. Aggiornamenti futuri dei font richiedono una revisione esplicita dei file, delle licenze e della provenienza registrata.
- Collegamenti: `BRAND_SYSTEM.md`, `static/css/fonts.css`, `static/fonts/README.md`, `templates/base.html`, `templates/login.html`, `app.py`, `tests/test_app.py`.

## D-095 — La conferma genera e collega la scheda paziente

- Data: 2026-08-28.
- Stato: approvata, implementata e verificata localmente.
- Decisione: creare e collegare automaticamente la scheda paziente nello stesso salvataggio che porta a `Confermato` una richiesta di appuntamento o un’iscrizione corso. Le richieste corso pubbliche, i ricontatti e le iscrizioni al percorso nascita restano senza anagrafica finché non vengono confermati. Per i corsi il codice fiscale riusa una scheda esistente; per gli appuntamenti una pratica non collegata genera una nuova scheda.
- Motivo: l’anagrafica deve rappresentare persone con un appuntamento o un posto effettivamente confermato, senza richiedere un secondo comando amministrativo e senza riempirsi di richieste ancora da valutare.
- Conseguenze: nome, telefono, email, codice fiscale e dati del bambino disponibili nella richiesta vengono riportati nella scheda; note e dati specifici della pratica restano nello storico originario. Telefono ed email non uniscono automaticamente due pazienti e continuano soltanto a segnalare possibili duplicati. Stato, anagrafica e collegamento vengono salvati prima di email e Calendar, quindi un guasto secondario non perde il dato. I test coprono appuntamenti, corsi, percorso nascita, riuso per codice fiscale, corrispondenze deboli, validazione e guasti secondari; la suite locale passa con 245 test. Non cambia lo schema del database. Questa decisione sostituisce D-092 limitatamente alla creazione manuale della scheda per un appuntamento che viene confermato e precisa il momento di creazione delle anagrafiche corso.
- Collegamenti: `SITE_MAP_AND_FLOWS.md`, `ROADMAP.md`, `app.py`, `tests/test_app.py`, D-073, D-084, D-088, D-092.

## D-096 — La lista d’attesa registra subito il paziente

- Data: 2026-08-28.
- Stato: approvata, implementata e verificata localmente.
- Decisione: quando una richiesta corso entra in `Lista attesa`, creare e collegare immediatamente la scheda paziente del richiedente principale. Applicare la stessa regola sia all’invio pubblico su un’edizione piena sia a un passaggio amministrativo negli stati di lista d’attesa. Lo stato dell’iscrizione, la capienza e le comunicazioni restano invariati: l’anagrafica non equivale alla conferma del posto.
- Motivo: l’elenco `Pazienti` deve includere anche le persone che attendono un posto, così lo studio può riconoscerle e gestirne lo storico senza doverle confermare prima.
- Conseguenze: il codice fiscale esatto riusa e aggiorna una scheda esistente; telefono ed email non causano unione automatica. La persona in attesa resta nello stato `Lista attesa` o `Invitato`, non occupa capienza online e non riceve email automatica. Le richieste `Nuova`, i ricontatti senza edizione e le iscrizioni al percorso nascita continuano a creare l’anagrafica soltanto al passaggio a `Confermato`. Una pratica storica in lista d’attesa ancora priva di collegamento viene regolarizzata anche ripetendo lo stesso stato dall’admin. I test coprono creazione, riuso per codice fiscale, passaggio admin e regolarizzazione; la suite locale passa con 248 test. Non cambia lo schema del database. Questa decisione sostituisce D-095 limitatamente al momento di creazione dell’anagrafica per la lista d’attesa corso.
- Collegamenti: `SITE_MAP_AND_FLOWS.md`, `ROADMAP.md`, `app.py`, `tests/test_app.py`, D-088, D-093, D-095.

## D-097 — Il consenso privacy resta collegato alla pratica di origine

- Data: 2026-08-28.
- Stato: approvata, implementata e verificata localmente a 1440×900 e 390×844 px.
- Decisione: mostrare nella scheda paziente uno storico dei consensi privacy separato per pratica, con stato `Accettata` o `Non registrata`, data dell’accettazione e collegamento all’appuntamento, iscrizione corso o call di origine. Conservare il consenso della richiesta pubblica di appuntamento, che prima veniva validato ma non persistito. Negli inserimenti amministrativi registrare l’accettazione soltanto quando l’operatore seleziona esplicitamente il relativo controllo.
- Motivo: un unico flag nell’anagrafica perderebbe l’origine e verrebbe sovrascritto da pratiche successive; la tracciabilità deve invece indicare per quale richiesta è stata presentata e accettata l’informativa.
- Conseguenze: la revisione Alembic `a6c9e1f4b802` aggiunge `appuntamento.consenso_privacy` e la tabella `consenso_privacy_paziente`, univoca per pratica. Iscrizioni corso e call già collegate vengono riportate nella nuova tabella usando il consenso e la data già presenti. Per gli appuntamenti storici la migrazione usa prudentemente `Non registrata`, perché il database precedente non conservava l’evidenza del checkbox; non attribuisce quindi consensi retroattivi. La suite locale passa con 249 test; il controllo browser non rileva overflow o errori console e conferma target touch da 44 px. Questa tracciabilità tecnica non sostituisce la verifica professionale ancora aperta su informative, basi giuridiche e conservazione.
- Collegamenti: `SITE_MAP_AND_FLOWS.md`, `OPERATIONS.md`, `ROADMAP.md`, `app.py`, `templates/admin.html`, `templates/admin_paziente.html`, `static/css/admin.css`, `migrations/versions/a6c9e1f4b802_traccia_consensi_privacy_paziente.py`, `tests/test_app.py`, `tests/test_migrations.py`, D-092, D-095, D-096.

## D-098 — Corsi attivi e archivio corsi sono viste separate

- Data: 2026-08-29.
- Stato: approvata, implementata e verificata localmente a 1440×900 e 390×844 px.
- Decisione: mostrare nella sezione admin `Corsi` soltanto le edizioni non annullate con data uguale o successiva alla data locale corrente. Raccogliere in una sezione distinta `Archivio corsi` tutte le edizioni con data passata oppure annullate, comprese quelle archiviate manualmente.
- Motivo: le edizioni da gestire non devono essere mescolate allo storico; l’operatore deve distinguere subito le date ancora operative dai corsi conclusi o annullati.
- Conseguenze: panoramica, gestione, inserimento manuale e destinazioni per spostamento o unione usano soltanto corsi attivi. L’archivio conserva accesso alla scheda, agli iscritti e alle esportazioni senza modificare lo stato dei corsi passati. La classificazione cambia automaticamente al cambio di data e non richiede una migrazione del database. Il controllo responsive ha verificato pannelli, titoli, contenuti, target da 44 px, scorrimento interno delle tabelle e assenza di overflow globale o errori console; la suite passa con 250 test Python e 36 test JavaScript.
- Collegamenti: `app.py`, `templates/admin.html`, `static/js/admin-azioni.js`, `ROADMAP.md`, `tests/test_app.py`, `tests/js/admin-azioni.test.js`, D-073, D-089, D-090.

## D-099 — Le richieste corso confermate restano nel riepilogo dell’edizione

- Data: 2026-08-29.
- Stato: approvata, implementata e verificata localmente a 1440×900 e 390×844 px.
- Decisione: usare la lista generale di `/admin#admin-corsi` come coda operativa, mostrando soltanto richieste `Nuova`, `Contattato`, `Lista attesa`, `Invitato` e ricontatti non annullati indipendentemente dallo stato. Le iscrizioni `Confermato` collegate a un’edizione, le richieste annullate e le pratiche archiviate non compaiono nella coda; quando l’edizione passa in `Archivio corsi`, il suo riepilogo mostra separatamente richieste e posti confermati e la scheda dell’edizione conserva l’elenco completo. Rendere filtro, metrica e inserimento manuale `Open day` disponibili soltanto per `Corso di accompagnamento alla nascita`.
- Motivo: una conferma già assegnata a un’edizione non è più una richiesta da lavorare e non deve duplicarsi nella coda generale. L’open day è un passaggio specifico del percorso nascita e non rappresenta BLSD, disostruzione o laboratori per l’infanzia.
- Conseguenze: conteggi generali e per tipologia riflettono soltanto la coda operativa; i ricontatti restano visibili anche se una pratica storica è stata marcata `Confermato`, purché non annullata. Parametri URL incoerenti per `Open day` vengono ignorati e il server rifiuta inserimenti manuali open day su altre tipologie prima di creare una persona o una pratica. Il controllo responsive ha verificato assenza di overflow globale, tabella archivio scorrevole, target da 44 px, filtro nascita condizionale e nessun errore console; la suite passa con 253 test Python e 37 test JavaScript. Non cambia lo schema del database.
- Collegamenti: `app.py`, `templates/admin.html`, `static/js/admin-azioni.js`, `ROADMAP.md`, `tests/test_app.py`, `tests/js/admin-azioni.test.js`, D-088, D-089, D-093, D-098.

## D-100 — L’annullamento di un’edizione avvisa sempre i partecipanti confermati

- Data: 2026-08-29.
- Stato: approvata, implementata e verificata localmente.
- Decisione: applicare lo stesso flusso di annullamento sia quando l’admin seleziona lo stato `Annullato` nel modulo di modifica del corso sia quando usa il comando `Archivia`. Salvare prima il nuovo stato, eliminare l’evento Calendar e inviare automaticamente l’avviso ai soli partecipanti `Confermato` e non archiviati, senza dipendere dalla checkbox degli aggiornamenti ordinari.
- Motivo: entrambe le azioni spostano l’edizione nell’archivio e comunicano la stessa cancellazione; non è accettabile che la scelta del controllo usato determini se i partecipanti ricevono o meno l’avviso.
- Conseguenze: le persone in `Nuova`, `Contattato`, `Lista attesa`, `Invitato` o con pratica archiviata non ricevono la mail di annullamento dell’edizione. Un indirizzo mancante o un errore SMTP viene riportato all’admin e registrato senza ripristinare il corso. Il primo salvataggio di un corso già `Annullato` ma privo del timestamp storico completa il flusso e invia gli avvisi mancanti; i salvataggi successivi non reinviano l’avviso e non ricreano l’evento Calendar. Se manca il collegamento locale, l’evento viene cercato tramite le proprietà private della pratica prima della cancellazione; zero corrispondenze equivale a evento assente, mentre una ricerca ambigua o fallita resta un errore visibile. Riportare esplicitamente l’edizione a uno stato attivo rimuove il timestamp, consentendo un eventuale nuovo ciclo. La suite passa con 256 test Python e 37 test JavaScript. Non cambia lo schema del database.
- Collegamenti: `app.py`, `templates/admin_dettaglio.html`, `SITE_MAP_AND_FLOWS.md`, `OPERATIONS.md`, `ROADMAP.md`, `tests/test_app.py`, D-084, D-093, D-098, D-099.

## D-101 — I preload dei font seguono il peso usato nel primo rendering

- Data: 2026-08-29.
- Stato: approvata, implementata e verificata localmente.
- Decisione: precaricare nel login admin Atkinson Hyperlegible 400 e Bricolage Grotesque 700, che corrispondono rispettivamente al testo e al titolo visibili. Conservare sulla pagina pubblica il preload di Bricolage Grotesque 800, effettivamente usato nel primo rendering del sito.
- Motivo: il login precaricava il file ExtraBold 800 ma applicava al titolo il peso 700, provocando il warning del browser per una risorsa precaricata e non utilizzata entro pochi secondi.
- Conseguenze: font, file distribuiti, palette e resa grafica non cambiano; viene corretto soltanto il suggerimento di caricamento anticipato. I test verificano separatamente i preload della homepage e del login.
- Collegamenti: `templates/base.html`, `templates/login.html`, `static/css/fonts.css`, `tests/test_app.py`, D-094.

## D-102 — La privacy policy usa l’informativa estesa aggiornata

- Data: 2026-08-29.
- Stato: approvata dal committente e implementata localmente; resta necessaria la coerenza operativa dei consensi e dei tempi di cancellazione.
- Decisione: sostituire la sintesi pubblicata su `/privacy` con il testo integrale fornito il 29 agosto 2026, articolato in venti sezioni ai sensi degli artt. 13 e 14 GDPR. Conservare integralmente titolare e recapiti, categorie di dati, finalità e basi giuridiche, partner e minori, immagini, marketing, WhatsApp, PayPal, Calendar/ArzaMed, professionisti, destinatari, trasferimenti, conservazione, cookie, diritti e reclamo.
- Motivo: la pagina precedente era incompleta, riportava una base giuridica generica non coerente per l’erogazione sanitaria, citava ancora Google Fonts come servizio esterno e applicava indistintamente 24 mesi a trattamenti con termini ora differenziati.
- Conseguenze: la pagina chiarisce che il trattamento sanitario necessario si fonda sull’art. 9, par. 2, lett. h) GDPR, mentre consenso esplicito e revoca restano collegati alle finalità per cui sono richiesti. La resa HTML mantiene un solo `h1`, usa sottosezioni leggibili e rende cliccabili email, telefono e Garante. La pubblicazione del testo non implementa automaticamente cancellazioni periodiche, doppio consenso genitoriale per immagini di minori o nuovi strumenti promozionali e di pagamento; questi aspetti richiedono verifica operativa separata. Non cambia lo schema del database.
- Collegamenti: `templates/privacy.html`, `static/css/internal-pages.css`, `CONTENT_AND_ASSETS.md`, `tests/test_app.py`, D-097.

## D-103 — Moduli, autorizzazioni e conservazione seguono la nuova informativa

- Data: 2026-08-29.
- Stato: approvata dal committente, implementata e verificata localmente; resta necessaria la validazione professionale dell’informativa e delle procedure.
- Decisione: trattare le checkbox obbligatorie dei moduli ordinari come presa visione dell’informativa, senza presentarle come consenso generale al trattamento. Mantenere separati e obbligatori i consensi espliciti necessari per i dati della gravidanza e le dichiarazioni sanitarie richieste ai fini della sicurezza. Raccogliere le autorizzazioni facoltative a fotografie e riprese soltanto nella scheda amministrativa dell’iscrizione, per singola persona, finalità e canale, registrando per i minori entrambi gli esercenti la responsabilità genitoriale oppure la responsabilità esclusiva. Registrare revoche e consegna in presenza dell’informativa al partner o secondo partecipante. Applicare quotidianamente i termini di conservazione dichiarati mediante cancellazione o anonimizzazione dei dati identificativi scaduti.
- Motivo: un consenso privacy indistinto non descrive correttamente trattamenti fondati su contratto, obbligo o finalità sanitaria; immagini, dati particolari e comunicazioni facoltative richiedono evidenze distinte. L’informativa deve inoltre corrispondere al comportamento effettivo del gestionale, compresa la gestione delle revoche e dei tempi di conservazione.
- Conseguenze: la revisione Alembic `b7d2e4f6a810` aggiunge la tracciabilità del consenso ai dati della gravidanza, della consegna dell’informativa ai terzi, delle autorizzazioni immagini e dell’avvenuta anonimizzazione. I moduli pubblici non raccolgono più un’autorizzazione immagini generica; la relativa scheda amministrativa consente registrazione granulare e revoca. Le richieste di revoca indicate nell’informativa possono essere inviate a `info@scstudioinfermieristico.it`. Il job giornaliero applica 6 mesi alle richieste non seguite da rapporto, 12 mesi a corsi e consulenze educative concluse e 24 mesi ai dati organizzativi di appuntamenti conclusi, preservando i riepiloghi anonimi e le evidenze ancora necessarie. Upgrade completo e `flask db check` sono riusciti su un database SQLite vuoto; la suite passa con 260 test Python e 37 test JavaScript. Informativa, modulo open day e scheda amministrativa popolata sono stati verificati a 1440×900 e 390×844 px senza overflow o errori console, con aree checkbox e azioni mobile da almeno 44 px. L’implementazione tecnica non costituisce parere legale e non chiude il gate di validazione professionale.
- Collegamenti: `app.py`, `templates/privacy.html`, `templates/iscrizione_corso.html`, `templates/iscrizione_accompagnamento_privata.html`, `templates/admin_dettaglio.html`, `OPERATIONS.md`, `SITE_MAP_AND_FLOWS.md`, `ROADMAP.md`, `migrations/versions/b7d2e4f6a810_consensi_immagini_e_conservazione.py`, `tests/test_app.py`, `tests/test_migrations.py`, D-097, D-102.

## D-104 — Le iscrizioni ai corsi richiedono l’accettazione delle condizioni

- Data: 2026-08-30.
- Stato: approvata dal committente e implementata localmente; deploy ancora richiesto.
- Decisione: pubblicare su `/condizioni-iscrizione-corsi` il testo integrale fornito il 30 agosto 2026 e richiedere la checkbox `Dichiaro di aver letto e accettato le Condizioni di iscrizione ai corsi.` in tutti i moduli che inviano una richiesta di iscrizione a un corso: BLSD, disostruzione pediatrica, open day, laboratori e percorso nascita privato. La raccolta di interesse e i flussi del percorso sonno e della call sonno restano esclusi. Verificare l’accettazione anche lato server e registrare nella pratica la versione e l’istante dell’accettazione.
- Motivo: la persona deve poter consultare prima dell’invio le regole su conferma del posto, pagamento in presenza, rinuncia, mancata presentazione, spostamenti e variazioni del corso; il solo attributo HTML `required` non impedirebbe invii costruiti senza browser.
- Conseguenze: il link si apre in una nuova scheda per non perdere i dati già compilati. Le pratiche storiche e gli inserimenti amministrativi senza evidenza restano riconoscibili come accettazione non registrata. Non cambia lo schema del database: versione e istante sono conservati nei dati strutturati già associati all’iscrizione. L’implementazione tecnica non costituisce parere legale e non sostituisce la validazione professionale del testo.
- Collegamenti: `app.py`, `templates/condizioni_iscrizione_corsi.html`, `templates/_condizioni_iscrizione_corsi_checkbox.html`, `templates/iscrizione_corso.html`, `templates/iscrizione_accompagnamento_privata.html`, `templates/admin_dettaglio.html`, `SITE_MAP_AND_FLOWS.md`, `CONTENT_AND_ASSETS.md`, `tests/test_app.py`, D-088, D-102, D-103.

## D-105 — Il percorso sonno usa una proposta privata e condizioni versionate

- Data: 2026-08-31.
- Stato: approvata dal committente, implementata e verificata localmente; validazione professionale, configurazione dei pagamenti reali e deploy ancora richiesti. Sostituisce prezzi, rate interne e criteri di rimborso di D-033 e D-034; integra il flusso questionario di D-020.
- Decisione: pubblicare le condizioni della consulenza sonno versione `2026-08-31` e applicare i prezzi 75 € per la Consulenza mirata, 200 € per il Percorso sonno personalizzato e 320 € per il Percorso sonno con affiancamento. Dopo la call Selene invia una proposta privata valida sette giorni, revocabile, rigenerabile e reinviabile: per il percorso la famiglia sceglie tra la versione senza o con WhatsApp. Prima del pagamento vengono registrate l’accettazione obbligatoria delle condizioni e una richiesta separata e facoltativa di avvio prima dei 14 giorni. Il questionario viene inviato in entrambi i casi subito dopo la conferma manuale del pagamento; senza avvio anticipato, analisi e lavoro professionale attendono 14 giorni. Il pagamento è integrale; l’eventuale “Paga in 3 rate” è esterno e dipende da PayPal.
- Motivo: formula, prezzo, condizioni applicabili e scelta sul recesso devono essere dimostrabili prima del passaggio al gestore di pagamento. I link PayPal non sono necessari per costruire e collaudare il flusso e possono essere aggiunti successivamente tramite configurazione, senza modificare codice o contratto.
- Conseguenze: la revisione Alembic `c9e1f4a7b260` aggiunge proposta, pagamento, accettazioni, fase del percorso e attivazione WhatsApp alla call sonno. L’admin riconcilia manualmente PayPal o bonifico, quindi invia riepilogo, condizioni PDF e questionario. Il rimborso base del percorso è 200 €, 150 €, 100 €, 50 € o zero secondo la fase; al percorso con affiancamento si sommano 120 €, 90 €, 60 €, 30 € o zero secondo l’attivazione e i giorni WhatsApp. La terza call deve svolgersi entro 75 giorni dall’invio del questionario compilato. I valori reali PayPal e i dati bancari restano fuori dal repository. Upgrade su database sintetico, 278 test Python, 37 test JavaScript, controllo visuale desktop/mobile e verifica dei tre PDF sono riusciti. L’implementazione tecnica non costituisce parere legale.
- Collegamenti: `sleep_terms.py`, `app.py`, `config.py`, `templates/condizioni_consulenza_sonno.html`, `templates/offerta_sonno.html`, `templates/admin_dettaglio.html`, `migrations/versions/c9e1f4a7b260_offerta_e_pagamento_sonno.py`, `SITE_MAP_AND_FLOWS.md`, `PROJECT_BRIEF.md`, `CONTENT_AND_ASSETS.md`, `OPERATIONS.md`, `ROADMAP.md`, `tests/test_app.py`, `tests/test_migrations.py`, D-020, D-033, D-034, D-102, D-103.

## D-106 — Il flusso sonno non applica limiti anagrafici e rende esplicita la scelta di pagamento

- Data: 2026-08-31.
- Stato: approvata dal committente e implementata localmente; deploy e configurazione dei pagamenti reali ancora richiesti. Sostituisce D-004, D-035 e le parti anagrafiche di D-019, D-033 e D-069; integra D-105.
- Decisione: rimuovere dalle pagine e dalla richiesta iniziale della consulenza i riferimenti a fasce d’età e non usare l’età come criterio di ammissione. Rendere facoltativo l’obiettivo della call. Nella proposta privata descrivere l’azione come scelta della modalità di pagamento; dopo la scelta del bonifico mostrare soltanto intestatario, IBAN e causale composta da formula e cognome del prenotante, lasciando un comando esplicito per modificare la scelta. Alla compilazione del questionario salvare il dato e una nuova attività admin prima dell’invio dell’avviso email, indipendentemente dalla richiesta di avvio prima dei 14 giorni. Rendere disponibile `Leggi questionario` anche nella scheda della call e non mostrare un rimborso corrente calcolato automaticamente. Le tre pagine legali caricano il documento completo senza rivelazioni progressive. Nel ricontatto BLSD non richiedere la conferma finale di iscrizione né una dichiarazione sulle prove pratiche separata dalla dichiarazione sanitaria esplicita.
- Motivo: la richiesta iniziale deve restare accessibile senza una soglia anagrafica; la selezione del pagamento non equivale alla conferma dell’accredito; un questionario compilato richiede sempre un’azione visibile dello Studio, mentre il calcolo contestuale del rimborso non è utile nella scheda operativa. Nel ricontatto corso vanno raccolte soltanto le dichiarazioni pertinenti a quella fase.
- Conseguenze: il modulo pubblico continua a chiedere l’età in mesi, senza massimo anagrafico, e il questionario successivo al pagamento conserva data di nascita ed età corretta; nessuno di questi dati viene usato per escludere una richiesta. La regola dei 14 giorni resta invariata. I rimborsi contrattuali restano nelle condizioni e nelle regole interne, ma non sono mostrati come valore automatico nella scheda. Il flusso di iscrizione BLSD con una data aperta conserva le conferme previste; la riduzione delle checkbox riguarda il solo ricontatto senza edizione.
- Collegamenti: `app.py`, `templates/prenota_call_sonno.html`, `templates/offerta_sonno.html`, `templates/admin_dettaglio.html`, `templates/iscrizione_corso.html`, `templates/base.html`, `migrations/versions/2f6a8c1d4e90_rende_facoltativa_eta_call_sonno.py`, `SITE_MAP_AND_FLOWS.md`, `PROJECT_BRIEF.md`, `CONTENT_AND_ASSETS.md`, D-004, D-019, D-033, D-035, D-069, D-105.

## D-116 — La nuova area admin Pazienti diventa il terzo P0 prima del go-live

- Data: 2026-09-09.
- Stato: approvata dal committente; implementazione e collaudo da completare.
- Decisione: considerare chiusi il P0 relativo alla cache browser dell'area admin dopo il logout e il P0 relativo alla validazione professionale e legale delle policy. Promuovere l'inserimento della nuova area admin `Pazienti 2.0` a terzo P0 corrente, da completare prima del controllo finale pre-lancio e dell'apertura del dominio pubblico.
- Motivo: il committente ha validato i primi due gate e ha scelto di includere la nuova area amministrativa nel perimetro necessario al lancio, superando il precedente posizionamento post-lancio della proposta del 31 agosto 2026.
- Conseguenze: il P0 comprende almeno schema additivo, migrazione controllata delle identità, collegamento verificato delle pratiche e UI/cutover amministrativo sicuro; il cleanup distruttivo del legacy resta escluso dal gate iniziale. Le specifiche tecniche e le patch già revisionate restano candidate finché non sono integrate e collaudate nel checkout reale. Le proposte D-107–D-115 archiviate in `docs/proposte/` non diventano automaticamente decisioni approvate. Per il primo collaudo sul database Render confermato vuoto non è richiesta una copia dei dati inesistenti: vanno invece verificati assenza di dati, revisione Alembic e rollback tecnico. Prima del primo dato reale restano obbligatori PITR e backup cifrato. Restano inoltre obbligatori dry-run, test SQLite e PostgreSQL, protezione server-side, CSRF, header `no-store`, audit minimizzato e collaudo desktop/mobile prima del go-live.
- Collegamenti: `ROADMAP.md`, `proposte/ROADMAP_PROPOSTA_2026-08-31.md`, `proposte/DECISIONS_PROPOSTA_2026-08-31.md`, D-092, D-095, D-096, D-097, D-106.

## D-117 — Il lancio usa direttamente Pazienti 2.0 come unica anagrafica attiva

- Data: 2026-09-09.
- Stato: approvata dal committente e implementata localmente; deploy privato e collaudo Render ancora richiesti.
- Decisione: dal lancio ogni nuova anagrafica e ogni nuovo collegamento tra paziente e pratica devono essere scritti esclusivamente in `Persona`, `RecapitoPersona` e nelle FK Pazienti 2.0. Non introdurre dual-write verso `PersonaCorso` o `CollegamentoPersona`. Le strutture legacy restano temporaneamente nello schema, in sola compatibilità per eventuali record precedenti, e saranno rimosse soltanto con PAZ-A5 dopo stabilizzazione e approvazione separata.
- Motivo: il database destinato al primo collaudo non contiene pratiche o anagrafiche reali da mantenere sincronizzate. Scrivere contemporaneamente nel modello vecchio e in quello nuovo aggiungerebbe due fonti di verità, casi di divergenza e lavoro di riconciliazione senza offrire un vantaggio concreto in questo contesto.
- Conseguenze: PAZ-A3 non deve inventare migrazioni su record inesistenti; prima del deploy deve verificare e registrare conteggi nulli e revisione Alembic, quindi concludersi come no-op. PAZ-A4 deve spostare elenco, scheda, creazione, modifica, ricerca, collegamento delle pratiche, storico e consensi dell'admin sul modello v2; appuntamenti, call sonno e iscrizioni corso conservano i propri dati storici e usano le FK v2. I dati legacy non vanno cancellati automaticamente e il rollback applicativo mantiene intatte le tabelle precedenti, ma non prevede di ricostruire automaticamente nel legacy i dati nati dopo il cutover.
- Collegamenti: `PAZIENTI_2_0_IMPLEMENTATION.md`, `ROADMAP.md`, `OPERATIONS.md`, D-092, D-097, D-116.

## D-118 — Pazienti 2.0 precede il completamento degli altri P0 aperti

- Data: 2026-09-10.
- Stato: approvata dal committente; esecuzione in corso.
- Decisione: concentrare il lavoro corrente sulla preparazione di `Pazienti 2.0` al deploy privato su Render. Prima del deploy vanno chiusi i rilievi bloccanti dell'implementazione e va eseguito un preflight che confermi schema atteso, revisione Alembic e assenza di pratiche o anagrafiche nel database dichiarato vuoto. Il completamento operativo degli altri P0 aperti riprende dopo il deploy e lo smoke test mirato di `Pazienti 2.0` su Render.
- Motivo: la nuova anagrafica è il cambiamento strutturale che condiziona il successivo collaudo complessivo dell'area amministrativa. Completare prima il suo ciclo implementazione, deploy privato e verifica evita di ripetere pagamenti, pulizia dati e controllo finale su una versione destinata a essere immediatamente sostituita.
- Conseguenze: durante questa fase il P0 `Pazienti 2.0` è l'unico P0 aperto in lavorazione. Configurazione dei pagamenti reali, pulizia conclusiva dei dati sintetici, verifica tecnica complessiva, protezione dati e rollback del go-live e decisione GO/NO-GO restano aperti e obbligatori, ma sono pianificati dopo il deploy di `Pazienti 2.0`. Il rinvio operativo non autorizza `APP_ENV=production`, dominio, DNS, indicizzazione, inserimento di dati reali o apertura pubblica. Il preflight e il rollback tecnico strettamente necessari al deploy di `Pazienti 2.0` restano parte del relativo P0 e non vengono rinviati.
- Collegamenti: `ROADMAP.md`, `PAZIENTI_2_0_IMPLEMENTATION.md`, `OPERATIONS.md`, D-071, D-116, D-117.

## D-119 — La preview Admin 2.0 definisce la struttura dell’intera area amministrativa

- Data: 2026-09-10.
- Stato: approvata dal committente; implementazione e collaudo in corso.
- Decisione: adottare per tutta l’area amministrativa la sidebar, la topbar, la gerarchia delle sezioni e la struttura responsive della preview `studio-infermieristico-admin-2.0-automazioni-preview`, non soltanto per l’elenco e la scheda dei pazienti. La preview è il riferimento funzionale e visivo da integrare con le route e i dati reali del repository; non è codice da copiare alla cieca e non autorizza azioni prive di persistenza o controlli server-side.
- Motivo: il commit `b8fadb0` completa la fondazione dati e i rinforzi del cutover Pazienti 2.0, ma conserva quasi interamente la precedente interfaccia admin. Considerarlo la Pazienti 2.0 finale non corrisponde al risultato atteso dal committente, che comprendeva la nuova esperienza amministrativa mostrata nella preview completa.
- Conseguenze: il P0 #3 resta aperto e il deploy privato viene preceduto dall’integrazione della nuova shell su dashboard, pratiche, corsi, aziende, pazienti, attività, errori, impostazioni e archivi. Elenco e scheda paziente devono usare dati reali per metriche, ricerca, filtri, stato, cronologia e consensi. Le sezioni della preview prive di un dominio implementato, come cartella infermieristica, note generali e archivio documenti, devono essere indicate come future e non offrire comandi simulati. I flussi esistenti, CSRF, autenticazione, audit, Calendar, email e header `no-store` non cambiano implicitamente. Il criterio di uscita richiede suite automatica, controllo desktop/mobile, tastiera, focus, assenza di overflow e smoke test dopo il deploy.
- Collegamenti: `ROADMAP.md`, `PAZIENTI_2_0_IMPLEMENTATION.md`, `templates/admin_layout.html`, `templates/admin.html`, `templates/admin_paziente.html`, `static/css/admin.css`, D-116, D-117, D-118.

## D-120 — Le anagrafiche archiviate restano consultabili ma non modificabili

- Data: 2026-09-10.
- Stato: approvata e verificata localmente.
- Decisione: consentire dall’elenco Pazienti l’apertura delle anagrafiche nello stato `archiviata` esclusivamente in sola lettura. Le route che collegano nuove pratiche o modificano l’anagrafica continuano ad accettare soltanto persone attive. Trattare inoltre la sidebar Admin 2.0 come navigazione tra sezioni, usando `aria-current="page"` sulla voce corrente invece della semantica dei tab; i tab restano riservati ai pannelli interni della scheda paziente.
- Motivo: lo storico deve poter essere consultato senza riattivare implicitamente un’anagrafica o permettere nuove scritture. La sidebar cambia destinazione o sezione amministrativa e non rappresenta un widget a schede secondo il modello di accessibilità ARIA.
- Conseguenze: l’elenco distingue `Apri scheda` da `Apri in sola lettura`; la scheda archiviata non mostra `Salva modifiche`, mentre una richiesta POST di modifica e il tentativo di collegarla a una nuova pratica restituiscono `404` o il rifiuto applicativo già previsto. La suite locale passa con 428 test Python, 6 skip PostgreSQL opt-in e 42 test JavaScript.
- Collegamenti: `app.py`, `templates/admin.html`, `templates/admin_layout.html`, `templates/admin_paziente.html`, `static/js/admin-azioni.js`, `tests/test_app.py`, `tests/js/admin-shell.test.js`, D-119.

## D-121 — L’agenda settimanale usa dettagli e azioni rapide contestuali

- Data: 2026-09-13.
- Stato: approvata dal committente, implementata e verificata localmente; commit `edd8004` pubblicato su `origin/main`, stato del deploy da riconciliare separatamente.
- Decisione: rendere più compatta la testata dell’agenda mantenendo visibili periodo corrente, selezione diretta del mese e azione `Oggi`. Nella griglia settimanale mostrare dopo un secondo di puntamento il dettaglio di appuntamenti ed eventi esterni e aprirlo immediatamente con focus, tastiera o tocco. Consentire da questo dettaglio la modifica rapida e l’annullamento degli appuntamenti locali, preservandone lo storico e senza inviare email; salvare prima lo stato locale e trattare l’allineamento Calendar come operazione secondaria. Consentire modifica ed eliminazione diretta soltanto per eventi Calendar/Arzamed a orario che non risultano collegati a pratiche del sito. Prima di una modifica confrontare lo snapshot mostrato nell’agenda con lo stato corrente locale o remoto e richiedere il ricaricamento in caso di divergenza.
- Motivo: l’agenda deve offrire le informazioni operative senza occupare spazio permanente, ma non deve perdere i controlli necessari per orientarsi nel periodo né introdurre scorciatoie che possano sovrascrivere modifiche concorrenti, eliminare lo storico locale o rendere Calendar una dipendenza bloccante per l’annullamento di una pratica.
- Conseguenze: le nuove route rapide restano protette da login e CSRF. Gli eventi collegati al database continuano a essere gestiti dalla rispettiva scheda; gli eventi esterni giornalieri non sono modificabili dalla griglia oraria. Le azioni rapide dichiarano esplicitamente che non inviano email, registrano audit minimizzato e invalidano la cache Calendar quando necessario. Il dettaglio e il dialog usano focus visibile, target di circa 44 px e campi specifici per il tipo di evento. La suite locale passa con 439 test Python, 6 skip PostgreSQL opt-in e 52 test JavaScript; il controllo visivo con dati sintetici è superato a circa 1440×900 e 390×844 senza overflow o errori console.
- Collegamenti: `app.py`, `templates/admin.html`, `static/css/admin.css`, `static/js/admin-azioni.js`, `tests/test_admin_week_agenda.py`, `tests/test_app.py`, `tests/js/admin-week-agenda.test.js`, `ROADMAP.md`, D-119.

## D-122 — Gli eventi Calendar entrano nello storico paziente soltanto dopo una decisione manuale

- Data: 2026-09-14.
- Stato: approvata dal committente, implementata e verificata localmente; migrazione e collaudo Render ancora richiesti.
- Decisione: estendere la ricerca amministrativa a Google Calendar nello stesso invio della ricerca locale, trasmettendo a Google il testo integrale inserito anche quando contiene telefono, email o codice fiscale e dichiarando questo comportamento vicino ai campi di ricerca. Nella scheda paziente, interrogare Calendar soltanto su comando esplicito e su tutto lo storico disponibile; nome e cognome generano esclusivamente possibili corrispondenze. Un evento entra nello storico del paziente solo dopo `Collega al paziente`, mentre `Non appartiene` viene memorizzato per non riproporlo. Conservare localmente soltanto ID tecnico dell’evento, paziente, decisione, amministratore e timestamp; titolo, data, orario e contenuti restano su Calendar. Mostrare in admin soltanto titolo, data e orario, mai la descrizione o le note Calendar.
- Motivo: lo storico Arzamed precedente al sito può essere utile nell’anagrafica, ma l’unicità di nome e cognome nel database locale non prova l’identità della persona descritta da un evento esterno. La conferma manuale e tracciata evita che un’omonimia diventi un’associazione sanitaria apparentemente certa. Il caricamento su richiesta mantiene inoltre Calendar una dipendenza secondaria rispetto alla scheda locale.
- Conseguenze: la tabella `calendar_patient_decision` conserva collegamenti e rifiuti senza copiare contenuti esterni; un evento può essere collegato a una sola persona, mentre le esclusioni restano specifiche per paziente. Le anagrafiche archiviate possono consultare lo storico ma non modificarlo. I risultati sono ordinati dal più recente e paginati; indisponibilità e letture parziali sono sempre dichiarate con un’azione di retry. Gli eventi riconoscibili come creati dal sito ma privi di collegamento locale non sono candidati paziente e generano una verifica operativa idempotente. L’anonimizzazione della persona elimina anche queste decisioni. Il downgrade della nuova revisione è consentito soltanto finché la tabella è vuota, per non cancellare decisioni già registrate. La trasmissione automatica del testo integrale a Google è una scelta esplicita del committente e richiede la relativa informativa sempre visibile nell’interfaccia. La suite completa passa con 453 test Python e 54 test JavaScript; i 7 test PostgreSQL opt-in passano inoltre su un cluster UTF-8 usa-e-getta. Il controllo visivo con dati sintetici a 1440×900 e 390×844 non rileva overflow; le nuove azioni hanno target da 44 px e la ricerca settimanale conserva visibili i limiti 07:00 e 22:00.
- Collegamenti: `app.py`, `templates/admin.html`, `templates/admin_paziente.html`, `static/css/admin.css`, `migrations/versions/e8b1c4d7a902_collegamenti_manuali_calendar_pazienti.py`, `SITE_MAP_AND_FLOWS.md`, `OPERATIONS.md`, `ROADMAP.md`, D-080, D-117, D-119, D-120, D-121.

## Modello per nuove decisioni

```markdown
## D-XXX — Titolo

- Data: AAAA-MM-GG.
- Stato: proposta | approvata | sostituita.
- Decisione:
- Motivo:
- Conseguenze:
- Collegamenti:
```

Una decisione sostituita non va cancellata: indicare quale nuova decisione la rimpiazza.

## D-123 — Pubblicare il dominio prima delle estensioni; PayPal sospeso

- Data: 2026-10-20.
- Stato: approvata dal committente; applicata e verificata localmente, verifica Render e GO ancora necessari. Sostituisce il checkpoint congiunto sito/campagna del 15 settembre e l'esclusività di lavorazione di D-118; integra D-105 e D-106 per le modalità di pagamento disponibili.
- Decisione: priorità alla pubblicazione su `https://scstudioinfermieristico.it` nel minor tempo possibile, completando sicurezza, integrità, configurazione e collaudi dei flussi già implementati. PayPal è accantonato fino a nuovo ordine: nessun lavoro di implementazione/configurazione o collaudo PayPal deve ritardare il dominio, e i link eventualmente configurati non attivano nuove scelte PayPal. Il sonno usa il bonifico con conferma manuale. Campagna, GA4/Meta, nuove testimonianze, redesign e ampliamenti del gestionale sono successivi alla stabilizzazione; i tracciamenti non attivati restano spenti.
- Motivo: concentrare il lavoro sul sito utilizzabile e sicuro, senza estendere il perimetro prima di ricevere richieste reali. La gerarchia commerciale e le policy approvate restano valide.
- Conseguenze: applicare e adattare localmente la patch PR #16, correggere preflight/migrazione e CSRF non ASCII, preservare dati e migrazioni e completare il solo Pazienti 2.0 già integrato. È ammesso preparare insieme le attività locali e le verifiche Render, senza attendere il deploy per risolvere bug autonomi. La presenza di record su schema A4 già applicato non richiede un nuovo backfill; il controllo vuoto precede soltanto il primo cutover legacy. PITR/backup/restore precedono il primo dato reale o interventi su dati da preservare. Commit, push, merge, deploy, cancellazioni, DNS e GO richiedono l'autorizzazione pertinente; la nuova priorità non li attesta già eseguiti. I documenti datati restano archivio e rimandano alla roadmap corrente.
- Collegamenti: `AGENTS.md`, `ROADMAP.md`, `PRE_GO_LIVE_CHECKLIST.md`, `ROADMAP_POST_PATCH_2026-10-20.md`, `PROJECT_BRIEF.md`, `SITE_MAP_AND_FLOWS.md`, `OPERATIONS.md`, `config.py`, `app.py`, PR #16.

## D-124 — Calendar reale intoccabile durante test e pulizia degli agenti

- Data: 2026-10-20.
- Stato: approvata dal committente.
- Decisione: gli agenti non devono creare, modificare, spostare o eliminare eventi Calendar reali. Le prove autonome usano database temporanei e integrazioni simulate; la pulizia richiesta su Render agisce esclusivamente sul database del sito, senza route o helper di annullamento che scrivano su Calendar.
- Motivo: preservare integralmente gli appuntamenti presenti sul calendario anche quando viene rimossa una pratica di test dal sito.
- Conseguenze: i test live di scrittura Calendar restano sospesi, non attestati come superati. La richiesta non autorizza cambiamenti alla configurazione live o al funzionamento dell'applicazione. Dopo inventario e conferma esplicita sono stati eliminati dal database otto appuntamenti test 2027, due corsi test e sei iscrizioni; nessuna modifica Calendar e nessun deploy. Altri appuntamenti, anagrafiche e storico restano preservati.
- Collegamenti: `AGENTS.md`, `ROADMAP.md`, `PRE_GO_LIVE_CHECKLIST.md`, `TEST_AUTONOMI_2026-10-20.md`.

## D-125 — Concorrenza delle richieste rinviata al post-pubblicazione

- Data: 2026-10-20.
- Stato: approvata dal committente; rischio accettato per la prima pubblicazione.
- Decisione: spostare la correzione delle doppie richieste simultanee prestazione/call nel backlog P1 dopo la pubblicazione. Il difetto riprodotto non blocca il GO; non viene dichiarato risolto né il relativo test superato.
- Motivo: il committente considera remota la probabilità iniziale e privilegia la pubblicazione. Le nove prove forzate dimostrano la possibilità della collisione, non ne misurano la frequenza reale.
- Conseguenze: mantenere la conferma manuale e ricontrollare le sovrapposizioni prima di confermare; correggere successivamente il controllo/salvataggio atomico condiviso e ricollaudare le tre combinazioni su PostgreSQL. Non cambiano gli altri gate di sicurezza, protezione dati, deploy e funzionamento essenziale; D-124 su Calendar resta valido. Questa decisione non autorizza deploy, DNS o apertura pubblica.
- Collegamenti: `ROADMAP.md`, `PRE_GO_LIVE_CHECKLIST.md`, `TEST_AUTONOMI_2026-10-20.md`.

## D-126 — Backup fisico su Mac e secondo computer

- Data: 2026-10-20.
- Stato: soluzione approvata dal committente; automazione e ripristino da configurare e verificare.
- Decisione: confermare per ora la copia del backup su Mac e su un altro computer per ridondanza, affiancando il PITR Render. Non adottare in questa fase il servizio di backup S3 proposto in chat.
- Motivo: usare supporti fisici controllati dall'attività, senza introdurre ora un ulteriore servizio cloud.
- Precisazione del committente: il secondo computer è Windows 11 Pro 25H2, normalmente acceso e connesso, dedicato a questi scopi e su un'altra rete; entrambe le copie possono risiedere nella memoria interna dei computer, senza supporti esterni.
- Conseguenze: definire percorsi e accessi; mantenere cifratura, conservazione, controllo dell'esito e prova di ripristino. Le due reti suggeriscono due job indipendenti, proposta descritta in `OPERATIONS.md` al posto della replica dal Mac inizialmente suggerita. Non sono attestati backup attivi o restore riusciti; non si autorizzano formattazioni, apertura dell'accesso PostgreSQL, nuove credenziali, acquisti o operazioni Calendar.
- Collegamenti: `OPERATIONS.md`, `PRE_GO_LIVE_CHECKLIST.md`, D-124.

## D-127 — Pacchetto Windows di backup cifrato, senza attivazione live

- Data: 2026-10-21.
- Stato: implementato localmente su richiesta del committente; installazione e collaudo Windows/Render ancora necessari.
- Decisione: preparare script PowerShell compatibili per sintassi con 5.1, usando age per la cifratura autenticata a chiave pubblica e DPAPI Windows per la password PostgreSQL. Non introdurre crittografia personalizzata. Conservare una copia separata della chiave privata di recupero, necessaria anche se il PC o il profilo Windows vengono persi.
- Motivo: produrre archivi recuperabili anche su Mac senza esporre password nella riga di comando, nei log o nei file degli script e senza dipendere dall'accensione dell'altro computer.
- Conseguenze: il pacchetto richiede il client PostgreSQL e age; impone TLS con verifica del server, una sessione sorgente di sola lettura, cartelle private, controllo d'integrita, conservazione limitata a propri archivi riconoscibili e codici di errore non zero. La verifica di decifratura non sostituisce un restore completo. Il collaudo sintetico del nucleo usa PowerShell su macOS e PostgreSQL locale isolato; non certifica DPAPI, ACL, TLS Render o Task Scheduler sul PC Windows. Nessun job o accesso di rete e attivato automaticamente; nessuna operazione Calendar. Il formato age e distinto dal vecchio formato OpenSSL macOS.
- Collegamenti: `OPERATIONS.md`, `scripts/windows-backup/README.md`, `tests/test_windows_backup.py`, D-124, D-126.

## D-128 — Backup indipendenti age e pianificazione Mac compatibile con lo stop

- Data: 2026-10-22.
- Stato: approvato dal committente; installato su Mac, primo backup reale riuscito e job attivato. Lo stato operativo corrente e i collaudi ancora mancanti in `OPERATIONS.md` superano le indicazioni storiche di preparazione in D-126 e D-127.
- Decisione: entrambi i computer esportano direttamente da Render con `studio_backup` e TLS verificato; cifratura age con la stessa chiave pubblica. Windows alle 21:00; Mac alle 22:00 con LaunchAgent all'accesso, recupero al risveglio e tentativi orari se necessari. Il Mac può restare spento: non garantisce da solo un RPO di 24 ore. Non cambiare impostazioni energetiche globali.
- Sicurezza: password Mac nel solo elemento dedicato del Portachiavi, inserita localmente dall'utente; nessuna lettura della chiave privata. Accesso Render limitato al singolo IP pubblico Mac `/32`, autorizzato espressamente, mantenendo Windows. Nessun segreto nei job; nessuna integrazione Flask/Calendar. Il vecchio restore OpenSSL resta distinto dal formato age.
- Verifica: collaudo sintetico isolato completo richiesto, poi primo backup reale prima di attivare il job. Controllo quotidiano e restore periodico restano necessari; avvisi remoti non ancora configurati. Windows reale verificato tramite gli esiti riportati dal committente, non tramite accesso diretto dell'agente al PC.
- Collegamenti: `OPERATIONS.md`, `ROADMAP.md`, `scripts/macos-backup/README.md`, `tests/test_macos_backup.py`, D-124, D-126, D-127.

## D-129 — Un avviso remoto dopo 72 ore senza backup su una delle macchine

- Data: 2026-10-22.
- Stato: approvato dal committente; controlli collegati e attivi su entrambe le macchine, segnali distinti e consegna email verificati. Evidenze e limiti in `OPERATIONS.md`.
- Decisione: Healthchecks piano gratuito, controlli Mac e Windows separati; un'email alla casella Gmail dello studio al superamento delle 72 ore senza nuovo backup riuscito anche su una sola macchina. Nessun avviso immediato per singolo errore, riepilogo periodico, reminder ripetuto o email di ripristino.
- Meccanismo: periodo 71 ore più 1 ora di tolleranza. Segnale vuoto solo dopo nuovo backup con codice 0, mai per controlli o esecuzioni saltate. Nessun invio di dati, log o archivi. Il fornitore vede IP e orario; URL protetti con Portachiavi/DPAPI. Nessuna modifica a Calendar.
- Limiti: il controllo remoto si arma al primo vero segnale; l'assenza di un primo segnale non equivale a protezione attiva. Il monitor non sostituisce verifica delle copie e restore; errori di notifica non devono invalidare un backup riuscito. Mac spento può generare l'avviso dopo tre giorni come richiesto. Installazione e collaudo Windows richiedono accesso al PC.
- Collegamenti: `OPERATIONS.md`, `scripts/macos-backup/README.md`, `scripts/windows-backup/README.md`, D-128.

## D-130 — Ricontatto corsi minimo ed età obbligatoria nella call sonno

- Data: 2026-10-22.
- Stato: approvata dal committente; commit `3fe6033` pubblicato su `origin/main`, manual deploy confermato e ricontatto minimo osservato sul servizio Render. Invio live non eseguito; nessun GO pubblico.
- Decisione: quando non sono disponibili date, tutte le pagine corso usano lo stesso modulo minimo di interesse, con tematica preselezionata: nome, telefono, email facoltativa, note facoltative e presa visione privacy. Nessun codice fiscale, dato sanitario o accettazione/conferma d’iscrizione. Le iscrizioni a edizioni disponibili restano invariate.
- Precisazione sonno: l’età del bambino in mesi resta obbligatoria, come già implementato; non è un limite di ammissione. La frase del flusso che escludeva la raccolta dell’età era obsoleta, non un difetto del modulo. Questa precisazione integra D-106 e corregge la fonte competente `SITE_MAP_AND_FLOWS.md`.
- Conseguenze: riuso del modulo e del salvataggio ricontatti esistenti, zero posti e nessuna anagrafica creata. Anche gli invii da vecchie pagine senza date ignorano i dati amministrativi/sanitari del vecchio modulo. Nessuna migrazione né intervento su Calendar reale.
- Collegamenti: `SITE_MAP_AND_FLOWS.md`, `ROADMAP.md`, `AGENTS.md`.

## D-131 — Dominio definitivo collegato, sito ancora privato fino a nuovo GO

- Data: 2026-10-22.
- Stato: scelta esplicita del committente, configurazione eseguita dal committente e funzionamento con password confermato.
- Decisione: usare `https://scstudioinfermieristico.it` già ora, mantenendo `APP_ENV=staging`, `STAGING_AUTH_USERNAME` e `STAGING_AUTH_PASSWORD`; impostare `PUBLIC_BASE_URL` sul dominio definitivo. Non passare ancora alla configurazione pubblica e non rimuovere la password. Questa decisione supera il precedente accorpamento tra collegamento DNS e apertura pubblica in D-123 e nelle procedure iniziali.
- Evidenze: OVH apex A verso Render e `www` CNAME verificati nello screenshot, record della posta preservati; verifica DNS Render confermata. Certificato apex emesso; ultimo stato esplicito di `www` pending, da verificare. Il committente ha poi confermato il funzionamento del dominio con password, non tutti i singoli controlli HTTPS/redirect/header.
- Conseguenze: mantenere noindex e blocco robots di staging; PayPal sospeso, nessuna nuova attivazione analytics o campagna. Il giorno del lancio richiede nuovo GO, passaggio a `APP_ENV=production`, rimozione delle sole credenziali staging e verifiche sul dominio. Admin, CSRF e protezioni private restano attivi. Non basta eliminare una password lasciando staging. Nessun cambiamento Calendar autorizzato.
- Collegamenti: `OPERATIONS.md`, `ROADMAP.md`, `PRE_GO_LIVE_CHECKLIST.md`, `VERIFICHE_RILASCIO_2026-10-22.md`.

## D-132 — Roadmap unica per collaudo privato, lancio e sviluppo successivo

- Data: 2026-10-22.
- Stato: aggiornamento documentale richiesto dal committente; sviluppi futuri proposti, non autorizzati automaticamente.
- Decisione: usare `ROADMAP.md` come unica coda operativa, distinguendo fase A (collaudo protetto), B (futuro GO), C (P1 post-lancio), D (P2 da validare). I Markdown tematici rimandano a questa fonte e le proposte/decisioni datate conservano la loro natura storica.
- Motivo: dominio collegato non significa sito pubblico; completamento di test locali non significa collaudo live. Evitare riaperture implicite di PayPal, campagne, redesign o tranche Pazienti mentre si chiudono le verifiche essenziali.
- Conseguenze: dare priorità a correttezza e recuperabilità, poi UX/accessibilità, immagini/SEO, misurazione consentita e campagne. L'ordine del backlog è una proposta da confermare con bisogni osservati. D-124 resta vincolante e D-125 resta rischio temporaneamente accettato; questa revisione non autorizza commit, push, deploy, DNS, apertura anonima, spesa o trasmissione di dati.
- Collegamenti: `ROADMAP.md`, `README.md`, `VERIFICHE_RILASCIO_2026-10-22.md`, D-123–D-131.

## D-133 — Primo collaudo pagamenti Nexi in ambiente isolato

- Data: 2026-11-13.
- Stato: sviluppo locale richiesto dal committente; nessuna attivazione commerciale o distribuzione.
- Decisione: preparare Hosted Payment Page Nexi sandbox sulla proposta sonno, con credenziali di test e profilo dedicato `payment_sandbox`. Database temporaneo in memoria, nessuna lettura di `.env`, nessuna email reale, scheduler e Calendar disabilitati. Le configurazioni ordinarie mantengono Nexi spento.
- Conseguenze: tentativi registrati prima della chiamata al gateway, importi dal server, notifica verificata e stato letto da Nexi, conferma atomica e idempotente. Le prove non autorizzano pagamenti reali, rate, deploy o apertura pubblica. Bonifico e sospensione PayPal restano invariati fuori dalla copia di collaudo.
- Collegamenti: `NEXI_SANDBOX.md`, `ROADMAP.md`, D-123, D-124, D-131.

## D-134 — Collaudo Nexi per disostruzione, singolo e coppia

- Data: 2026-11-14.
- Stato: implementazione locale richiesta dal committente, nel profilo isolato D-133; sostituita da D-135 per i nuovi acquisti.
- Decisione: aggiungere Nexi sandbox alla richiesta di iscrizione a disostruzione pediatrica e tagli sicuri. Il committente conferma 34 € singolo e 60 € coppia; il precedente riferimento a 35 € nel brief è superato. Il server calcola la quota dalla partecipazione, senza fidarsi di importi inviati dal browser.
- Conseguenze: salvataggio della richiesta prima della cassa, nessun pagamento per ricontatti o lista d'attesa, capienza invariata (compresa la coppia sull'ultimo posto nominale). Il pagamento verificato non sostituisce la conferma manuale del posto. Riprova sulla stessa richiesta soltanto dopo un fallimento certo; timeout e modifiche a edizione, condizioni o partecipazione richiedono verifica. Stato e riferimento sono visibili nella pratica admin di prova.
- Confini: database in memoria, email simulate, Calendar disabilitato; nessuna attivazione di carte reali, nessuna modifica alle condizioni operative dei corsi o al sito online. Le condizioni correnti per pagamento in presenza non vengono usate per introdurre implicitamente un incasso anticipato reale.
- Collegamenti: `NEXI_SANDBOX.md`, `SITE_MAP_AND_FLOWS.md`, `PROJECT_BRIEF.md`, D-133.

## D-135 — Acconto disostruzione e conferma automatica

- Data: 2026-11-14.
- Decisione del committente: per il nuovo acquisto del corso disostruzione, modulo → acconto Nexi del 50% → conferma automatica del posto, email e nominativo nella scheda corso admin. Totali invariati 34 € singolo e 60 € coppia; acconti 17/30 €, saldi in presenza 17/30 €.
- Precisazioni del committente: la comunicazione di assenza segue il preavviso della consulenza sonno (lunedì entro venerdì ore 18; altrimenti almeno 24 ore; se festivo, entro le 18 dell'ultimo lavorativo precedente). L'assenza senza il preavviso richiesto comporta la perdita dell'acconto, senza richiedere il saldo. Se della coppia partecipa una sola persona, perde lo sconto e paga la quota singola di 34 €: 30 € già anticipati e saldo 4 €, senza un'altra trattenuta per l'assente.
- Implementazione: importi dal server, accettazione esplicita e copia versionata delle condizioni, conferma e collegamento paziente nella transazione del pagamento, email successiva e idempotente. Guasti email non annullano la pratica; conflitti anagrafici o modifiche dell'acquisto richiedono controllo. Ricontatti e lista d'attesa non pagano. Ordini storici e consensi precedenti non vengono convertiti retroattivamente.
- Confini: le uniche credenziali disponibili sono di test. Il percorso è verificato nel profilo isolato, con database in memoria e invii simulati; D-133 resta valido per l'isolamento. Nessuna attivazione reale, modifica Calendar, apertura pubblica o deploy implicito. Le regole commerciali aggiornate sono in `course_terms.py`, condivise da pagina e copia email.
- Sostituisce: D-134 per i nuovi acquisti; per gli altri corsi resta la conferma manuale.

## D-136 — Collaudo Nexi del corso nello staging Render

- Data: 2026-11-14.
- Contesto: il committente segnala che dopo il deploy D-135 il sito mostra ancora «Invia richiesta». Il codice limitava il gateway alla copia temporanea in memoria; il deploy corretto non era sufficiente.
- Soluzione predisposta: flag `NEXI_COURSE_SANDBOX_ENABLED` e chiave dedicata `NEXI_COURSE_SANDBOX_API_KEY`, accettati soltanto con `APP_ENV=staging`, origine HTTPS e protezione staging configurata. Default disattivato. Il sonno mantiene l'isolamento D-133; non vengono abilitate carte reali.
- Conseguenze dell'attivazione: iscrizioni di prova nel database dello staging e normali posti riservati; email secondo la configurazione esistente, chiaramente marcate `[PROVA NEXI]`. Nessuna modifica a Calendar o alle configurazioni delle integrazioni. La sola notifica POST Nexi usa il token dell'ordine anziché la Basic Auth del browser; esiti, modulo e retry restano protetti.
- Stato: attivazione autorizzata dal committente con «configura» ed eseguita il 14 novembre 2026. Aggiunti soltanto flag e chiave di prova dedicati; deploy `36ac840` riuscito alle 11:57 circa, fuso italiano. Modulo Nexi verificato sul dominio; password staging preservata (401 senza credenziali), notifica contraffatta rifiutata (403). Nessuna nuova iscrizione, email o operazione Calendar eseguita dagli agenti per la verifica.
- Collegamenti: `NEXI_SANDBOX.md`, D-131, D-133 e D-135.

## D-137 — Una sola accettazione obbligatoria e proposte laboratori facoltative

- Data: 2026-11-14.
- Richiesta del committente: nel modulo disostruzione una sola spunta obbligatoria, con testo esatto «Ho letto e accetto le Condizioni di iscrizione al corso. Sono consapevole che il corso ha finalità informative e pratiche e non rilascia certificazioni professionali. *», collegata alle condizioni. La privacy resta testo con link, senza spunta generica. Il committente sceglie inoltre di mantenere l'età del bambino per proposte di futuri laboratori, con consenso facoltativo separato (risposta «2»).
- Implementazione: rimossi i controlli separati su finalità informativa, certificazioni, stato di salute, privacy generica e acconto. Non si raccolgono dichiarazioni sanitarie; l'informativa per l'iscrizione è fornita sul presupposto contrattuale, con versione e istante registrati senza inventare un consenso. Le evidenze storiche restano invariate. Condizioni versione `2026-11-14.2`, informativa versione `2026-11-14`.
- Proposte laboratori: consenso distinto, non preselezionato, per email o WhatsApp ai recapiti del solo richiedente. L'età è facoltativa, utilizzabile solo con opt-in; nessun nome del bambino raccolto. In assenza di consenso l'età viene ignorata anche dal server. Versione, testo, canali e istante dell'opt-in sono conservati. L'admin può registrare la revoca e rimuovere l'età senza annullare corso o pagamento. Non sono introdotti invii promozionali o segmentazioni automatizzati.
- Confini: altri corsi e relativi consensi invariati; lista d'attesa, prezzi, acconti e conferma Nexi non cambiano. Nessuna migrazione aggiuntiva.
- Sostituisce: D-135 per la raccolta delle dichiarazioni e l'accettazione separata dell'acconto nei nuovi moduli disostruzione. Non modifica le regole economiche.

## D-138 — Vetrina pubblica senza prenotazioni

- Data: 2026-11-17.
- Contesto: il committente riferisce che il sito è ormai pubblico, ma i flussi completi non sono pronti; richiede una versione parallela informativa con moduli di interesse via email nelle pagine corsi e prestazioni.
- Decisione: modalità reversibile `PUBLIC_SITE_MODE=showcase`, predefinita nella configurazione Flask production, e versione completa `full` conservata per il collaudo privato. Nessun cambio di custom domain: origine principale senza `www`.
- Comportamento: corsi senza date/iscrizioni o posti riservati, prestazioni senza appuntamenti; anche la prenotazione call sonno è sospesa, mantenendo interesse e presentazione. Bloccare lato server vecchi link, POST, API di disponibilità, proposte private e checkout. Contatti aziendali e admin protetto preservati.
- Integrità: interesse corsi riusa il ricontatto; prestazioni e sonno conservano la richiesta nell'archivio email operativo prima dell'invio allo studio. Guasti SMTP visibili nel registro admin. Nessuna migrazione, scrittura Calendar o modifica alle integrazioni live.
- Stato: implementazione e verifiche locali completate. Il committente autorizza commit/push e deploy manuale fino al punto 2; `a502765` distribuito su Render, Live il 17 novembre alle 21:30 circa (Europe/Rome), modalità showcase verificata sul dominio. Dopo il primo deploy, su nuovo ordine esplicito, aggiunto `PUBLIC_SITE_MODE=showcase` su Render; Save and deploy della build esistente riuscito alle 21:41 circa. Nessun altro parametro modificato. Evidenze e limiti in OPERATIONS.md.
- Sostituisce: D-131/D-132 quanto allo stato riferito di accesso pubblico e, temporaneamente, i flussi di prenotazione pubblici. Non attiva campagne, analytics o pagamenti.
- Fonti competenti: [flussi](SITE_MAP_AND_FLOWS.md), [attivazione](OPERATIONS.md#vetrina-pubblica-parallela--17-novembre-2026-d-138).

## D-139 — Finalizzazione del sito completo su ramo dedicato

- Data: 2026-11-18.
- Disposizione del committente: da questo momento modificare soltanto il ramo del sito completo, con prenotazioni e pagamenti, lasciando online la vetrina fino al collaudo e al futuro rilascio.
- Attuazione: creato e selezionato localmente `codex/sito-completo` da `main` al commit `f9acb25`; i flussi completi erano già conservati nella modalità `full`. Nessuna duplicazione del database e nessun nuovo ambiente Render creato da questa operazione.
- Regole operative: fonte unica in [AGENTS.md](../AGENTS.md#branch-di-lavoro--disposizione-del-18-novembre-2026). Nessuna modifica alla vetrina pubblica o alle integrazioni live. I pagamenti reali e il rilascio del sito completo restano passaggi distinti.

## D-140 — Codice fiscale della nuova persona dall’agenda admin

- Data: 2026-11-18.
- Richiesta: poter inserire il codice fiscale scegliendo «Nuova persona» sotto l’agenda.
- Scelta implementativa: campo facoltativo e persistenza nell’anagrafica già prevista dallo schema, collegata subito all’appuntamento quando il CF è presente. Evita una copia del dato nell’appuntamento e una migrazione; conserva il percorso senza CF. Non modifica automaticamente persone esistenti né unisce duplicati.
- Comportamento dettagliato nella [fonte dei flussi](SITE_MAP_AND_FLOWS.md#flusso-prestazioni-sanitarie); sviluppo soltanto su `codex/sito-completo`, nessun deploy incluso.

## D-141 — Dati per la fattura nelle prenotazioni individuali

- Data: 18 novembre 2026. Il committente richiede i dati necessari alla fatturazione già al momento della prenotazione, anche per emettere la fattura di acconto.
- Per corsi, laboratori e prestazioni a pagamento, compresi gli inserimenti manuali, si raccoglie l’intestatario persona fisica con nome, cognome, codice fiscale (o identificativo fiscale estero) e indirizzo completo obbligatorio: via e civico, CAP, comune, provincia o regione e Stato. La scheda della pratica conserva i dati forniti per quella specifica operazione, anche quando l’intestatario è diverso dal partecipante.
- Ogni nuovo modulo di prenotazione a pagamento deve applicare il minimo comune prima di salvare o avviare l’incasso, con validazione sul server, consultazione amministrativa e cancellazione nella procedura di anonimizzazione. I ricontatti, le richieste di interesse e le attività gratuite non richiedono i nuovi campi. Le richieste aziendali restano contatti diretti.

## D-142 — Foto durante il corso di disostruzione pediatrica

- 18 novembre 2026. Il committente richiede una spunta facoltativa nel modulo di prenotazione. Il testo delimita il consenso alle foto del partecipante principale maggiorenne per documentazione didattica interna. Eventuali pubblicazioni, altri adulti e minori richiedono autorizzazioni distinte.
- Il modulo registra la scelta positiva tra le autorizzazioni individuali revocabili in admin, con data, nominativo, testo e versione dell’informativa. Iscrizione, pagamento e proposte di laboratori sono indipendenti dalla scelta.

## D-143 — Nexi unico pagamento; predisposizione senza attivazione

- Data: 19 novembre 2026. Dopo le prove PayPal v5/v6, il committente sceglie per ora soltanto Nexi per corsi, laboratori e consulenza sonno. Chiede di preparare il codice di base; il prezziario sarà fornito in seguito.
- Sul ramo del sito completo i nuovi acquisti propongono soltanto Nexi, senza PayPal, bonifico o rate. Disostruzione mantiene le quote e l'acconto del 50% già approvati; sonno mantiene pagamento integrale e prezzi approvati. BLSD, laboratori e percorso nascita richiedono quota e percentuale da pagare online per ogni edizione, inizialmente vuote: nessun valore viene dedotto dalle fasce del brief. Gli importi fittizi dei test non costituiscono un nuovo listino.
- Open day gratuiti, raccolta interesse e liste d'attesa restano senza pagamento. Una richiesta a pagamento è salvata prima dell'invio alla pagina Nexi; conferma, nominativo in admin e questionario sonno seguono soltanto un esito verificato indipendentemente. Errori email non annullano il pagamento registrato.
- La pagina Nexi è richiesta con `paymentService=CARDS`, escludendo anche PayPal e PayPal BNPL eventualmente abilitati nel gateway. Il sito non raccoglie i dati della carta. API e ritorni sono distinti per ambiente; nessuna chiave di test viene promossa a chiave reale.
- Stato: predisposizione locale, `NEXI_ENABLED=false` di default; API, prezzi mancanti e collaudo con Nexi restano necessari. Nessuna attivazione, migrazione su dati reali, pubblicazione o incasso autorizzati. Le prove PayPal precedenti restano isolate e disabilitate nelle configurazioni normali.
- Supera D-123 soltanto per il metodo previsto nei nuovi acquisti del sito completo; pagamenti storici e vetrina pubblica restano invariati. Procedura nella sezione dedicata di OPERATIONS.md.

## D-144 — Condizioni distinte per attività, inizialmente identiche

- Data: 19 novembre 2026. Il committente richiede pagine separate per BLSD, laboratori e disostruzione; per ora vanno copiate le condizioni generali, da modificare successivamente per ciascuna attività. La consulenza sonno ha già una pagina e va soltanto elencata.
- Decisione: tre URL dedicati e tre fonti di testo indipendenti, con versione e aggiornamento propri. Il corpo delle clausole è copiato integralmente dalla versione generale `2026-11-19`; non sono introdotte nuove condizioni economiche o di rinuncia. Rendering e stile restano condivisi.
- La pagina generale conserva il testo e offre l'elenco delle quattro attività. I moduli delle tre attività aprono il documento pertinente in una nuova scheda; le nuove richieste registrano documento, versione, testo e istante dell'accettazione. Pratiche storiche, percorso nascita e condizioni sonno restano invariati.
- Solo sviluppo locale su `codex/sito-completo`, nessuna migrazione o pubblicazione. Fonti dei testi e URL in CONTENT_AND_ASSETS.md; flussi in SITE_MAP_AND_FLOWS.md.

## D-145 — Gestione corsi e percorso nascita sul sito completo

Il 27 novembre 2026 il committente ha scelto tre modalità per gli iscritti aggiunti dallo studio. Anche chi paga in presenza ha un posto confermato. I promemoria partono via email due giorni prima. Per il BLS-D lo studio stampa i moduli dell’Academy, riceve la fototessera via WhatsApp e raccoglie le firme in aula.

L’open day ha una propria iscrizione pubblica. L’adesione al percorso 9+1 avviene direttamente con lo studio. In admin si registrano le date e gli indirizzi email per i promemoria. Questa decisione supera il precedente modulo privato e la vendita online del percorso completo. La libreria partecipa a uno dei nove incontri e il decimo si svolge in farmacia. Il 16 dicembre il committente precisa i nomi Libreria Origami e Farmacia Russo; il logo Origami verrà aggiunto insieme a quello della farmacia, già disponibile.

Per lo svezzamento, lo studio adatta le preparazioni alle allergie dichiarate e rende disponibile un unico elenco degli allergeni per preparazione. La dichiarazione di allergie segue il normale flusso di conferma. La dichiarazione del genitore è riportata nel modulo. La vetrina resta disciplinata da D-138.

## D-146 — Ricontatti manuali e aggiornamenti dei corsi

Selene gestisce personalmente i ricontatti. Registra ogni tentativo e sceglie l’esito. Chi conferma interesse per un’altra data resta disponibile per un successivo contatto. Per chi si iscrive si collega la prenotazione confermata oppure, nel percorso 9+1, si aggiunge l’email all’elenco dei promemoria. Quando modifica un incontro Selene sceglie se avvisare i partecipanti.

Per lo svezzamento il dettaglio dell’iscrizione conserva la dichiarazione iniziale del genitore. Selene può registrare un aggiornamento datato e consultare nell’elenco degli iscritti le informazioni più recenti.

## D-147 — Listino e condizioni delle nuove prenotazioni dal 28 novembre 2026

Il committente riferisce che il calendario dei corsi è vuoto e approva la decorrenza del nuovo listino dal 28 novembre sul sito completo. La fonte commerciale è il prospetto «PREZZI SITO» con le precisazioni successive. Quote, acconti fissi Nexi, capienze e condizioni per attività sono raccolti in `course_catalog.py`. La conferma conserva una copia delle condizioni accettate. L’Incontro sul sonno infantile è un corso di gruppo distinto dalla consulenza individuale online.

Selene valuta il preavviso e può trasferire il credito alla prima edizione successiva, scegliendo se inviare l’email. Per Baby First Aid esegue personalmente il rimborso su Nexi e ne registra l’esito per il singolo adulto. Per l’incontro sonno conta un questionario per prenotazione. Il termine predefinito è tre giorni prima alle 18:00 e Selene può modificarlo per edizione. La consegna tardiva consente di partecipare e mantiene il recupero per una rinuncia nei termini.

Aggiornamento dell’11 dicembre: quote, capienza e riduzioni nello svezzamento definite da [D-151](#d-151--svezzamento-famiglie-capienza-e-riduzioni). Il programma e i testi di Baby First Aid restano da validare con Selene: [bozza editoriale](CONTENT_AND_ASSETS.md#baby-first-aid--bozza-per-selene-11-dicembre-2026).

## D-148 — Pubblicazione temporanea del sito completo per il collaudo

- Data: 2026-12-06.
- Ordine del committente: caricare online il sito completo sul servizio già pagato, senza nuova spesa, e ripristinare la vetrina al termine del collaudo. Password temporanea attiva durante la prova.
- Le richieste e i nuovi corsi creati per i test devono usare date del 2028. Ogni email SMTP in uscita deve essere indirizzata esclusivamente a `conti_gabriele_94@hotmail.it`; l'app introduce un override globale e un controllo fail-fast che rifiuta destinatari diversi.
- Non creare, aggiornare o eliminare eventi sul Calendar operativo. Nexi live e PayPal non si attivano; i test di pagamento usano solo profili sandbox già disponibili.
- Per non eseguire la riconciliazione Calendar automatica sui dati collegati alla produzione, `DISABLE_SCHEDULER=true` resta attivo durante il collaudo. Le funzioni di reminder possono essere provate con tempo simulato sui soli record di test; questa verifica non certifica il timer reale.
- Ambito e ripristino in [OPERATIONS.md](OPERATIONS.md#collaudo-temporaneo-sul-servizio-collegato-al-dominio--d-148). La pubblicazione non certifica i flussi finché ogni prova e ricevuta non è verificata.

## D-149 — SMTP di prova senza accesso a Calendar reale

- Data: 2026-12-06.
- Motivazione: il gate `STAGING_LIVE_INTEGRATIONS` abilita insieme SMTP e Google Calendar; il collaudo del sito completo deve invece spedire soltanto alla casella autorizzata e mantenere Calendar simulato.
- Decisione: introdurre `STAGING_LIVE_EMAILS` come opt-in SMTP indipendente. In staging, email reali richiedono `MAIL_SUPPRESS_SEND=false` e l'override esatto di D-148; Calendar resta disabilitato finché `STAGING_LIVE_INTEGRATIONS=false`.
- Conseguenze: lo scheduler resta disattivato; non si creano eventi Calendar reali. Il gate precedente mantiene la compatibilità per i test integrati già autorizzati. Procedura in [OPERATIONS.md](OPERATIONS.md#collaudo-temporaneo-sul-servizio-collegato-al-dominio--d-148).


## D-150 — Chiarimenti sul percorso di rilascio raccolti nel grill-me

- Data: 11 dicembre 2026; decisioni esplicite del committente nell’intervista.
- Il committente dichiara XPay attivo e accesso al back office disponibile; la compatibilità del terminale con HPP e la disponibilità della chiave production non sono ancora verificate dagli agenti.
- Nessun contatto con l’assistenza Nexi autorizzato. L’anomalia Mastercard sandbox resta documentata, con causa non identificata.
- Sequenza concordata: completare gli altri controlli, configurare le API reali, quindi eseguire pagamenti di prova prima dell’apertura agli acquisti. Importi, carte, rimborsi e autorizzazione alla singola operazione restano da concordare; il precedente rifiuto delle prove immediate non equivale al loro divieto definitivo.
- Al lancio Google Calendar deve sincronizzarsi automaticamente con Arzamed secondo l’integrazione prevista. Tutti i test degli agenti mantengono Calendar simulato; le prove sul calendario reale saranno eseguite dal committente. Nessuna scrittura Calendar o variazione alle integrazioni live è autorizzata da questo chiarimento.
- Queste scelte non attestano configurazione, collaudo production, GO o deploy già eseguiti.

## D-151 — Svezzamento: famiglie, capienza e riduzioni

- Data: 11 dicembre 2026; prezzi e regole confermati dal committente nel grill-me.
- Stato: implementata localmente il 13 dicembre 2026 sul ramo completo per le quattro composizioni, il conteggio dei bambini e le riduzioni. Condizioni dei nuovi ordini versione `2026-12-13`; gli ordini storici non vengono ricalcolati. Flusso e gestione del credito nella [mappa](SITE_MAP_AND_FLOWS.md#laboratorio-di-svezzamento-e-ricontatti-nel-sito-completo), verifiche e rilascio nella [roadmap](ROADMAP.md). Nessun deploy o attivazione dei pagamenti inclusi. Sostituisce per lo svezzamento le quote/acconti precedenti di D-147.

| Famiglia | Totale | Acconto Nexi | Saldo in presenza |
|---|---:|---:|---:|
| Un genitore e un bambino | 25 EUR | 12 EUR | 13 EUR |
| Due genitori e un bambino | 35 EUR | 17 EUR | 18 EUR |
| Un genitore e due bambini | 40 EUR | 20 EUR | 20 EUR |
| Due genitori e due bambini | 50 EUR | 25 EUR | 25 EUR |

La capienza è di **massimo otto bambini**. I genitori non consumano posti;
uno o due bambini consumano rispettivamente uno o due posti. Non si applica al laboratorio l’eccezione della coppia sull’ultimo
posto: con un posto residuo non si confermano due bambini. Il limite di otto
bambini vale anche per gli inserimenti manuali; un’ulteriore eccezione non
è stata autorizzata. Le regole di
ammissione di altre composizioni familiari non sono state definite.

Per tutte le riduzioni dei partecipanti, sia genitori sia bambini, si ricalcola
la quota della composizione rimasta e il relativo acconto. L’eccedenza di
acconto già versata diventa credito per l’edizione immediatamente successiva
se la rinuncia è comunicata nei termini; fuori termine o in caso di mancata
presentazione l’eccedenza si perde. Restano i termini di preavviso dello
svezzamento già approvati e le condizioni del recupero applicabili.

Esempio approvato: da due genitori/due bambini a due genitori/un bambino,
25 EUR già versati → 17 EUR sulla prenotazione, saldo 18 EUR e 8 EUR di credito
nei termini, oppure 8 EUR persi fuori termine. Nessun rimborso automatico
Nexi è stato richiesto per queste riduzioni. La rinuncia completa continua
nelle condizioni esistenti; non è una riduzione a una famiglia con zero bambini.

L’implementazione deve distinguere adulti e bambini, calcolare la
capienza sui bambini e conservare importi/condizioni degli ordini precedenti.
Le condizioni nuove non modificano prenotazioni o pagamenti esistenti.


## D-152 — Verifica isolata del backup reale Mac

- Data: 11 dicembre 2026.
- Autorizzazione specifica del committente: usare un backup reale esistente per il ripristino su questo Mac, senza riportare dati personali e cancellando la copia temporanea al termine.
- Ambito: archivio Mac selezionato, decifratura tramite age e chiave esistente senza esposizione, PostgreSQL usa e getta su socket locale; controlli tecnici e conteggi. Nessun ripristino sul database operativo, nessuna lettura di `.env`, nessuna integrazione live, email o Calendar.
- Esito e chiusura: [restore reale Mac verificato e temporanei rimossi](OPERATIONS.md#ripristino-del-backup-reale-mac--11-dicembre-2026). L’eccezione non costituisce accesso permanente a backup, chiavi o dati reali e non estende l’autorizzazione a Windows o Render PITR.


## D-153 — PayPal affianca Nexi per la consulenza sonno

- Data: 11 dicembre 2026, chiarimento del committente durante la revisione dei testi.
- Requisito per il sonno: pagamento intero con Nexi e possibilità di pagamento a rate tramite PayPal Business, da configurare e collaudare. È accettato anche il pagamento intero qualora sia proposto nella cassa PayPal; decade il precedente vincolo di PayPal esclusivamente per le rate.
- La disponibilità delle rate è subordinata all’idoneità dell’esercente, dell’acquisto e del cliente e all’approvazione di PayPal. Nessun numero di rate o accettazione garantita viene promesso dal sito. Non è stato richiesto di introdurre rate interne gestite dallo Studio o un nuovo bonifico.
- Sostituisce per il solo sonno l’esclusività Nexi di D-143. Corsi e laboratori restano sul percorso Nexi approvato. Le condizioni e i testi della pagina sonno dovranno essere allineati insieme al checkout; le vecchie condizioni accettate restano riferite alla loro versione.
- Stato: requisito approvato, non attivazione già eseguita. Il checkout commerciale attuale resta Nexi-only, PayPal ordinario disabilitato. La precedente prova v5/v6, che mostrava anche pagamento intero, non è più respinta per questo motivo ma non certifica pagamento, acquisizione, notifiche, rimborsi o funzionamento live.
- Riferimenti: [revisione dei testi sonno](CONTENT_AND_ASSETS.md#revisione-dei-testi-sonno--11-dicembre-2026), [prove precedenti](OPERATIONS.md#dettagli-della-precedente-prova-paypal).

## D-154 — Link Google Meet delle call gratuite nei soli promemoria

- Data: 11 dicembre 2026; scelte confermate dal committente nel grill-me.
- Un collegamento Meet distinto per ogni appuntamento, senza costi aggiuntivi, associato all’evento sul calendario personale dello Studio.
- Il link compare nelle note admin dell’evento e soltanto nel promemoria finale a due ore dalla call; non nell’email di conferma. Non inviare un invito Calendar anticipato che aggiri questa scelta.
- Aggiornamento del 24 dicembre 2026: il committente autorizza la creazione dei Meet delle call e il relativo collegamento al calendario esistente. L’app usa `conferenceData.createRequest` con un identificativo distinto per call, salva il link recuperato e lo aggiunge alle note dell’evento. Se Google sta ancora generando la conferenza, l’invio finale viene ritentato; se il link resta indisponibile, il registro admin segnala l’esito da verificare.
- Stato: implementazione locale completata. Upgrade e downgrade della migrazione verificati su SQLite temporaneo e controllo sintattico superato. I test completi dell’app restano bloccati perché il virtualenv non contiene `reportlab`; nessuna prova scrive sul calendario reale e restano valide le prove del committente previste da D-150.

## D-155 — Edizioni al lancio, materiali e pulizia dei sintetici

- Data: 11 dicembre 2026; decisioni del committente nel grill-me.
- Le edizioni reali saranno inserite dal committente o da Selene nell’admin. Dove non ci sono date, il sito raccoglie interesse; non inventare edizioni pubbliche per popolare il catalogo.
- Il committente sceglie la rimozione dei record identificati con certezza come sintetici, preservando dati reali e storico necessario e senza operazioni Calendar. L’anno 2028 da solo non identifica un test. Prima di intervenire preparare inventario e bersagli verificati e rispettare le protezioni di backup; questa decisione non attesta pulizia già eseguita.
- Il committente conferma l’autorizzazione delle fotografie attualmente utilizzate. Non ha esteso questa conferma alle testimonianze; relativa autorizzazione da chiarire. Revisione dei testi richiesta ora, non approvazione generale già rilasciata.
- Nexi: il committente dichiara la chiave production già generata e disponibilità di Visa e Mastercard per il futuro collaudo personale. Nessuna chiave ricevuta o riportata, nessuna configurazione production né transazione eseguita; importi e modalità del collaudo da definire quando pronto.


## D-156 — Importi sonno e formule ammesse alla rateizzazione

- Data: 11 dicembre 2026, precisazione del committente durante il confronto dei fornitori.
- Importi confermati: Consulenza mirata 75 EUR, Percorso personalizzato 200 EUR, Percorso con affiancamento 320 EUR. Il riferimento a 70 EUR era un errore di battitura esplicitamente corretto, non una variazione del listino.
- Scelta definitiva del committente: Consulenza mirata da 75 EUR con **solo Nexi**, a pagamento integrale; percorsi da 200 e 320 EUR con **Nexi oppure PayPal**. Le rate sono disponibili soltanto tramite PayPal per questi due percorsi, secondo idoneità e approvazione del provider. È accettato anche il pagamento intero nella cassa PayPal, come D-153.
- PayPal Business resta da configurare e collaudare: questa decisione non lo attiva. Scalapay e Alma rimangono un confronto economico, non vengono scelti per il sito. [Tariffe pubbliche e limiti del confronto](OPERATIONS.md#confronto-commissioni-scalapayalma--11-dicembre-2026).

## D-157 — Verifiche amministrative e correzioni della revisione completa

- Data: 12 dicembre 2026; istruzioni esplicite del committente dopo la revisione Superpowers.
- I nuovi recapiti discrepanti richiedono una decisione amministrativa: sostituire il principale, aggiungere come secondario o scartare la proposta. Nessuna sovrascrittura automatica del recapito già presente.
- Il superamento della capienza è consentito all’admin, anche per il settimo posto BLS-D, soltanto dopo un avviso con conferma esplicita dei conteggi. La capienza nominale e i limiti pubblici non cambiano. Resta l’eccezione vincolante di D-151: massimo otto bambini nello svezzamento.
- Nessuno spostamento o fusione tra attività diverse. Le quote manuali singolo/coppia e la validazione dei campi nascosti vengono corrette senza cambiare il listino.
- Il punto Analytics della revisione richiede soltanto spiegazione: nessuna attivazione o modifica al tracciamento compresa in questo intervento.
- Flussi operativi nella [mappa](SITE_MAP_AND_FLOWS.md#verifiche-amministrative-dopo-la-revisione--d-157). Sviluppo locale sul ramo completo; migrazione additiva e verifiche descritte in OPERATIONS.md. Nessun accesso a dati reali, pubblicazione o attivazione dei pagamenti inclusi.

## D-158 — Preparazione Analytics già sulla vetrina

- Data: 12 dicembre 2026.
- Decisione: iniziare la configurazione GA4 senza aspettare il sito completo, mantenendo la proprietà del dominio anche dopo il passaggio. Il committente ha scelto l’account Google dello Studio; riferimenti operativi nella sezione collegata.
- Perimetro: preparare configurazione e protezioni dei dati sul ramo completo; misurare pagine pubbliche e intenzioni sulle CTA, escludendo contenuti privati e dati dei moduli. D-157 limitava Analytics alla spiegazione per il precedente intervento: questa richiesta autorizza ora la preparazione tecnica.
- Stato: protezioni locali implementate e collaudate; account, proprietà e stream creati sul titolare scelto e configurazione verificata nella console Google. Nessuna attivazione operativa o distribuzione autorizzata automaticamente. Restano i gate di D-063 su validazione e collaudo. Specifiche e passaggi in [OPERATIONS.md](OPERATIONS.md#preparazione-ga4-per-la-vetrina--12-dicembre-2026).
- Aggiornamento del 13 dicembre, sito completo: su richiesta «chiudi il punto 4», allineati localmente privacy, banner e consenso agli aggiornamenti approvati. Nessuna nuova attivazione live. Comportamento e limiti nella [sezione operativa del consenso](OPERATIONS.md#consenso-analytics); chiusura e prove nella [roadmap](ROADMAP.md).

## D-159 — Recupero dopo rinuncia completa tramite invito alla nuova edizione

- Data: 13 dicembre 2026; scelte confermate dal committente nell’intervista grill-me.
- Stato: **implementato nel ramo completo, collaudo locale del 16 dicembre 2026; non distribuito**. Evidenze finali: 989 test Python passati (16 saltati), 84 JavaScript e 53 gate PostgreSQL/migrazioni/preflight; limiti in [OPERATIONS](OPERATIONS.md#collaudo-locale-gestione-corsi-16-dicembre-2026). Specifica operativa in [course-recovery-invitations](superpowers/specs/2026-12-13-course-recovery-invitations.md). Nessun cambiamento ai flussi distribuiti o alle prenotazioni esistenti deriva da questa registrazione.
- Applicabilità: solo rinunce complete aventi diritto al recupero secondo le condizioni del corso, e solo per iscrizioni effettuate dopo la pubblicazione delle nuove condizioni. Quelle precedenti mantengono le condizioni originarie e la gestione amministrativa del recupero. Nessuna applicazione retroattiva di nuove scadenze o decadenze.
- **Baby First Aid escluso:** resta il rimborso di 10 € per partecipante quando previsto dal preavviso; la frequenza irregolare non permette di garantire una successiva edizione. Restano separati anche i crediti parziali delle riduzioni nello svezzamento di D-151.
- La disdetta è registrata dall’admin, che valuta manualmente il rispetto dei termini. Il sito invia automaticamente la conferma della disdetta e informa che seguirà un’email per la nuova iscrizione alla data successiva. La disdetta non produce una reiscrizione automatica.
- Alla creazione della nuova edizione, una schermata propone all’admin gli aventi diritto e permette di selezionare i destinatari. Se alla registrazione della disdetta la prima edizione successiva esiste già e ha disponibilità, la proposta di invito viene mostrata subito.
- L’invito riserva i posti necessari per **sette giorni dall’invio riuscito dell’email**, con data e ora di scadenza esplicite nel messaggio. Il numero di inviti non può superare i posti disponibili; nello svezzamento contano i bambini, non gli adulti. Nessun superamento amministrativo della capienza è consentito per questi inviti automatici.
- Dopo sette giorni si libera la riserva; il link rimane utilizzabile soltanto per l’edizione proposta e finché ci sono posti. Non garantisce una successiva disponibilità e non consente il passaggio ad altre edizioni.
- Le persone escluse dall’invio sono **Da contattare**; l’admin può segnarle manualmente **Contattato**. Questo stato operativo non equivale all’invio dell’invito e non fa partire i sette giorni. La sola esclusione dall’invio non determina perdita dell’acconto.
- Se la data inizia fra meno di sette giorni, si usa **Da contattare**, senza invito automatico o avvio automatico della riserva/decadenza.
- Il link personale consente una nuova iscrizione senza nuovo pagamento Nexi, con conferma automatica ed email quando la prenotazione è completata e il posto è riservato o disponibile. Non è un collegamento generico per iscrizioni gratuite.
- La composizione resta quella originaria: stesso numero di partecipanti, con aggiornamento dei recapiti e delle informazioni necessarie al corso. Le variazioni di composizione si gestiscono prima con l’admin. Si mantengono **quota, acconto e saldo originari**, anche se il prezzo della nuova edizione è cambiato.
- È ammesso **un solo recupero**: se il paziente si reiscrive tramite invito e poi disdice, l’acconto è perso definitivamente anche se rispetta nuovamente il preavviso. Nessun nuovo diritto a un ulteriore invito nasce dalla reiscrizione di recupero.

Formulazione approvata dal committente per le nuove condizioni:

> Il posto è riservato per sette giorni dall’invio dell’invito. Trascorso tale termine, la riserva decade. Il recupero dell’acconto rimane possibile esclusivamente nell’edizione proposta e nei limiti dei posti ancora disponibili. Il link non garantisce la disponibilità oltre la scadenza; se il corso risulta pieno, l’acconto non è trasferibile a ulteriori edizioni.

La successiva clausola sul recupero unico deve esplicitare la perdita definitiva
dell’acconto in caso di una seconda disdetta, anche tempestiva. Non va scritto
che l’acconto scompare automaticamente dopo sette giorni mentre il link continua
a consentirne il recupero. La formulazione approvata distingue riserva e
disponibilità successiva; non costituisce una garanzia sull’esito di contestazioni.

## D-160 — Manutenzione dell’agenda e consultazione amministrativa

16 dicembre 2026. Scelta tecnica locale del ramo completo, in attesa di rilascio.

La consultazione della dashboard non deve chiudere appuntamenti né avviare
la riconciliazione Calendar. Il job di chiusura esegue il controllo ogni
cinque minuti e registra la transizione a nome del sistema. Con scheduler
disabilitato serve il [comando esplicito](READ_ONLY_ADMIN.md). Le verifiche
Calendar che registrano anomalie richiedono un’azione amministrativa protetta.

Il [protocollo dell’agenda](AGENDA_RESERVATION.md) coordina le scritture
locali. Un nuovo impegno amministrativo che si sovrappone a un appuntamento
individuale o a una call viene respinto. Le attività di gruppo possono
restare parallele fra loro. La regola va verificata con lo studio prima del
rilascio, in particolare per impegni gestiti da professionisti diversi.

## D-161 — Recupero delle notifiche di appuntamenti e call

16 dicembre 2026. Scelta tecnica locale del ramo completo da verificare
prima del rilascio. Registriamo le azioni richieste nella transazione della
pratica. Il primo tentativo resta immediato dopo il commit. Se manca la
conferma dell’esito, lo studio verifica la pratica prima di ripetere
l’operazione. Le sole ripetizioni automatiche di invii già tentati riguardano
il rifiuto iniziale della connessione SMTP. Vedere [protocollo e limiti](AGENDA_TRANSACTIONS.md).

## D-162 — Controlli continui sul ramo completo

I push a `codex/sito-completo` devono eseguire i workflow di regressione e
qualità. Il controllo della copertura complessiva diventa bloccante, con
minimi iniziali conservativi derivati dai collaudi della suite SQLite.
Soglie, limiti e procedura di aggiornamento sono in
[QUALITY_CI.md](QUALITY_CI.md#copertura-complessiva).

## D-163 — Notifiche dei corsi e riserve con invio incerto

Le notifiche dei corsi coperte dal nuovo flusso sono registrate nella stessa
transazione della pratica, con recupero degli invii mai iniziati e verifica
manuale degli esiti incerti. I destinatari sono gestiti indipendentemente.

Il committente approva che un invito personale al recupero con invio incerto
mantenga i posti riservati fino alla scadenza originale di sette giorni,
con possibilità di liberarli prima dopo verifica. La scadenza non viene
prorogata dai nuovi tentativi. La preparazione persistente riserva i posti
prima della chiamata SMTP, così un arresto non perde la promessa fatta alla
famiglia. [Flussi, procedura e limiti](COURSE_NOTIFICATIONS.md).

## D-164 — Recupero di promemoria e comunicazioni del percorso nascita

I promemoria di appuntamenti, call, corsi, incontri, open day e questionari
usano la coda persistente, con chiave per destinatario e operazione.
Le comunicazioni di adesione al percorso nascita e di aggiornamento degli
incontri sono registrate insieme alla modifica principale. Le finestre di
invio e le scelte commerciali esistenti restano descritte nella
[procedura](COURSE_NOTIFICATIONS.md#promemoria-e-comunicazioni-del-percorso-nascita).

Una risposta SMTP persa richiede verifica. I cicli dello scheduler e i
salvataggi ripetuti non costituiscono autorizzazione al reinvio. L’operatore
può chiedere un nuovo tentativo con nota nel registro dopo aver accertato
che l’invio non è avvenuto. Il worker ricontrolla i dati e non invia promemoria
scaduti. Non è introdotta una garanzia di consegna esattamente una volta.

## D-165 — Sincronizzazioni Calendar persistenti di corsi e incontri

La modifica Calendar viene registrata nella transazione principale e presa
in carico prima della chiamata esterna. Un esito incerto blocca le operazioni
successive sulla stessa entità fino alla verifica. I tentativi automatici
riguardano soltanto i casi in cui la scrittura non è iniziata.

Gli eventi privi di collegamento locale sono ricercati e identificati anche
mediante la data di creazione del record. In caso di ambiguità non si procede
con un nuovo inserimento o una rimozione. Restano valide le decisioni esplicite
previste per i conflitti esterni e il divieto di intervento autonomo su Calendar
reale. [Copertura, procedura e limiti](COURSE_CALENDAR.md).

## D-166 — Recesso online della consulenza sonno, revisione in corso

Il committente approva una pagina semplice di recesso raggiungibile dalle
condizioni. La dichiarazione viene confermata in un secondo passaggio,
registrata prima delle email e resa disponibile tramite ricevuta scaricabile.
Un riferimento contrattuale non verificato non modifica la pratica: identità,
associazione al contratto e conteggio del rimborso richiedono verifica dello
Studio. Nessun rimborso, annullamento o intervento Calendar automatico.

Restano invariati PDF e tabelle economiche esistenti, compresi gli scaglioni
WhatsApp. La distinzione tra recesso legale, interruzione e prestazioni mancanti
è approvata ma la revisione dei termini non è conclusa. L’importo proporzionato
previsto per il recesso legale non è certificato dalle sole tabelle commerciali.
Il committente chiede di rinviare la copia immutabile delle condizioni alla
fine della conversazione. La raccolta dell’avvio anticipato nel questionario
è una proposta da definire, non un consenso dedotto dall’invio del questionario.

## D-167 — Scelta di avvio nel questionario e copie contrattuali sonno

Il committente approva le due opzioni non preselezionate nel questionario,
la revisione coerente dei termini e del PDF e la creazione delle copie
conservate. Il checkout mantiene la sola accettazione generale con collegamento
ai termini; la privacy resta distinta. La scelta di avvio è registrata insieme
al questionario, senza email di autorizzazione o interventi manuali di Selene.

Versione nuova: 21 dicembre 2026. Si distinguono recesso legale, interruzione
successiva e rimedi per prestazioni mancanti. Sono mantenuti scaglioni WhatsApp
e quote approvate; la quota di 50 € è collegata alla lavorazione del diario
quando l’avvio è consentito, salvi proporzionalità e diritti inderogabili.
Nessuna esclusione per assistenza sanitaria viene invocata.

I nuovi acquisti conservano testo integrale e PDF individuale; la dichiarazione
successiva ha una registrazione separata. Le copie già accettate non vengono
sovrascritte. Il vincolo richiesto dal committente per ogni futura modifica è
documentato in [SLEEP_TERMS.md](SLEEP_TERMS.md), fonte della procedura operativa.
Supera gli stati provvisori di D-166 su PDF, scelta e rinvio della copia.
Nessuna attivazione di gateway, migrazione operativa o pubblicazione implicita.

## D-168 — Ripristino del feed Behold nella homepage

- Data: 22 dicembre 2026.
- Decisione: ripristinare il widget Behold con feed ID `kyzqTRnF2F6aeX6HaeUS` e il loader già presente nel progetto.
- Motivo: il committente richiede di nuovo il feed Instagram aggiornato nella homepage.
- Conseguenze: Behold si connette al caricamento della homepage secondo la configurazione originale. I collegamenti esterni a Google Maps restano volontari; gli iframe Maps rimangono rimossi.
- Aggiornamento: supera per il feed Behold la rimozione dei caricamenti automatici descritta il 13 dicembre nella roadmap. La configurazione e gli altri servizi facoltativi non cambiano.

## D-169 — Riepilogo dell’avvio via email

Il 22 dicembre 2026 il committente sostituisce il download TXT di D-167 con
un’email alla famiglia dopo il primo salvataggio del questionario. Il riepilogo
riporta formula, data, ora, modalità di avvio, dichiarazione e versioni registrate.
Le risposte restano escluse. Lo Studio consulta la dichiarazione nella pratica.
Le condizioni del 22 dicembre aggiornano la consegna. Restano invariate le scelte
di avvio e le copie già accettate. Vedi [procedura sonno](SLEEP_TERMS.md).

## D-170 — Navigazione amministrativa della consulenza del sonno

La Dashboard Sonno è l’accesso alle funzioni dedicate alla consulenza del sonno.
«Call e offerte» accoglie sia le richieste operative sia lo storico delle call:
non serve una seconda voce «Archivio sonno». Il registro «Recessi sonno» è
raggiungibile dalla stessa dashboard. I documenti e le funzioni di conservazione
restano nelle schede dei percorsi. Vedi [Dashboard Sonno](DASHBOARD_SONNO.md#4-dashboard-sonno).

## D-171 — Origine del percorso e configurazione del diario

Il committente distingue la creazione di un percorso «extra sito» dal collegamento a una call prenotata e svolta sul sito. La call deve essere conclusa e il referente anagrafico verificato. Il collegamento di una call senza pagamento sul sito registra un percorso manuale: non implica acquisto né accettazione delle condizioni online. Dopo formula, provenienza e avvio, Selene configura le domande in sei sezioni. Per quelle a caselle la famiglia può selezionare più risposte tra le opzioni scelte dall’admin. Le domande e le opzioni del PDF del diario fornito il 28 dicembre 2026 orientano il catalogo iniziale; restano modificabili per il singolo percorso. Vedi [specifica della Dashboard Sonno](DASHBOARD_SONNO.md#4-dashboard-sonno).
