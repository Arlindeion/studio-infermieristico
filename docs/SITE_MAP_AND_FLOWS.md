# Mappa del sito e flussi

## Eccezione temporanea: vetrina pubblica D-138

Con `PUBLIC_SITE_MODE=showcase` restano pubbliche le pagine informative, senza
date prenotabili, calendari di disponibilità, iscrizioni o checkout. Corsi:
modulo di interesse esistente anche in presenza di edizioni aperte, senza
riservare posti. Prestazioni e sonno: recapiti per ricontatto via email allo
studio, senza dati sanitari o informazioni sui minori. Anche i vecchi link
operativi sono bloccati lato server; le richieste aziendali restano contatti.
L'admin resta protetto e la versione completa rimane disponibile nella modalità
`full`, da collaudare in ambiente privato. Attivazione e limiti sono in
[OPERATIONS.md](OPERATIONS.md#vetrina-pubblica-parallela--17-novembre-2026-d-138).
I flussi completi descritti sotto si applicano alla modalità `full`.

Allineamento operativo: 22 ottobre 2026.

Priorità operative: [ROADMAP.md](ROADMAP.md), D-123 e D-130–D-132. Queste sono route pubbliche di prodotto, ma l'intero dominio è ancora protetto da password staging. Il lancio conserva i flussi; nuove funzioni e campagna seguono l'apertura esplicita al pubblico.

## Principio di architettura

Il sito è una vetrina autorevole con un retrobottega gestionale leggero. I percorsi non devono convergere tutti su WhatsApp o su un'unica prenotazione generica.

Le priorità commerciali sono:

1. corsi in presenza;
2. consulenza del sonno;
3. prestazioni infermieristiche, sempre accessibili ma secondarie nella gerarchia promozionale.

## Pagine pubbliche principali

| Route | Scopo | Azione principale |
|---|---|---|
| `/` | Presentare Selene, prova di fiducia e due pilastri | Scoprire i corsi o scegliere l'orario della call sonno |
| `/chi-sono` | Credenziali, metodo e volto umano | Scoprire corsi o consulenza del sonno; prestazioni come collegamento secondario |
| `/iscrizione-corsi` | Elenco delle tipologie di corso | Scegliere un corso |
| `/iscrizione-corsi/<corso_tipo>` | Data disponibile o raccolta interesse | Inviare la richiesta di iscrizione |
| `/iscrizione-corsi/interesse` | Raccogliere l'interesse quando non ci sono date future | Scegliere una tematica e chiedere di essere ricontattati |
| `/corso-accompagnamento-nascita` | Presentare il percorso con cinque professionisti | Iscriversi all'open day disponibile |
| `/iscrizione-accompagnamento/<slug>` | Modulo privato del percorso completo | Confermare l'iscrizione al percorso |
| `/consulenze-online` | Landing nazionale sul sonno infantile | Scegliere l'orario della call gratuita |
| `/prenota-call-sonno` | Prenotazione breve della call gratuita | Riservare provvisoriamente uno slot |
| `/condizioni-consulenza-sonno` | Condizioni pubbliche e versionate del servizio | Tornare alla proposta privata aperta in un’altra scheda |
| `/offerta-sonno/<token>` | Proposta privata valida sette giorni | Scegliere formula, accettare le condizioni e indicare il pagamento |
| `/questionario-sonno/<token>` | Questionario privato inviato dopo la conferma del pagamento | Avviare la preparazione della consulenza nei tempi accettati |
| `/prestazioni-infermieristiche` | Spiegare le prestazioni in studio | Accedere alla prenotazione sanitaria |
| `/prenota` | Prenotare una prestazione sanitaria | Inviare una richiesta di appuntamento |
| `/da-dove-parto` | Orientare senza diagnosi né raccolta dati | Aprire uno dei percorsi pubblici, mantenendo visibili le alternative |
| `/aziende-e-gruppi` | Raccogliere una richiesta organizzativa separata | Inviare contesto, partecipanti, sede e periodo da qualificare |
| `/faq` | Rimuovere dubbi senza moltiplicare CTA | Proseguire nel flusso appropriato |
| `/privacy` | Informativa sul trattamento dei dati | Nessuna CTA commerciale |
| `/condizioni-iscrizione-corsi` | Condizioni applicabili alle iscrizioni ai corsi con pagamento in presenza | Tornare al modulo di iscrizione aperto in un’altra scheda |

La bozza dedicata a eventuali servizi dopo la nascita non appartiene al perimetro pubblico attuale: non ha una route, non compare nella navigazione e non deve essere indicizzata finché l'offerta non sarà definita e approvata.

Le pagine di conferma devono spiegare cosa è stato registrato e cosa succede dopo, senza far credere che una richiesta sia già confermata quando richiede verifica manuale. Dopo il messaggio di esito devono offrire almeno un ritorno alla homepage o al percorso pertinente.

## Gerarchia della homepage

Ordine da mantenere salvo decisione esplicita:

1. Hero con Selene, una promessa e massimo due CTA: `Scopri i corsi` e `Scegli l’orario della call`.
2. Corsi in presenza, organizzati nelle famiglie `Sicurezza` e `Nascita e crescita`.
3. Consulenza del sonno.
4. Prossime date, in una scena autonoma soltanto quando il calendario contiene date future non annullate; altrimenti la raccolta di interesse chiude la scena corsi.
5. Corso di accompagnamento alla nascita con fotografia e firma continua dei cinque professionisti.
6. Metodo di Selene e una testimonianza reale autorizzata, riuniti nella stessa sequenza.
7. Feed Instagram come prova secondaria delle attività reali, con collegamento diretto al profilo.
8. Scelta finale asimmetrica: corsi come percorso dominante e consulenza del sonno come secondo pilastro.
9. Prestazioni infermieristiche in una riga secondaria prima del footer naturale.

La homepage non deve diventare un catalogo né ripetere gli stessi percorsi nel hero e nella sezione immediatamente successiva.

### Comportamento dello scroll e dei passaggi

- Da 1024 px di larghezza e 640 px di altezza, con movimento non ridotto, ogni scena della homepage occupa un solo viewport sotto l'header e non contiene scroll interno.
- Su mobile, sotto una delle due soglie, con `prefers-reduced-motion` o senza JavaScript, la homepage conserva lo scroll libero e tutti i contenuti restano raggiungibili.
- Le pagine interne non usano snap: le pagine narrative hanno avanzamento di lettura ed entrate discrete, i moduli una regia quieta e le conferme una composizione di esito.
- I link tra pagine pubbliche dello stesso sito usano una transizione orizzontale progressiva; il ritorno alla homepage procede nella direzione opposta. Link esterni, area admin, movimento ridotto e ancore nella stessa pagina mantengono il comportamento nativo.
- Se un collegamento contiene un'ancora verso un'altra pagina, anteprima animata e pagina definitiva devono mostrare lo stesso punto, senza passare prima dalla parte superiore della destinazione.

## Flusso corsi individuali

D-144: le accettazioni di BLSD, laboratori e disostruzione collegano rispettivamente
`/condizioni-blsd`, `/condizioni-laboratori` e `/condizioni-disostruzione`.
Il testo di partenza è identico alle condizioni generali; ogni documento ha una
fonte indipendente per le successive revisioni. Le nuove richieste conservano
identificativo del documento, versione, testo e istante di accettazione. Open day
e percorso nascita mantengono le condizioni generali; sonno mantiene la propria
pagina esistente. Nessuna modifica a prezzi o regole economiche da questa separazione.

Aggiornamento D-143 per il ramo completo: nuovi acquisti soltanto tramite Nexi,
conferma e nominativo nell'edizione dopo il pagamento verificato. BLSD, laboratori
e percorso nascita privato richiedono quota e percentuale online per edizione,
inizialmente vuote. Disostruzione mantiene l'acconto del 50%. Sonno: pagamento
integrale dopo la call gratuita, fatturazione comune e questionario dopo la verifica.
Open day gratuiti, interesse e lista d'attesa restano senza pagamento. Le descrizioni
di bonifico e conferma manuale sottostanti restano storiche o riferite ai casi senza
acquisto online. [Predisposizione senza attivazione](OPERATIONS.md#predisposizione-nexi-per-il-sito-completo--d-143).

```text
Homepage/pagina corsi
  → se esistono date: scelta tipologia → data → modulo di iscrizione
  → se le date esistono ma non sono compatibili: modulo minimo con tematica preselezionata → ricontatto
  → se non esistono date: modulo minimo condiviso (tematica preselezionata nella pagina corso) → ricontatto
  → disostruzione con Nexi: richiesta salvata → acconto 50% verificato
    → iscrizione confermata + nominativo nella scheda corso → email al partecipante
  → altri casi: richiesta salvata + notifica allo studio
    → conferma admin → mail di conferma al partecipante
  → annullamento o spostamento → relativa comunicazione al partecipante
```

- Senza pagamento online l'iscrizione resta una richiesta fino alla conferma admin. Per disostruzione con Nexi, il nuovo percorso D-135 conferma automaticamente soltanto dopo l'acconto verificato; il collaudo usa la copia temporanea oppure lo staging protetto con attivazione esplicita D-136. Non abilita carte reali.
- Ogni modulo che invia una richiesta di iscrizione a un corso, compresi open day e percorso nascita privato, richiede l’accettazione esplicita delle `Condizioni di iscrizione ai corsi`; il collegamento apre `/condizioni-iscrizione-corsi` in una nuova scheda. La sola raccolta di interesse e i flussi sonno non usano questa accettazione. La pratica salva versione e istante dell’accettazione.
- D-137: disostruzione usa una sola spunta obbligatoria per condizioni, finalità informativa e assenza di certificazioni professionali. La privacy è fornita mediante nota con link, senza checkbox e senza dichiarazioni sanitarie. Una seconda spunta esclusivamente facoltativa abilita l'uso dei recapiti e dell'eventuale età del bambino per proposte di futuri laboratori via email o WhatsApp; non incide su iscrizione o pagamento. Il server non conserva l'età senza opt-in e non raccoglie il nome del bambino. La revoca da admin rimuove l'età e disattiva il consenso, senza modificare il corso. Evidenze di informativa fornita e consenso facoltativo restano distinte dalla presa visione esplicita dei flussi precedenti.
- Nei flussi senza pagamento online la pagina successiva all’invio chiarisce che il posto non è confermato: l’alert iniziale va soltanto allo studio e la prima mail al partecipante parte quando l’admin imposta `Confermato`. Nel flusso Nexi disostruzione, l'esito chiarisce invece se l'acconto è stato verificato e il posto confermato; l'email parte dopo il salvataggio della conferma. Notifiche e ritorni ripetuti non reinviano la comunicazione. L'edizione effettiva è indicata senza la precedente dicitura `lista d’attesa`. Le persone ancora in `Lista attesa` o `Invitato` non ricevono comunicazioni email: vengono contattate telefonicamente. Negli altri stati, annullamento e spostamento inviano il relativo aggiornamento dopo il salvataggio locale.
- Una richiesta che entra in `Lista attesa` crea e collega subito la scheda paziente, pur restando senza posto confermato e senza email al partecipante. Le altre richieste restano senza anagrafica fino alla conferma: automatica dopo l'acconto Nexi disostruzione oppure manuale negli altri casi. Se il codice fiscale corrisponde esattamente a una scheda esistente, il sistema la riutilizza; telefono ed email restano corrispondenze deboli e non causano unione automatica. Un conflitto anagrafico dopo l'acconto richiede verifica e non genera conferme automatiche.
- Quando l’iscrizione viene collegata alla scheda paziente, la presa visione dell’informativa della richiesta viene registrata nello storico con stato, data e riferimento alla specifica iscrizione. Un inserimento amministrativo senza evidenza selezionata resta esplicitamente `Non registrato`.
- Il modulo pubblico di disostruzione con date aperte raccoglie una spunta facoltativa per fotografare il solo partecipante principale maggiorenne durante il corso, per uso didattico interno (D-142). Per altri soggetti, finalità o canali si usa la procedura individuale. Sono registrate nella scheda dell’iscrizione separatamente per ogni adulto o minore, con finalità, canali, data, versione dell’informativa e revoca. Per un minore servono i nominativi di entrambi gli esercenti la responsabilità genitoriale oppure la dichiarazione di responsabilità esclusiva; un adulto non può autorizzare l’uso delle immagini di un altro adulto.
- Quando l’admin imposta un’intera edizione di corso o laboratorio su `Annullato`, sia dal modulo di modifica sia tramite `Archivia`, il sistema salva prima lo stato, rimuove l’evento Calendar e avvisa via email soltanto i partecipanti confermati e non archiviati. Indirizzi mancanti o invii falliti restano visibili all’admin e non ripristinano l’edizione; salvare di nuovo lo stesso stato o ripetere l’archiviazione non reinvia le comunicazioni.
- Le iscrizioni di coppia valgono due posti, salvo il percorso nascita completo dove la coppia vale un posto. Ogni edizione ha una capienza nominale configurabile. Finché il totale è inferiore a tale capienza, una coppia può prendere l’ultimo posto e portare il totale a `capienza + 1`; raggiunta la capienza nominale, il sito non accetta altre iscrizioni automatiche.
- D-135 sostituisce il nuovo acquisto D-134: quote totali 34/60 €, acconti Nexi 17/30 €, saldi in presenza 17/30 €. Notifica autenticata e lettura indipendente verificano il pagamento; conferma, collegamento anagrafico e riferimento sono salvati prima dell'email. Ricontatti e lista d'attesa non aprono la cassa. Un fallimento o una sola autorizzazione non confermano il posto; le richieste non pagate restano nella gestione manuale, senza nuove scadenze o cancellazioni automatiche. Gli ordini storici a quota intera mantengono condizioni e gestione precedenti. Procedura e limiti in [NEXI_SANDBOX.md](NEXI_SANDBOX.md); condizioni versionate in `course_terms.py`.
- Per BLS-D e Baby First Aid, lo studio inserisce manualmente un adulto per scheda, con quota e gestione della rinuncia individuali. Il modulo pubblico consente un unico pagamento per più adulti.
- Le date piene restano selezionabili come lista d’attesa. Quando si libera capienza, il sistema crea per la prima richiesta compatibile un’attività amministrativa di contatto telefonico; non cambia automaticamente lo stato e non invia email. L’admin può inserire partecipanti oltre il limite online soltanto confermando l’eccezione e registrandone il motivo.
- La modifica di titolo, data, ora o luogo di un’edizione viene sempre salvata e sincronizzata con Calendar, anche se l’admin non seleziona l’invio delle comunicazioni. L’opzione email è indipendente dal salvataggio ed esclude sempre le persone in lista d’attesa.
- Nei moduli di iscrizione la scelta mostra soltanto data e ora; il luogo dell’edizione compare in un campo non modificabile e si aggiorna con la data selezionata. `Nessuna data è compatibile con le tue esigenze?` resta un’azione separata dal menu delle date e apre il modulo minimo di ricontatto con la tematica già selezionata.
- Se il server rifiuta un dato, il modulo resta il punto visibile della pagina: il messaggio viene mostrato al suo interno, il campo da correggere riceve evidenza e focus e i valori già inseriti restano disponibili. Nel corso di disostruzione i dati del secondo partecipante compaiono soltanto scegliendo `Coppia`; il nome è obbligatorio, il codice fiscale resta facoltativo.
- Quando la homepage non mostra date future, `Lascia il tuo interesse` apre direttamente il modulo unico. Le opzioni sono disostruzione pediatrica e tagli sicuri, BLSD, accompagnamento alla nascita, laboratori per l'infanzia e gioco e sviluppo. Il modulo raccoglie soltanto nome, telefono, email facoltativa, tematica, note facoltative e presa visione dell’informativa; non richiede i dati amministrativi necessari a una vera iscrizione.
- D-130, distribuita in `3fe6033`: senza date tutte e quattro le pagine corso includono lo stesso modulo minimo con tematica preselezionata e invio a `/iscrizione-corsi/interesse`. Nessuna accettazione d’iscrizione, dato sanitario o CF. Il server tratta anche vecchi invii alle pagine corso senza date come ricontatti, ignorando i dati amministrativi/sanitari aggiuntivi; zero posti e nessuna anagrafica creata. Con date disponibili restano i moduli e i consensi completi.
- Le tipologie corso usano stati `Aperto`, `Completo`, `Chiuso`, `Annullato`, `Concluso`.

Dal dettaglio dell’edizione l’admin può aggiungere un iscritto e indicare «Acconto saldato», «Pagamento già effettuato» o «Pagamento il giorno del corso». Il posto è confermato. Due giorni prima della data i confermati ricevono un promemoria. Nel BLS-D il riepilogo richiede la fototessera via WhatsApp e il promemoria suggerisce abiti comodi. L’admin può allegare la foto e stampare il modulo individuale o tutti i confermati.

Nel tipo «Laboratorio di svezzamento» il modulo raccoglie età in mesi, stato e tipo di svezzamento, allergie e dichiarazione del genitore. I dettagli sono consultabili nella pratica amministrativa. La data resta nel catalogo dei laboratori per l’infanzia.

## Flusso corso di accompagnamento alla nascita

Il percorso ha due livelli distinti.

### Open day pubblico

```text
Pagina prima della nascita
  → data open day
  → modulo pubblico
  → richiesta salvata
  → incontro conoscitivo
```

L'open day serve sia alla famiglia per conoscere i professionisti sia al gruppo di lavoro per conoscere la famiglia.

### Percorso completo 9+1

In «Nuovo corso», «Accompagnamento alla nascita · percorso 9+1» crea un calendario amministrativo. Per ogni appuntamento si indicano data, inizio, fine e sede. Il primo gruppo di nove comprende la collaborazione con la libreria. Il decimo appuntamento si tiene in farmacia. Il calendario blocca gli intervalli in agenda anche in attesa della sincronizzazione esterna.

L’iscrizione si gestisce fuori dal sito. Un elenco modificabile di sole email alimenta i promemoria individuali di ciascun incontro. I vecchi link privati rimandano alla pagina informativa. In «Nuovo corso», «Open day nascita» crea invece una data gratuita con modulo pubblico raggiungibile da `/corsi`.

## Flusso consulenza del sonno

```text
Homepage, CTA `Scopri la consulenza`
  → `/consulenze-online#formule`
  → confronto diretto tra le tre formule
  → scelta dell'orario della call gratuita

Campagna/condivisione
  → landing sul sonno infantile
  → prenotazione breve della call gratuita
  → slot riservato subito come In attesa su database e Calendar
  → conferma oppure accordo telefonico e modifica entro il giorno lavorativo successivo
  → call conoscitiva di circa 20 minuti
  → scelta condivisa della formula
  → proposta privata valida sette giorni, revocabile e rigenerabile
  → scelta della formula, accettazione delle condizioni e pagamento
  → conferma manuale del pagamento e invio immediato del questionario
  → consulenza mirata, percorso personalizzato oppure percorso con affiancamento
```

- La landing deve essere verticale sul sonno e pronta per traffico freddo nazionale.
- La CTA `Scopri la consulenza` dello snap sonno ha funzione informativa e apre `#formule`; `Prima parliamone` e le CTA `Scegli l’orario della call` portano invece alla prenotazione.
- Deve chiarire problemi osservabili, metodo, formule, confini clinici, FAQ e passo successivo senza introdurre fasce anagrafiche.
- `Consulenza mirata`: una difficoltà circoscritta.
- `Percorso sonno personalizzato`: tre call da 60-75 minuti e diario quando più aspetti si influenzano; durata prevista 60 giorni e chiusura entro 75.
- `Percorso sonno con affiancamento`: stesso percorso con WhatsApp per 60 giorni, massimo tre confronti raggruppati a settimana dal lunedì al venerdì e risposta entro il giorno lavorativo successivo.
- I prezzi di lancio 75 €, 200 € e 320 € sono visibili prima della prenotazione; la call aiuta a scegliere, non nasconde il costo.
- Il pagamento avviene dopo la call gratuita tramite proposta privata valida sette giorni. I metodi approvati del sito completo sono quelli di D-156: Nexi per la mirata, Nexi o PayPal per i percorsi quando configurati e collaudati; la vetrina non abilita acquisti. La presenza di link legacy non attiva da sola un gateway.
- Selene mantiene la decisione finale sull'appropriatezza del servizio prima dell'invio del collegamento di pagamento.
- Una persona diversa dal genitore può regalare il servizio, ma non accetta il contratto al posto della famiglia. Prima dell'avvio firma un genitore o tutore, dichiarando responsabilità genitoriale o tutela e, se la responsabilità è condivisa, informazione e consenso dell'altro genitore; in caso di affido esclusivo dichiara l'esistenza del relativo provvedimento.
- La prima data pubblica selezionabile è il giorno disponibile successivo; le call sono disponibili dal lunedì al sabato negli spazi liberi.
- Lo slot tecnico dura 30 minuti: circa 20 minuti di call e 10 minuti di margine operativo. Tutti i controlli di disponibilità e gli eventi Calendar usano l'intero blocco.
- Ogni conflitto con prestazioni, corsi, call, eventi manuali o Arzamed/Google Calendar rende lo slot non prenotabile.
- Lo stato `In attesa` blocca immediatamente lo slot ma non equivale a conferma. La pagina e l'email devono dirlo senza ambiguità.
- Se l'orario cambia, Selene può concordarlo direttamente oppure inviare dall’admin una proposta modificabile via email. Il link dura 48 ore, ricontrolla lo slot al momento dell’accettazione e conferma solo se resta libero.
- Prima della call vengono richiesti contatti, età del bambino in mesi obbligatoria (senza limite anagrafico di ammissione), ruolo di genitore/tutore, difficoltà e durata, obiettivo facoltativo del contatto, presa visione dei prezzi, conferma del confine educativo e slot. Non viene richiesto il diario. L’età obbligatoria è confermata dal committente il 22 ottobre 2026 (D-130).
- Il questionario completo viene inviato immediatamente dopo la conferma del pagamento. È ospitato sul sito, non indicizzato e protetto da token personale non prevedibile. Se non è stato richiesto l’avvio anticipato, la compilazione non autorizza analisi o lavoro professionale prima del quattordicesimo giorno dalla conferma del pagamento.
- WhatsApp resta il canale secondario per chi è indeciso, non sostituisce la prenotazione dedicata.
- Conferme e promemoria automatici vengono inviati esclusivamente via email; WhatsApp resta un contatto umano contestuale e non fa parte dell'automazione della prenotazione.
- La consulenza non formula diagnosi, non prescrive terapie e non sostituisce il pediatra.

### Pagamenti, modifiche e rimborsi delle consulenze sonno

- Consulenza mirata: 75 € con pagamento integrale.
- Percorso personalizzato: 200 € con pagamento integrale.
- Percorso con affiancamento: 320 € con pagamento integrale, di cui 200 € per il percorso e 120 € per il supporto WhatsApp.
- Prima del pagamento viene raccolta l’accettazione generale delle condizioni versionate. All’invio del questionario, entro i 14 giorni, la famiglia sceglie tra avvio anticipato e attesa della scadenza, senza opzioni preselezionate e con privacy separata. Dopo la scadenza non serve una richiesta anticipata. Copie di contratto e dichiarazione, PDF e riepilogo via email dopo il questionario seguono [SLEEP_TERMS.md](SLEEP_TERMS.md). L’attesa mantiene il rimborso integrale entro il termine; l’avvio consentito porta il diario in lavorazione, senza equiparare il questionario alla completa esecuzione del percorso (D-167).
- Cancellazione o riprogrammazione gratuita entro la scadenza: per una call del lunedì entro venerdì alle 18; per martedì-sabato almeno 24 ore prima; se la scadenza cade in un festivo, entro le 18 dell'ultimo giorno lavorativo precedente.
- Cancellazione tardiva: penale del 50%. Riprogrammazione tardiva: penale del 50%. No-show: perdita dell'intera quota relativa all'appuntamento.
- È concesso un solo spostamento; un ulteriore spostamento comporta la perdita della quota, salvo indisponibilità di Selene.
- Se Selene non è disponibile, la famiglia sceglie tra riprogrammazione e rimborso integrale della parte non erogata.
- Se il percorso da 200 € viene interrotto, il rimborso residuo è: 200 € prima dell’inizio del lavoro; 150 € con diario elaborato e prima call non svolta; 100 € dopo prima call e diario; 50 € dopo seconda call e diario; zero dopo la terza call.
- Per l’affiancamento si aggiunge il rimborso residuo del supporto WhatsApp: 120 € se non attivato; 90 € nei giorni 1-15; 60 € nei giorni 16-30; 30 € nei giorni 31-45; zero nei giorni 46-60.
- La terza call del percorso deve svolgersi entro 75 giorni dall’invio del questionario compilato; l’attesa precedente alla compilazione non è imputabile allo Studio.

### Percorso dalla campagna

```text
Annuncio o contenuto social
  → `/consulenze-online`
  → `Scegli l’orario della call`
  → `/prenota-call-sonno`
  → slot provvisorio e successiva conferma
```

- La campagna iniziale dura tre mesi e promuove il servizio senza fasce anagrafiche e senza creare una diversa offerta per ogni creatività.
- Ogni annuncio può partire da una difficoltà osservabile, come addormentamento, risvegli o pisolini, ma deve rimandare alla stessa landing e allo stesso flusso.
- Un eventuale targeting limitato ad Abruzzo e regioni confinanti serve solo a controllare la spesa: la pagina, l'idoneità e l'erogazione online restano nazionali.
- WhatsApp può aiutare chi non è pronto a prenotare, ma non compete visivamente con la CTA principale.

## Flusso prestazioni sanitarie

```text
Pagina prestazioni
  → `/prenota`
  → scelta servizio/data/orario
  → richiesta salvata come In attesa
  → conferma manuale
  → sincronizzazione Calendar ed email
```

- Le prestazioni sanitarie non condividono il form con corsi o consulenze.
- Al passaggio admin a `Confermato`, una richiesta di appuntamento non ancora collegata crea automaticamente una nuova scheda paziente con nome, telefono ed email del modulo. Telefono ed email uguali a un’altra anagrafica producono soltanto un possibile duplicato: non autorizzano un’unione automatica.
- Nel modulo admin «Nuovo appuntamento», scegliendo «Nuova persona», il codice fiscale è facoltativo. Se compilato, viene normalizzato e salvato subito nella nuova scheda da verificare, nella stessa transazione dell’appuntamento in attesa. Un CF già presente in un’anagrafica attiva richiede di selezionare la persona esistente; corrispondenze multiple richiedono verifica manuale. Senza CF resta la creazione alla conferma. Il campo è nascosto e disabilitato per una persona esistente e il server ne ignora eventuali invii: le correzioni si effettuano nella scheda paziente. Il CF non viene copiato nelle note dell’appuntamento, nelle email o in Calendar (D-140).
- La richiesta pubblica conserva la presa visione dell’informativa privacy, senza presentarla come consenso alla cura. Quando l’appuntamento viene collegato a un paziente, la scheda mostra stato, data e appuntamento di origine. Un appuntamento inserito dall’admin registra la presa visione soltanto se l’operatore seleziona esplicitamente il relativo controllo; in assenza di evidenza lo stato resta `Non registrata`.
- Ogni richiesta pubblica blocca inizialmente 30 minuti. Prima della conferma
  Selene indica nell'admin la durata effettiva, come avviene in Arzamed; il
  database e l'evento Google Calendar conservano quindi l'intero intervallo.
  Una durata che supera l'orario di apertura o si sovrappone a un altro impegno
  non può essere confermata.
- Gli appuntamenti a domicilio non sono prenotabili direttamente: richiedono contatto e valutazione di zona e fattibilità.
- La modifica di un appuntamento deve riportarlo a `In attesa` e notificare lo studio.
- Regola desiderata per modifica/annullamento: fino a 24 ore prima da martedì a sabato; per il lunedì entro il sabato precedente alle 12:00.

## Flusso aziende e gruppi

```text
Pagina corso o quiz
  → `/aziende-e-gruppi`
  → richiesta salvata + conferma di ricezione
  → attività di qualificazione entro il prossimo giorno lavorativo
  → stato Contattata/Qualificata + nuova attività
  → proposta email tracciata + ricontatto
  → conferma
  → corso riservato in agenda e Google Calendar
```

Le aziende non devono utilizzare il form individuale. Il modulo non conferma data, disponibilità o preventivo. Il corso generato ha stato `Chiuso`: è operativo nell’admin e su Calendar, ma non compare tra le date pubbliche. WhatsApp resta un contatto secondario contestuale.

Il quiz `Da dove parto?` funziona interamente nel browser, non salva né invia le risposte, non raccoglie dati sanitari e non sostituisce una valutazione clinica. Il risultato suggerisce un ingresso già approvato; corsi, sonno, prestazioni e aziende restano sempre raggiungibili.

## Uso di WhatsApp

WhatsApp è appropriato per:

- genitori indecisi sulla call sonno;
- aziende e gruppi;
- persone che non trovano una data adatta.

Non deve diventare un widget indistinto o sostituire un modulo specifico già disponibile.

## Flusso amministrativo

```text
Agenda giorno/settimana/mese
  → richiesta urgente o impegno
  → scheda pratica
  → prossima azione, note e scadenza
  → conferma, proposta, iscrizione o chiusura
  → email tracciata e sincronizzazione Calendar
  → riconciliazione delle anomalie
```

- Le richieste pubbliche scadono di norma alle 18 del giorno lavorativo successivo; se non vengono gestite restano bloccanti, diventano urgenti e generano un’attività.
- Aprire un corso dall’agenda o usare `Vedi iscritti` nella panoramica porta alla scheda dell’edizione con la lista dei partecipanti come prima sezione operativa; modifica, duplicazione e unione restano successive.
- Arzamed resta l’autorità operativa per i suoi appuntamenti; Google Calendar è il ponte. Gli eventi esterni sono mostrati con titolo e orario, ma non vengono importati come pratiche né arricchiti con dati clinici.
- La ricerca admin consulta automaticamente anche Calendar e dichiara che il testo integrale inserito viene trasmesso a Google. Nella scheda paziente la lettura dello storico esterno parte invece solo dal comando `Cerca eventi su Calendar`: nome e cognome producono candidati, non collegamenti. Soltanto una conferma manuale e registrata inserisce il riferimento tecnico nello storico; un rifiuto resta memorizzato per quel paziente. Titolo, data e orario vengono letti da Calendar, mentre descrizioni e note non sono mostrate né copiate nel database. Vedi D-122.
- Modifiche o cancellazioni esterne di eventi collegati non riscrivono il database. Dopo una breve finestra di freschezza, l’ingresso in `/admin` anticipa la riconciliazione oraria senza bloccare la pagina se Google è indisponibile. Gli stati `difforme` ed `eliminato_esternamente` producono un modal prioritario e un banner persistente: `Decidi dopo` vale soltanto per la sessione e non chiude l’anomalia.
- Una modifica temporale di un appuntamento o di una call richiede `Conferma dati del sito` oppure `Accetta data e orario Calendar`; la seconda azione ricontrolla disponibilità e regole, registra prima/dopo nell’audit e invia la comunicazione di spostamento. I titoli Calendar non vengono interpretati per modificare automaticamente dati anagrafici, prestazioni o contenuti sanitari.
- Un evento eliminato richiede `Ripristina su Calendar`, con nuovo `google_event_id` e senza nuova email, oppure il normale annullamento della pratica con email. `Segna risolto`, sincronizzazione in blocco e autoretry restano esclusi per i conflitti umani.
- Il lancio usa un account singolo. Le pratiche si chiudono o si archiviano e restano disponibili per il relativo periodo di conservazione; alla scadenza il job privacy rimuove o anonimizza dati identificativi, email e dettagli operativi secondo i termini descritti in `OPERATIONS.md`, mantenendo soltanto riepiloghi non identificativi ed evidenze che devono restare conservate.

## SEO e autorevolezza

- Un solo `h1` descrittivo per pagina.
- Titolo, meta description, canonical e Open Graph specifici.
- Dati strutturati `MedicalBusiness` per la sede e `Service` per il sonno.
- Ruolo di Selene, iscrizione OPI Pescara, sede e contatti visibili.
- Fonti affidabili quando vengono fatte affermazioni cliniche o di sicurezza.
- Il titolo breve della homepage nella scheda browser è `S.C. Studio Infermieristico`.

## Misurazione delle conversioni

Le CTA principali devono avere `data-conversion`. Distinguere almeno:

- corsi;
- call sonno;
- prestazioni;
- aziende/gruppi.

`static/js/conversion-tracking.js` invia eventi solo quando la scelta salvata è
`accepted` e GA4 è disponibile. Il rifiuto o la revoca aggiornano Consent Mode a
`denied`, interrompono gli eventi di conversione e rimuovono i cookie Analytics
del dominio senza toccare gli altri cookie. Prima di una campagna verificare la
coerenza tra annuncio, landing, evento, messaggio/modulo e gestione del contatto.

## Evoluzioni previste

- Prenotazione e pagamento dedicati alle consulenze.
- Landing verticali per campagne specifiche: sonno infantile, disostruzione, open day nascita.
- Pagamenti online e rateizzazione soltanto dopo stabilità dei flussi e nuova decisione. PayPal resta sospeso fino a nuovo ordine, non si attiva automaticamente dopo il lancio.

## Dati per la fattura nelle prenotazioni

Nelle prenotazioni individuali a pagamento di corsi, laboratori e prestazioni, la sezione «Dati per la fattura» identifica il destinatario della fattura. È distinta dai dati della persona che partecipa o riceve la prestazione. Lo studio la consulta nel dettaglio amministrativo della pratica. La regola si applica anche ai prossimi moduli e agli inserimenti manuali. Minimo richiesto ed esclusioni in [D-141](DECISIONS.md#d-141--dati-per-la-fattura-nelle-prenotazioni-individuali).

## Laboratorio di svezzamento e ricontatti nel sito completo

Da Corsi → Laboratori per l’infanzia → Laboratorio di svezzamento si raggiunge `/iscrizione-corsi/svezzamento`. La pagina propone le edizioni di svezzamento con posti disponibili. Quando mancano posti propone la richiesta di ricontatto con il laboratorio già selezionato.

Nel dettaglio amministrativo Selene può precisare il laboratorio per una richiesta generica, registrare un tentativo senza risposta e consultare lo storico. Gli esiti «Non più interessata» e «Iscritto» chiudono la richiesta. «Conferma interesse per altra data» la mantiene nell’elenco dedicato. Per una nuova iscrizione si verificano i dati precompilati prima di confermare.

Dal 13 dicembre 2026, i nuovi moduli pubblici e manuali distinguono uno/due adulti
e uno/due bambini, secondo [D-151](DECISIONS.md#d-151--svezzamento-famiglie-capienza-e-riduzioni).
Ogni bambino ha una sezione numerata per età, svezzamento e allergie; il secondo
non viene validato o inviato quando non partecipa. Consenso e dichiarazione
coprono i bambini iscritti. Gli adulti non consumano posti; i bambini occupano
uno o due posti, con massimo otto anche per admin, spostamenti e fusioni.

Nel dettaglio iscrizione, «Riduci la composizione familiare» consente solo di
togliere adulti o bambini presenti. Si sceglie quale bambino rimane per preservare
le sue informazioni; la rinuncia totale usa il flusso di disdetta esistente.
Quota e saldo attuali restano separati da ordine Nexi, condizioni e dichiarazioni
originali. Lo storico registra composizione precedente, nuova quota, preavviso
e credito oppure acconto eccedente perso. Gli aggiornamenti delle allergie sono
separati per bambino e non riscrivono le dichiarazioni originali.

Solo l’acconto effettivamente versato può produrre credito. Una lista d’attesa
o «Pagamento il giorno del corso» non costituisce un versamento. L’admin può
applicare il credito una sola volta al saldo di una prenotazione confermata
della stessa anagrafica nell’edizione immediatamente successiva non annullata;
non si saltano edizioni piene, concluse o non frequentate. Se la prossima data
non esiste ancora, il credito resta in attesa. È disponibile l’azione esplicita
«Segna credito perso» per rinuncia o mancata partecipazione alla data di recupero.
Un credito ricevuto sul saldo non diventa un nuovo acconto versato da riportare
a un’edizione ulteriore.

Se la quota era già pagata interamente, l’eventuale eccedenza del saldo è
segnalata per verifica amministrativa, distinta dall’eccedenza di acconto di
D-151. Non vengono decisi né eseguiti rimborsi automatici per tale eccedenza.
Le prenotazioni prive del nuovo contratto familiare restano consultabili e
gestibili con le condizioni originali, senza riduzione automatica del prezzo.

## Verifiche amministrative dopo la revisione — D-157

I recapiti delle nuove pratiche restano la fotografia di quanto ricevuto. Se la persona è già in anagrafica, un telefono o un’email diversa da tutti i recapiti attivi genera una proposta da verificare; i recapiti principali restano invariati. Valori equivalenti dopo normalizzazione e proposte pendenti duplicate non generano nuove verifiche. Un recapito di tipo ancora assente può completare l’anagrafica.

La scheda paziente mostra principale attuale, nuovo dato e data di ricezione. L’admin sceglie «Sostituisci il principale» (archivia il precedente principale), «Aggiungi come altro recapito» (mantiene entrambi) oppure «Scarta il nuovo dato» (non modifica i recapiti). La decisione conserva autore, istante ed esito; il dato originale della pratica non viene riscritto. Le proposte pendenti rientrano nel filtro «Da verificare». Le schede archiviate sono consultabili ma non modificabili. L’anonimizzazione della persona elimina anche le proposte di recapito.

Per disostruzione e incontro sonno, l’inserimento manuale usa la scelta strutturata di una o due persone per la quota: la coppia sonno continua a occupare un posto/questionario; la coppia disostruzione due posti. Il testo libero non governa il calcolo del nuovo modulo.

Quando una conferma, aggiunta, fusione o spostamento amministrativo supera la capienza, il sito mostra un popup con occupati, limite e totale previsto. Nessun posto viene assegnato prima della conferma esplicita; un cambiamento dei conteggi richiede una nuova conferma. L’eccezione viene registrata per le iscrizioni confermate o aggiunte; la fusione e lo spostamento restano tracciati nelle rispettive azioni admin. Il limite pubblico resta invariato; per lo svezzamento vale il massimo non derogabile di D-151.

Lo spostamento singolo e la fusione ammettono soltanto la stessa attività, distinguendo anche il laboratorio di svezzamento e le varianti Academy BLS-D. Le opzioni sono filtrate nell’interfaccia e nuovamente validate sul server.

### Gestione corsi admin — 16 dicembre 2026

La voce Corsi raccoglie Edizioni e prenotazioni, Rinunce e recuperi, Pagamenti, Open day nascita e Percorsi nascita 9+1. Filtri di corso ed edizione coerenti fra sezioni; creazione, archivio e dettagli restano accessibili.

L’open day conferma automaticamente un posto famiglia disponibile, altrimenti attende il contatto e la conferma admin. Modulo minimo con consenso gravidanza; email e promemoria a 24 ore includono annullo personale con conferma POST. La lettura del link non annulla. Presenza ed esito sono separati.

L’adesione 9+1 senza date resta in attesa di calendario. L’associazione successiva permette di inviare il calendario oppure soltanto associare; entrambi abilitano i promemoria dei dieci incontri. Pagamenti esterni al sito.

Saldato registra l’intero residuo tramite Contanti, POS o Bonifico; No show gestisce l’assenza. Le correzioni richiedono motivazione e conservano lo storico, senza rimborsi provider. I recuperi seguono [D-159](DECISIONS.md#d-159--recupero-dopo-rinuncia-completa-tramite-invito-alla-nuova-edizione), esclusivamente per condizioni nuove, con riserva dalla prima email riuscita e nessun nuovo Nexi.
