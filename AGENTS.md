# Studio Infermieristico — istruzioni per gli agenti

## Prima di intervenire

1. Leggere questo file integralmente.
2. Leggere [docs/README.md](docs/README.md) e i documenti pertinenti al compito.
3. Controllare `git status`, `git diff` e gli ultimi commit prima di modificare file.
4. Preservare le modifiche locali e non attribuite: non sovrascriverle, ripristinarle o includerle automaticamente nel proprio lavoro.
5. Fare domande solo quando una risposta può cambiare sostanzialmente il risultato o richiede nuova autorizzazione.

## Branch di lavoro — disposizione del 18 novembre 2026

- Lavorare esclusivamente su `codex/sito-completo` per finalizzare il sito con prenotazioni e pagamenti. Verificare il branch prima di modificare file.
- `main` resta il riferimento della vetrina pubblica: non modificarlo, unirvi il ramo di sviluppo o distribuirvi nuove versioni senza un nuovo ordine esplicito.
- In via ordinaria collaudare `PUBLIC_SITE_MODE=full` soltanto in locale o in un ambiente separato e protetto. Per l'eccezione temporanea sul servizio collegato al dominio seguire integralmente D-148 in `docs/DECISIONS.md` e `docs/OPERATIONS.md`.
- Lavorare sui pagamenti non autorizza incassi reali né l'attivazione dei gateway sul sito pubblico. Restano validi i vincoli su Calendar, dati reali, email e integrazioni live.
- Questa disposizione supera le precedenti autorizzazioni circoscritte di commit/push su `main` e deploy della vetrina. D-148 autorizza soltanto la sostituzione temporanea, protetta e a costo invariato descritta nei documenti operativi; al termine va ripristinata la vetrina.

## Fonti di verità

- Questo file: regole operative non negoziabili.
- [docs/PROJECT_BRIEF.md](docs/PROJECT_BRIEF.md): attività, pubblici, offerta, obiettivi e dati commerciali interni.
- [docs/BRAND_SYSTEM.md](docs/BRAND_SYSTEM.md): identità visiva e verbale.
- [docs/SITE_MAP_AND_FLOWS.md](docs/SITE_MAP_AND_FLOWS.md): gerarchie, route, CTA e comportamento dei flussi.
- [docs/ROADMAP.md](docs/ROADMAP.md): priorità e stato del progetto.
- [docs/DECISIONS.md](docs/DECISIONS.md): scelte approvate e relative motivazioni.
- [docs/CONTENT_AND_ASSETS.md](docs/CONTENT_AND_ASSETS.md): testi, fotografie e materiali.
- [docs/locandine.md](docs/locandine.md): istruzioni per locandine, PDF e materiali social.
- [docs/OPERATIONS.md](docs/OPERATIONS.md): ambienti, integrazioni, migrazioni e deploy.
- [README.md](README.md): installazione e comandi tecnici essenziali.

In caso di contraddizione, questo file prevale sulle altre fonti. Non duplicare una correzione in più documenti: aggiornare la fonte competente e collegarla dalle altre.

## Stack e architettura

- Python 3.14, Flask e Jinja2 con rendering server-side.
- SQLAlchemy ORM; SQLite locale e PostgreSQL tramite `DATABASE_URL`.
- Flask-Login, Flask-Mail, Flask-Limiter, Flask-Talisman e APScheduler.
- HTML, CSS e JavaScript vanilla; nessun framework frontend.
- Mantenere il codice PostgreSQL-ready ed evitare assunzioni SQLite-specific fuori dalle migrazioni una tantum.
- Evitare dipendenze non necessarie, SQL grezzo e architetture premature.
- Codice Python in inglese; interfaccia utente in italiano.
- Eccezione transitoria Pazienti 2.0: nomi di modelli, colonne e helper applicativi già introdotti dal cutover possono restare in italiano per compatibilità fino al refactor post-deploy; ogni nuovo modulo o API Python deve usare nomi inglesi.
- Preferire funzioni piccole, nomi chiari e commenti soltanto quando spiegano una decisione non evidente.

## Obiettivo e priorità di prodotto

Aggiornamento del 17 novembre 2026 (D-138): il committente riferisce che il sito è pubblico e richiede una vetrina parallela senza prenotazioni, con raccolta di interesse via email. Stato e limiti in `docs/ROADMAP.md`, comportamento temporaneo in `docs/SITE_MAP_AND_FLOWS.md`, attivazione in `docs/OPERATIONS.md`. Queste indicazioni sospendono temporaneamente i flussi di prenotazione pubblici descritti sotto; la versione completa resta per il collaudo privato, salvo l'eccezione temporanea D-148. Dominio principale invariato: `https://scstudioinfermieristico.it`. Lo stato con password D-131 resta storico; la pubblicazione della vetrina va verificata separatamente. Deploy e DNS restano passaggi espliciti.

Il sito è una vetrina autorevole con un gestionale commerciale leggero. Deve sostenere una crescita controllata e generare contatti qualificati.

Aggiornamento del 19 novembre 2026 (D-143), solo ramo completo: predisporre Nexi come unico pagamento per nuovi acquisti di corsi, laboratori e sonno, senza attivarlo. Il prezziario mancante verrà fornito in seguito; nessuna cifra va dedotta dal brief. Il riferimento al bonifico sottostante resta storico per i nuovi acquisti. Le regole di isolamento, divieto di incassi reali e separazione dalla vetrina restano vincolanti.

Gerarchia commerciale:

1. corsi in presenza, già validati;
2. consulenza del sonno infantile, da validare e lanciare a livello nazionale senza un limite anagrafico nel modulo di richiesta;
3. prestazioni infermieristiche, sempre accessibili e prenotabili ma visivamente secondarie.

Non trasformare la homepage in un catalogo e non lasciare che un solo servizio oscuri gli altri due livelli. Dal 20 ottobre 2026 la priorità è pubblicare sul dominio `scstudioinfermieristico.it` nel minor tempo possibile, chiudendo sicurezza, integrità e collaudi essenziali dei flussi esistenti. PayPal è sospeso fino a nuovo ordine; il sonno usa il bonifico con conferma manuale. Campagna, attivazione analytics, nuove funzioni e rifiniture estetiche non bloccanti seguono la stabilizzazione del dominio. Il checkpoint del 15 settembre resta storico. Consultare `docs/ROADMAP.md` e D-123 prima di ampliare l'ambito; deploy, DNS e GO restano passaggi espliciti.

## Design e UX

- Comunicare fiducia sanitaria, calore familiare e professionalità.
- S.C. Studio Infermieristico è la sede; per famiglie e neogenitori il riferimento umano è Selene.
- Usare il sistema definito in `docs/BRAND_SYSTEM.md` e i token presenti in `static/css/tokens.css`.
- Il salvia identitario è `#B1BBA5`; su questo fondo usare testo `#304438`, non bianco.
- Mantenere `Bricolage Grotesque` per i titoli e `Atkinson Hyperlegible` per testi e interfacce.
- Preferire fotografie reali di Selene, dello studio e delle attività. Se manca il materiale usare `static/img/placeholder.png` e registrarlo nell'inventario.
- Per locandine, PDF o materiali social leggere e applicare `docs/locandine.md` prima di creare il contenuto.
- Evitare stock generici, emoji decorative, motivi botanici, icone incoerenti, card tutte uguali e componenti duplicati.
- La linea rossa è una firma funzionale, non una decorazione da ripetere ovunque.
- Ogni schermata deve avere una priorità visiva e ogni sezione uno scopo: informare, rassicurare o guidare all'azione pertinente.
- Prima di creare colori, spaziature, ombre o componenti, verificare se esiste già uno stile equivalente.
- Usare i token alpha di `static/css/tokens.css` per ogni colore semitrasparente; non inserire `rgba()` letterali negli altri moduli CSS.
- Collocare ogni nuova regola nel modulo CSS competente; non creare sezioni `V2`, `V3` o nuovi stili in coda a un file non pertinente.
- Accessibilità obbligatoria: contrasto, focus, label, tastiera, target touch e leggibilità mobile.

## Testi e proof of value

- Usare testi concreti, rassicuranti e orientati a ciò che la persona ottiene, impara, osserva o fa dopo.
- Ogni pagina di conversione deve chiarire: per chi è, cosa offre, formato/durata, cosa succede dopo l'invio e prossima azione.
- Non promettere risultati garantiti, diagnosi, terapie, soluzioni magiche o serenità universale.
- Rendere visibili ruolo di Selene, iscrizione OPI Pescara, metodo e confini clinici.
- Usare i nomi approvati in `BRAND_SYSTEM.md` e `CONTENT_AND_ASSETS.md`.
- La landing `/consulenze-online` resta verticale sulla consulenza del sonno infantile. La call richiede obbligatoriamente l’età del bambino in mesi, senza fasce d’età o limiti anagrafici di ammissione (D-130). Non reinserire ciuccio, spannolinamento e routine generiche.
- `Consulenza mirata` riguarda una difficoltà circoscritta; `Percorso sonno personalizzato` è l'offerta principale quando più aspetti si influenzano.
- I prezzi non sono la leva principale del sito e i dati economici interni del brief non vanno pubblicati automaticamente.
- Usare soltanto testimonianze reali e autorizzate, senza alterarne il significato.

## Flussi da mantenere separati

- Prestazioni sanitarie: `/prenota`, con richiesta e conferma manuale.
- Corsi individuali: `/iscrizione-corsi`, collegati a date e capienza.
- Nessuna data/corso pieno: proposta della data successiva o richiesta di ricontatto.
- Aziende e gruppi: contatto diretto; non usare il form individuale.
- Appuntamenti a domicilio: contatto e valutazione manuale; non prenotazione diretta.
- Consulenza del sonno: landing, prenotazione breve dedicata e call gratuita; WhatsApp resta secondario per chi è indeciso e non sostituisce il calendario.
- Percorso nascita: open day pubblico e modulo completo privato non indicizzato.

WhatsApp è appropriato per persone indecise sulla call sonno, aziende/gruppi e assenza di date. Non deve sostituire un modulo specifico già disponibile.

La consulenza del sonno resta disponibile online a livello nazionale. Un eventuale limite geografico della campagna è una scelta tattica di spesa e non modifica pubblico, posizionamento o testi della landing.

Le regole dettagliate su stati, capienza, coppie, modifiche e conferme sono in `docs/SITE_MAP_AND_FLOWS.md`. Non modificarle implicitamente durante un intervento grafico.

## Moduli di prenotazione e fatturazione

Ogni nuovo modulo di prenotazione a pagamento, pubblico o amministrativo, deve rispettare il minimo di fatturazione di D-141 in [docs/DECISIONS.md](docs/DECISIONS.md#d-141--dati-per-la-fattura-nelle-prenotazioni-individuali). Riutilizzare i campi e la validazione di fatturazione comuni, verificare indirizzo obbligatorio, persistenza e accesso dal dettaglio admin.

## Dati, email e Calendar

- Per ogni modifica alle condizioni sonno, alle dichiarazioni di avvio o alla relativa copia PDF applicare obbligatoriamente [docs/SLEEP_TERMS.md](docs/SLEEP_TERMS.md): nuova versione e nuova copia archiviata, preservando integralmente copie e PDF già accettati. Non pubblicare né accettare nuovi acquisti con sorgente, archivio e PDF disallineati.

- Il salvataggio del dato principale ha priorità su email e sincronizzazioni.
- Se email o Google Calendar falliscono, non perdere prenotazione, iscrizione o corso.
- Registrare gli errori secondari in `RegistroEvento` e mostrare avvisi comprensibili in admin.
- Usare SQLAlchemy ORM e migrazioni esplicite per l'evoluzione dello schema.
- Prima di modificare modelli o stati, verificare route, template, email, Calendar, migrazioni e test coinvolti.
- Google Calendar resta il collante con Arzamed; gli eventi creati dal sito devono essere precisi e tracciabili.
- Vincolo operativo del committente del 20 ottobre 2026: gli agenti non devono creare, modificare, spostare o eliminare eventi su Calendar reale. I test autonomi devono usare integrazioni simulate. La pulizia dei dati del sito va effettuata solo sul database, con bersagli verificati e autorizzazione pertinente, mai attraverso route di annullamento o helper che sincronizzano Calendar. Il vincolo non autorizza a cambiare configurazione o comportamento delle integrazioni live.

## Sicurezza e privacy

- Variabili sensibili sempre in `.env` o nel secret manager, mai hardcoded.
- Non leggere, mostrare o committare `.env`, database reali, backup, URL iCal o JSON di account di servizio.
- Non inserire dati identificativi di pazienti, iscritti o minori nella documentazione, nei test o nei log.
- Mantenere CSRF sui form mutativi, rate limiting sulle route sensibili e protezione delle route admin.
- Le immagini con partecipanti e le testimonianze richiedono autorizzazione adeguata.
- Prima della produzione risolvere le attività P0 di sicurezza indicate nella roadmap.

## SEO e misurazione

- Un solo `h1` descrittivo per pagina; gerarchia `h2`/`h3` semantica.
- Mantenere titolo, meta description, canonical e Open Graph specifici.
- Mantenere `MedicalBusiness` per lo studio e `Service` per la consulenza del sonno.
- Aggiungere fonti affidabili quando si fanno affermazioni cliniche o di sicurezza.
- Le CTA principali devono avere `data-conversion` e distinguere corsi, call sonno, prestazioni e aziende.
- `static/js/conversion-tracking.js` non deve aggirare il consenso cookie.

## Checklist prima di concludere

- Controllare la gerarchia corsi/sonno/prestazioni e le CTA concorrenti.
- Per modifiche pubbliche verificare almeno 1440 px e 390 px: header, menu, immagini, form, sticky CTA, footer e overflow.
- Controllare contrasto, tastiera, focus, label, target touch e testi dinamici.
- Verificare palette, font, componenti e immagini rispetto al brand system.
- Verificare un solo `h1`, metadati e dati strutturati nelle pagine commerciali.
- Eseguire test pertinenti, `pytest` e `git diff --check`.
- Non considerare conclusa una modifica estetica importante senza controllo visivo desktop e mobile.
- Se cambia una scelta durevole, aggiornare `docs/DECISIONS.md`; se cambia lo stato, aggiornare `docs/ROADMAP.md`; se cambiano testi o immagini, aggiornare `docs/CONTENT_AND_ASSETS.md`.

## Comandi essenziali

```bash
source venv/bin/activate
pip install -r requirements.txt
python3 -m flask --app app run
pytest
git diff --check
```

Migrazioni, configurazione e deploy sono documentati in `docs/OPERATIONS.md`.
