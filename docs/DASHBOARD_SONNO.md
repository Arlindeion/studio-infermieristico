# Dashboard Sonno e diario digitale

Nel modulo di creazione, **Salva la bozza ed esci** conserva anche i dati parziali. La dashboard elenca le bozze da riprendere. **Mostra anteprima diario** salva le scelte e mostra la pagina famiglia e i campi giornalieri. **Invia link** crea i diari con le stesse domande per ogni bambino. Con un recapito valido l'invio è diretto, con più recapiti si sceglie il destinatario. In assenza di indirizzi validi si registra l'email nell'anagrafica del genitore scelto. Per un link condiviso tra fratelli, oltre al referente selezionato vengono proposti i genitori o tutori collegati a tutti i bambini.


Specifica funzionale e tecnica · 23 dicembre 2026 · ramo `codex/sito-completo`

La famiglia annota ciò che osserva dopo la consegna del piano. Selene prepara i follow-up leggendo l’andamento, le domande e le note in un’unica schermata. Il diario è facoltativo e recuperabile. Una giornata vuota resta sconosciuta.

Questo documento raccoglie le decisioni del colloquio fino alla domanda 81. La [roadmap in otto fasi](DASHBOARD_SONNO_ROADMAP.md) applica la scelta 82 e indica lo stato effettivo. I nomi tecnici e i dettagli di esecuzione proposti qui sono modificabili. Le funzionalità descritte sono obiettivi di sviluppo. Nessuna autorizzazione a pubblicare, incassare, inviare messaggi reali o cancellare pratiche deriva da questa specifica.

## 1. Dalla call al diario

1. La call conoscitiva gratuita mantiene il proprio flusso. Dalla scheda Selene vede se preparare una proposta, attendere una decisione, registrare una rinuncia o chiudere per servizio non indicato. Può registrare un motivo facoltativo e rigenerare una proposta scaduta. Nessun sollecito commerciale automatico.
2. Per l’acquisto online si riusano proposta privata di sette giorni, fatturazione, accettazione versionata, verifica del pagamento e invito personale al questionario. Il riepilogo della scelta di avvio arriva via email. Il diritto di iniziare il lavoro si verifica con le regole già presenti. L’invio del questionario e l’apertura del diario sono eventi distinti.
3. Per un percorso manuale o già iniziato Selene cerca o crea il genitore, associa uno o più bambini, indica formula, inizio effettivo, data del questionario se documentata, call svolte, prossimo appuntamento, stato, pagamenti e modello. Nessun nuovo acquisto richiesto. Evitare di creare call fittizie. Il questionario può essere inviato, compilato da Selene durante la chiamata, segnato come acquisito esternamente o lasciato senza reinvio per percorsi già iniziati. L’operatore non sottoscrive dichiarazioni al posto del genitore. Un dato sconosciuto resta tale.
4. Selene prepara il piano, carica il PDF nella pratica, controlla destinatario, testo e allegato in anteprima. Può inviarlo ai genitori separatamente o insieme all’attivazione, poi inviare versioni aggiornate. Provvedere a storico e stato di ogni invio. Nessun piano riservato è visibile dal link condiviso.
5. Il diario si prepara in bozza. L’anteprima riproduce la vista della famiglia senza registrare risposte. «Attiva e invia» rende disponibile il diario dopo la consegna del piano o contestualmente all’invio combinato. Un invio fallito resta da recuperare, senza registrare una consegna inesistente. Per la mirata il diario è spento inizialmente, con durata facoltativa scelta da Selene.
6. La famiglia compila liberamente. Selene assegna periodi di osservazione, prepara le call, aggiorna indicazioni e domande. Il diario resta disponibile tra un periodo e l’altro. Alla chiusura il link perde subito l’accesso al diario chiuso.

## 2. Esperienza della famiglia

### Home e accesso

Un link personale per percorso familiare, inviato al genitore di riferimento. Genitori, nonni, babysitter e altre persone autorizzate usano lo stesso link senza PIN, account o OTP. Il genitore copia manualmente il solo collegamento. Se il messaggio include il piano, ricordare esplicitamente di non inoltrare l’intera email. Nessun pulsante di condivisione né raccolta obbligatoria di recapiti dei caregiver.

La home mostra «Il diario del sonno di [nome]», selettore del bambino se necessario, indicazioni della fase, «Compila oggi», «Completa la notte appena trascorsa», calendario per recuperare i giorni precedenti, prossimo follow-up programmato e soli progressi abilitati. Prevedere icona dello Studio per l’aggiunta alla schermata Home dal browser. Nessuna installazione obbligatoria, cache offline dei dati o app nativa. Dopo la revoca il vecchio collegamento salvato resta inutilizzabile.

**Testo sempre visibile durante la compilazione**, anche nei dettagli e nella registrazione degli orari:

> Non serve guardare l’orologio o ricordare ogni minuto. Anche gli orari approssimativi vanno benissimo. Ci interessa capire come sono andate le vostre giornate e cosa vi ha aiutato.

Usare «Aggiungi» per le sezioni vuote. Nessuna percentuale di completamento, penalizzazione, scadenza quotidiana o segnale rosso per giorni saltati. Campi osservativi facoltativi. Interfaccia italiana, colori e caratteri dello Studio, tastiera, focus, etichette leggibili, pulsanti comodi da smartphone e messaggi accessibili anche senza colore.

### Una giornata, un risveglio iniziale, una notte

Ogni giornata inizia al risveglio definitivo e comprende la notte successiva. Le schede indipendenti mostrano un breve riepilogo e consentono di tornare ai giorni precedenti. È possibile compilare una notte anche se manca la registrazione del mattino.

| Sezione | Informazioni disponibili |
|---|---|
| Mattino | Risveglio definitivo, uscita dal letto, umore. Lo stesso risveglio conclude la notte precedente |
| Riposini | Inizio e fine, durata calcolata, luogo, persona, strategie, risvegli intermedi, umore finale e note. Ripetibile senza numero prefissato |
| Giornata | Umore, andamento del pomeriggio, cambiamenti, eventi particolari e note |
| Sera | Routine, inizio del tentativo di addormentamento, ora del sonno, luogo, persona e strategie |
| Notte sintetica | Totali riferiti per risvegli e poppate, eventuali orari indicativi e commento |
| Notte dettagliata | Per ogni episodio, risveglio, riaddormentamento, veglia calcolata, chi è intervenuto, consolazione, eventuale poppata e durata, luogo e note |
| Osservazioni | Cosa è stato più semplice, difficoltà e cambiamenti notati. Brevi risposte facoltative |
| Ne parliamo alla prossima call | Domande per la scheda di preparazione, con avviso che non è un canale di assistenza immediata |

Esempio. Il bambino si sveglia alle 5:30 e riprende sonno alle 6:00. Si sveglia definitivamente alle 7:15 ed esce dal letto alle 7:40. La notte contiene 30 minuti di veglia. La giornata seguente inizia alle 7:15. Modificando quel risveglio si aggiornano entrambi i riepiloghi. Conservare la data dell’episodio anche oltre mezzanotte. Evitare di creare orari dai campi vuoti.

Distinguere chi compila da chi ha addormentato o consolato il bambino. Scelte rapide per mamma, papà, nonna, nonno, babysitter o altro. L’identità è dichiarata da chi compila. Chi possiede il link può leggere e correggere l’intero diario condiviso. Rendere esplicita questa visibilità prima dell’inserimento di testo libero.

«Cosa avete provato?» e «Cosa ha funzionato?» consentono risposte multiple, anche in combinazione. Catalogo iniziale con seno, biberon, ciuccio, braccio, dondolio, contatto, carezze, voce o canto, passeggino, fascia o marsupio, fitball, rumore bianco, senza intervento dell’adulto, altro con dettaglio libero. La registrazione è retrospettiva. Nessun cronometro necessario.

### Salvataggio e collaborazione

- Salvare automaticamente le singole sezioni e i singoli eventi. Mostrare «Salvataggio in corso», «Modifiche salvate» solo dopo conferma del server oppure «Connessione assente. Mantieni aperta questa pagina per completare il salvataggio».
- Conservare temporaneamente le modifiche in memoria nella pagina. Al ritorno della rete verificare accesso, versione e conflitti prima del nuovo tentativo. Avvisare prima dell’uscita se possibile. Chiudendo la pagina si possono perdere le modifiche non confermate.
- Consentire correzioni per l’intera apertura del diario, anche alle giornate passate. Registrare giornata osservata, primo inserimento, ultima modifica, autore dichiarato e revisioni. Lo storico è riservato a Selene. Segnalare le modifiche successive all’ultima consultazione.
- Due persone possono aggiornare sezioni diverse. Per lo stesso campo modificato nel frattempo, conservare il testo locale, mostrare la versione salvata e far scegliere come risolvere. Un nuovo tentativo della stessa richiesta non duplica il riposino.

## 3. Configurazione e fasi

La struttura di base del diario resta uguale per tutti e i campi quotidiani sono compilabili dalla famiglia quando le sono utili. Alla creazione Selene può accendere le domande del catalogo standard oppure scrivere fino a dieci domande specifiche, una per riga; queste ultime raccolgono una risposta libera e sono associate al singolo bambino. Le domande standard sono selezionabili per identificativo stabile e possono essere spente o riaccese dalla scheda admin. Le combinazioni standard si possono salvare e riapplicare come modelli, senza risposte né dati della famiglia. Le condizioni di comparsa dei campi restano predefinite, per esempio la durata della poppata compare se la poppata è indicata.

| Modello | Focus |
|---|---|
| Diario base | Risveglio, riposini, sera, notte, osservazioni |
| Risvegli notturni | Orari, durata delle veglie e consolazione |
| Riduzione delle poppate | Frequenza, durata, alternative provate e utili |
| Pisolini brevi | Durata, finestre di veglia, risvegli intermedi |
| Addormentamento | Routine, tempo, luogo, strategie e supporti |
| Cambio caregiver | Chi è intervenuto e cosa ha aiutato |
| Inserimento al nido | Contesto, routine, riposini e cambiamenti |
| Diario completo | Tutte le domande standard |

Gli otto modelli standard sono componibili e le domande comuni vengono accorpate tramite identificativo stabile. La modalità sintetica o dettagliata della notte e la raccolta dell’orario di fine riposino si configurano per fase. Prima di pubblicare si segnalano gli indicatori incompatibili; se un campo viene disattivato, i dati precedenti restano conservati. Ogni modifica crea una fase con decorrenza, indicazioni condivise ed eventuale notifica email. Per recuperare una giornata si usa la versione valida alla data osservata. Una pubblicazione successiva non riscrive le risposte già registrate. Un periodo di osservazione è un invito con inizio e fine, senza chiusura automatica degli altri giorni.

## 4. Dashboard Sonno

La Dashboard Sonno si apre dalla navigazione di `/admin` e raccoglie le viste dedicate alla consulenza del sonno. «Call e offerte» (`/admin/sonno/call`) riunisce le richieste da gestire e lo storico delle call. Sostituisce la voce «Archivio sonno» della navigazione generale, che conteneva quella stessa lista. I PDF dei diari e le operazioni di conservazione sono disponibili nelle schede dei percorsi.

Nel modulo «Nuovo percorso», la ricerca per nome e cognome carica solo i risultati tra le anagrafiche attive. Si può scegliere un referente e aggiungere più bambini. Le selezioni restano visibili mentre si fanno altre ricerche. «Nuovo paziente» crea l’anagrafica dalla stessa pagina e la rende subito selezionabile.

Dalla dashboard Selene sceglie «Nuovo percorso extra sito» oppure «Collega una call svolta». Nel secondo caso seleziona una call conclusa, con referente anagrafico collegato e ancora senza percorso; l’eventuale acquisto sul sito conserva formula e importo confermati. Una call conclusa senza pagamento sul sito può essere associata a un percorso gestito manualmente, con formula, importo e scadenza inseriti da Selene, purché non abbia un’offerta online ancora valida. La call sorgente resta collegata senza creare un acquisto online fittizio. Per entrambi gli ingressi, dopo i dati del percorso il pulsante «Seleziona le domande del diario» porta al selettore.

Il selettore presenta, nell’ordine, Autovalutazione, Domande specifiche del percorso, Giornata, Notte, Osservazioni e progressi, Routine serale e addormentamento. Ogni sezione contiene le domande standard attivabili e un campo per aggiungere domande aperte. Le domande a scelta espongono le risposte cliccando il titolo; Selene può includere o escludere singole risposte e aggiungerne di nuove. La famiglia può scegliere più caselle per domanda. Le scelte sono memorizzate nella configurazione del singolo bambino, riprese nelle fasi successive e conservate nei PDF amministrativi. Il PDF «Diario del Sonno - Consulenza personalizzata» fornito dal committente il 28 dicembre 2026 è la fonte delle opzioni iniziali per giornata, routine serale, addormentamento e qualità della notte. Gli orari, i riposini e i risvegli rimangono i campi strutturati del diario quotidiano.

| Vista | Operazioni principali |
|---|---|
| Panoramica | Call imminenti, questionari ricevuti, diari aggiornati, follow-up da preparare, scadenze |
| Call conoscitive | Agenda, esito, proposta da preparare, servizio non indicato o famiglia non interessata |
| Proposte e pagamenti | Inviata, in attesa di decisione, scaduta, accettata, pagamento confermato, percorso acquistato. Rigenerazione e motivazione facoltativa |
| Recessi | Registro delle dichiarazioni e stato della ricevuta e dell’avviso allo Studio, in `/admin/sonno/recessi` |
| Percorsi attivi | Ricerca per famiglia, gestione manuale, più bambini, questionario, piani, diari, accesso e affiancamento |
| Follow-up | Programmare, preparare e completare gli incontri, con storico |
| Modelli di diario | Combinazioni, interruttori, anteprima e salvataggio |
| Archivio | Consultazione privata, PDF individuali, riattivazioni, scadenze di cancellazione |
| Statistiche | Attività, conversioni, provenienza e risultati economici |
| Notifiche | Letto o da leggere, eventi e preferenze email |
| Impostazioni | Permessi e preferenze operative |

In questa fase la Dashboard Sonno usa l’unico account amministrativo già previsto dall’applicazione. Non sono richiesti ruoli separati né un centro per gestirli. Ogni rotta admin deve comunque richiedere quell’accesso e la vista famiglia deve escludere note, revisioni e documenti riservati. Se in futuro verranno aggiunti altri account, si definiranno ruoli e permessi prima di abilitarli.

## 5. Indicatori e preparazione delle call

### Regole di calcolo

Per riposini, risvegli e poppate distinguere «Nessuno», «Tutti registrati», «Solo alcuni» e «Non ricordo». Una sezione non toccata resta vuota. Zero esplicito entra nella media, parziale e sconosciuto restano leggibili ma esclusi dal totale medio. Mostrare per ogni indicatore il numero di osservazioni utilizzabili e il periodo. Se il denominatore è zero mostrare «Dati insufficienti». Non sommare i dettagli al totale dichiarato della stessa notte.

| Indicatore | Calcolo proposto |
|---|---|
| Sonno diurno | Somma degli intervalli di sonno dei riposini completi, sottraendo veglie interne note. Le durate individuali restano consultabili anche in una giornata parziale |
| Sonno notturno | Dall’addormentamento al risveglio definitivo meno le veglie documentate. Se mancano durate necessarie, mostrare solo l’intervallo osservato |
| Sonno nelle 24 ore | Somma degli intervalli osservati entro 24 ore effettive dal risveglio iniziale, tagliati ai confini, solo con copertura sufficiente. Distinguere il totale della giornata tra due risvegli, che può durare più o meno di 24 ore |
| Finestre di veglia | Distanza tra fine sonno e addormentamento successivo, solo per eventi consecutivi noti |
| Tempo di addormentamento | Dall’inizio del tentativo al sonno. Non dedurlo dall’inizio della routine |
| Risvegli e poppate | Media dei conteggi su notti complete. Durata media calcolata solo su episodi con durata nota, indicando quanti |
| Strategie e caregiver | Frequenze di utilizzo, citazioni come utili e interventi per ruolo. Più strategie possono coesistere. Nessuna attribuzione causale |
| Evoluzione | Confronti tra periodi comparabili, prima e dopo la call, risposte facoltative in ordine cronologico, senza punteggi sulle capacità genitoriali |

Esempio di prova. In quattro notti la famiglia dichiara zero risvegli, tre risvegli completi, uno parziale e una notte sconosciuta. La media è 1,5 su 2 notti utilizzabili di 4. Il singolo episodio parziale rimane consultabile.

Vista principale a righe per giornata e asse temporale di 24 ore, con riferimento orario comune per il confronto e continuità oltre mezzanotte. Affiancare calendario, linee e colonne, tabella accessibile, intervalli di 7, 14, 30 giorni o personalizzati. Evidenziare dati assenti e approssimativi anche con simboli e testo. Gestire l’ora legale in Europe/Rome. Vietare doppio conteggio di intervalli sovrapposti. Nessun confronto automatico con valori ideali per età.

Segnalazioni multiple con testo libero per malessere, dentizione, vaccinazione, viaggio, nido, cambio caregiver, uscita, routine diversa e altro. Mostrare sui grafici e consentire il confronto con e senza tali giornate. Il filtro non modifica gli originali. Grafici calcolati dai dati, inizialmente privati. Selene abilita per singolo diario gli indicatori condivisibili. Escludere gli altri anche dalle risposte del server.

### «Prepara follow-up»

Una scheda per incontro, modificabile prima, durante e dopo la call. Presentare periodo, obiettivi concordati, riepilogo con copertura e confronto, strategie, cambiamenti dall’ultima call, difficoltà, autovalutazioni, eventi, domande della famiglia, osservazioni private, punti da approfondire, decisioni, nuovi obiettivi e prossimo incontro. Se cambiano le registrazioni dopo la preparazione, evidenziare i dati aggiornati senza riscrivere gli appunti. Conservare lo storico.

Solo i contenuti esplicitamente pubblicati da Selene entrano in «Le indicazioni di Selene». Bozza, anteprima, pubblicazione, eventuale email e storico. Le domande confluiscono nella call. Nessuna chat. Il piano personalizzato PDF viaggia come allegato ai genitori e resta separato dalle indicazioni condivise.

## 6. Famiglie con più bambini

Un percorso commerciale comprende uno o più bambini. Appuntamenti, pagamenti e conteggio call sono comuni. Ogni bambino ha diario, configurazione, risposte, statistiche, obiettivi e scadenze individuali. Il selettore mostra soltanto i diari attivi, con nome sempre evidente. Per un evento comune si scelgono esplicitamente i destinatari, si creano copie indipendenti in un’unica transazione e si permette di correggerle separatamente.

La scheda familiare riunisce sezioni per bambino, grafici affiancati sullo stesso asse, sovrapposizioni orarie e obiettivi comuni e individuali. Evitare classifiche. Le annotazioni comuni sono duplicate nei diari interessati. Per modificarle Selene sceglie «Modifica solo questo diario» oppure «Modifica tutti i diari attivi». Se le copie sono già diverse, mostrare le differenze prima della conferma. Non cambiare PDF o copie chiuse. Evitare dati di un altro bambino nelle parti comuni.

Mantenere attivo il percorso familiare finché resta un diario aperto. Alla chiusura di uno solo, toglierlo subito dal link e dai dati accessibili, inclusi i vecchi indirizzi diretti. La riattivazione di uno qualsiasi rinnova il link per tutti. Le scadenze di cancellazione restano individuali. I dati specifici del bambino nella scheda familiare devono essere letti dalla sua sezione, senza ulteriori copie permanenti.

## 7. Agenda, formule e amministrazione

### Incontri

Solo Selene programma, sposta e annulla i follow-up. La famiglia vede il prossimo appuntamento nel diario. Inviare conferma ed email a 24 e 2 ore, con istruzioni e collegamento riservati ai genitori. Nessun calendario prenotabile dal diario. Controllare disponibilità e conflitti inclusi gli altri servizi dello Studio. Una modifica invalida i promemoria precedenti. Salvare l’appuntamento prima di tentare email o sincronizzazioni. Mostrare e recuperare gli errori senza duplicare eventi.

Stati visibili: programmata, svolta, annullata dalla famiglia, annullata da Selene, famiglia assente, da riprogrammare, recuperata. Collegare un recupero all’incontro originario. Suggerire l’esito secondo le condizioni accettate per quella pratica. Selene decide e registra eventuali eccezioni. Distinguere stato dell’appuntamento e consumo della quota.

La call gratuita è esclusa. Visualizzare incluse, consumate, programmate, ancora prenotabili ed extra. Calcolare il residuo senza contare due volte recuperi, cancellazioni o appuntamenti riprogrammati. L’offerta attuale prevede una call per la mirata, tre per i percorsi. Conservare la quota effettivamente acquistata. Extra gratuiti o a pagamento con importo e stato registrati manualmente, senza link di pagamento.

### Importi, upgrade e WhatsApp

- Per pratiche manuali registrare importo concordato, acconti, saldo, date, metodi, extra e residuo. Distinguere importi concordati e incassi. Mostrare eventuali eccedenze. Escludere duplicazioni con gli esiti online e distinguere rimborsi. Importi in centesimi.
- Gli upgrade vengono concordati e gestiti manualmente da Selene. L’app non calcola prezzi o riproporzionamenti e non attiva upgrade automatici. L’inserimento amministrativo dell’importo, della decorrenza e della nuova formula resta una funzione da definire; non cambiare retroattivamente condizioni già accettate.
- Per WhatsApp mostrare soltanto inizio, fine e giorni residui. In caso di upgrade proporre la fine del percorso, modificabile. L’estensione del diario è una scelta separata di Selene. Nessuna importazione di messaggi o conta dei confronti.

### Notifiche

Centro notifiche amministrative con stato letto e preferenze email per questionario ricevuto, prima compilazione, domande, follow-up, prossime scadenze, sospensione, cancellazioni ed errori email. In questa fase c’è un solo account admin. Nessuna email per ogni modifica. Riepilogo essenziale nella home amministrativa.

Non inviare promemoria di compilazione del diario alla famiglia. I promemoria email sono limitati alle call conoscitive e ai follow-up programmati. Verificare che la call sia ancora valida al momento dell’invio.

## 8. Chiusura e conservazione

Per i percorsi ordinari usare come riferimento la data di invio del questionario compilato per il limite di 75 giorni previsto dalle [condizioni](../sleep_terms.py). Per la pianificazione si propongono giorni di calendario trascorsi da tale data, nel fuso italiano. La data di attivazione del diario, l’avvio consentito del lavoro, il periodo di WhatsApp e il limite della terza call rimangono distinti. Una proroga del diario non cambia automaticamente il contratto. Per pratiche manuali senza data attendibile richiedere una scadenza esplicita. Per la mirata usare la durata assegnata.

| Evento | Effetto |
|---|---|
| Giorno 60 e giorno 70 | Avvisi amministrativi se il diario è ancora attivo e segue il calendario ordinario |
| Giorno 75 oppure scadenza esplicita | Sospensione dell’accesso anche se il processo pianificato arriva in ritardo. Fermare i promemoria |
| Dopo 30 giorni di sospensione | Chiusura automatica salvo proroga, con preavviso a Selene. Nel caso ordinario coincide con il giorno 105 |
| Chiusura manuale, anche anticipata | Accesso bloccato subito, invii pendenti fermati, generazione del PDF amministrativo individuale |
| Entro 30 giorni dalla chiusura | Selene può prorogare o riattivare con nuova scadenza. Invalidare vecchio link e sessioni per tutta la famiglia e inviare il nuovo link ai genitori |
| 15 giorni prima della cancellazione | Avviso a Selene con accesso autenticato per scaricare il PDF |
| Sei mesi di calendario dalla chiusura | Eliminazione automatica dei contenuti interessati. Alla riattivazione annullare la vecchia scadenza. Ricalcolare alla nuova chiusura |

**PDF amministrativo.** Uno per bambino, con giornate, grafici, obiettivi, progressi, follow-up pertinenti, note professionali e indicazioni pubblicate. Mai generare un PDF del diario per la famiglia. Il piano inviato ai genitori è un documento diverso. Se la generazione fallisce, bloccare comunque l’accesso, segnalare l’errore e ritentare. Dopo una riattivazione mantenere il PDF precedente finché il nuovo è validato e sostituito in transazione. Evitare che un tentativo tardivo sostituisca una versione più recente.

**Perimetro della cancellazione.** Eliminare registrazioni, revisioni, note, domande, obiettivi, grafici persistiti se presenti, PDF amministrativo, tutte le versioni dei piani e copie degli allegati gestite dal sito, inclusi file temporanei, email operative tracciate e code. Eliminare le risposte al questionario a sei mesi dalla chiusura del percorso, anche per la mirata senza diario. Separare le risposte individuali quando i diari hanno scadenze diverse. Conservare separatamente consensi, dichiarazioni, contratti, fatturazione e pagamenti secondo le rispettive regole. Un allegato già consegnato a un destinatario o scaricato fuori dal sito non è cancellabile dal gestionale. I backup possono conservare copie fino alla loro normale scadenza; queste copie non occupano lo storage attivo dell’applicazione.

### Operatività e collaudo isolato

Prima di abilitare percorsi con famiglie: applicare le migrazioni su una copia temporanea, eseguire la suite generale, controllare che il runtime abbia un solo scheduler attivo e verificare email e Google Calendar in modalità simulata. Un percorso sintetico deve attraversare creazione, invio del piano, accesso famiglia, annotazioni, follow-up, chiusura, PDF e scadenza. Conservare l’esito di ogni passaggio e non usare anagrafiche o recapiti reali nel collaudo.

Per attivare un percorso, aprire `/admin/sonno`, creare la pratica, verificare i bambini associati, caricare la versione PDF corretta e controllare destinatario, oggetto e testo. Con un solo bambino si può inviare il piano e attivare il diario nella stessa azione; con più bambini i piani restano individuali e si attiva il percorso dall’area admin. Verificare che il link condiviso sia disponibile solo dopo l’attivazione.

Per concludere, usare «Concludi percorso»: l’accesso condiviso viene revocato immediatamente e il sistema genera l’archivio PDF individuale. Entro 30 giorni è possibile riattivare con una nuova scadenza e un nuovo link. Dopo la scadenza di sei mesi il job di manutenzione elimina i contenuti applicativi scaduti e conserva le anagrafiche e gli altri documenti soggetti a regole distinte. Controllare l’avviso admin prima della cancellazione e verificare che il PDF sia scaricabile.

**Backup.** Le copie già esportate possono contenere dati fino alla loro normale scadenza. La cancellazione applicativa rimuove i contenuti dal database e dallo storage attivi del sito; non modifica i backup e non richiede di ridurne la conservazione generale. Dopo un eventuale ripristino va verificato il job di manutenzione e riapplicata la scadenza dei percorsi scaduti.

## 9. Statistiche gestionali

| Vista | Misure |
|---|---|
| Acquisizione | Contatti, prenotazioni, conferme, call svolte, annullamenti, assenze, proposte inviate e accettate, pagamenti confermati, percorsi avviati |
| Conversioni | Acquisti confermati divisi rispettivamente per prenotazioni, call svolte o proposte inviate della stessa coorte. Mostrare numeratore e denominatore |
| Attività | Incontri per mese effettivo, pratiche attive a fine periodo, conclusioni, proroghe, distribuzione delle formule, motivi di mancata adesione |
| Economia | Totale registrato, pagamenti per data effettiva, rimborsi, residui, valore medio per percorso, extra e valore complessivo per famiglia. Distinguere la fatturazione documentata dagli incassi |
| Fidelizzazione | Primo acquisto, nuovo percorso per lo stesso bambino o per un altro figlio, upgrade, proroga, call extra |

Una famiglia acquisita a gennaio con call a febbraio e pagamento a marzo contribuisce alla conversione di gennaio, al lavoro di febbraio e agli incassi di marzo. Una proposta rigenerata, due bambini o un cambio orario non raddoppiano il conteggio. Le pratiche manuali senza call restano distinte dal flusso online. Segnalare le coorti ancora in attesa di decisione. Confronti mensili e annuali per provenienza e formula, distinguendo formula proposta da acquistata per non alterare i denominatori.

Provenienza dichiarata facoltativa, integrazione manuale e attribuzione tecnica separata secondo preferenze di consenso. Opzioni: Instagram, Facebook, TikTok, Google, passaparola, professionista, accompagnamento alla nascita, altre attività dello Studio, cliente già acquisito, altro. Distinguere «sconosciuta». Nessuna risposta del diario nelle statistiche commerciali o nei sistemi di analisi esterni.

## 10. Proposta tecnica

### Punti di integrazione verificati nel repository

| Componente | Riuso e vincolo |
|---|---|
| [Modelli agenda](../studio_models/agenda.py) | CallSonno è la pratica di origine online. QuestionarioSonno ha una sola riga per call e conserva le risposte; le evidenze dei consensi sono separate in SleepContractRecord. Non duplicare la call per gemelli |
| [Anagrafica](../studio_models/patients.py) | Collegare il genitore tramite Persona. Verificare le relazioni e la fusione prima di creare nuovi collegamenti. Evitare l’anagrafica sanitaria obbligatoria di ogni bambino |
| [Contratti](../sleep_contracts.py) e [procedura](SLEEP_TERMS.md) | Riusare autorizzazioni e copie immutabili. La fase amministrativa di lavorazione non concede accesso al diario |
| [Applicazione](../app.py) | La funzione _anonimizza_call_sonno conserva le evidenze contrattuali; la conservazione generale rinvia l’anonimizzazione delle identità necessarie finché i contenuti del percorso sono conservati. La cancellazione selettiva a sei mesi precede la manutenzione generale. Il job elimina EmailOperativa e notifiche in coda collegate ai piani e ai follow-up scaduti |
| [Account](../studio_models/accounts.py) e [dashboard](../admin_dashboard.py) | Un solo account admin previsto. Le route sono protette server-side; i ruoli granulari sono rinviati |
| [Agenda](../agenda_reservation.py), [consegne](../agenda_delivery.py) e [pianificazione](../scheduled_delivery.py) | Adattare controlli di conflitto, esiti e recupero dopo errori a nuovi tipi di appuntamento. Nessuna dipendenza obbligatoria da un servizio esterno per salvare il dato |

### Modello relazionale proposto

Usare Flask, Jinja, JavaScript nativo e SQLAlchemy con migrazioni additive Alembic. Identificativi tecnici interni distinti dal link pubblico. Orari effettivi in UTC, date osservate e scadenze di calendario in Europe/Rome. Nomi indicativi:

| Entità | Relazioni e invarianti |
|---|---|
| SleepProgram | Molti percorsi per genitore. Origine online o manuale, eventuale call sorgente univoca, formula storicizzata, date, stato, scadenza WhatsApp. Nessuna dipendenza obbligatoria da una call online |
| ProgramChild e SleepDiary | Un partecipante per bambino nel percorso, zero o un diario per partecipante. Stati bozza, attivo, sospeso, chiuso. Eliminare anche identificativi infantili superflui alla scadenza |
| FamilyAccess | Una generazione valida per percorso. Revoca e rotazione atomiche, sessioni vincolate alla generazione. Verificare sempre appartenenza e stato del bambino |
| DiaryPreset, DiaryPhase, ObservationPeriod | Identificativi dei campi, versione del catalogo, configurazione e decorrenza. Vincolo per diario e data di decorrenza. Periodi di osservazione indipendenti |
| DiaryDay, DiaryEntry, EntryRevision | Giorno univoco per diario e data. Eventi multipli con versione, chiave di ripetizione, orari, precisione, completezza, ruolo dichiarato. Revisioni delle sole modifiche effettive |
| FollowUp, ChildReview, SharedGuidance | Un incontro per percorso, sezioni individuali, copie delle note comuni, contenuti pubblicati separati dalle bozze e note private |
| ProgramDocument e DiaryArchive | PDF riservati con tipo, destinatario, versione e perimetro di cancellazione. Archivio individuale unico sostituibile, piano con più versioni |
| ProgramCharge e ProgramPayment | Movimenti manuali e riferimenti univoci agli esiti online, senza duplicare pagamenti preesistenti. Separare quota, incasso e credito call |
| SleepPermission, Notification e ScheduledAction | Permessi per admin, lettura individuale, scadenze ed esiti ripetibili senza duplicazione. Riutilizzare i meccanismi esistenti ove compatibili |

### Accesso, sincronizzazione e recupero

- Link casuale non prevedibile, memorizzato in forma di impronta. Scambio iniziale con sessione riservata e reindirizzamento a URL privo di segreto. Nessun token in log, analytics, referrer o copie email consultabili indiscriminatamente. Il sistema corrente salva il corpo delle email. Progettare un invio dedicato con segreto escluso dalla copia ordinaria e recupero controllato in caso di errore.
- Link condiviso significa che chi lo possiede ha pari facoltà sui diari attivi della famiglia. Nessuna attribuzione certa dell’identità. Sul dispositivo usare una sessione revocabile, inclusa l’apertura da Home. Se scade, chiedere di riaprire il collegamento ricevuto. Solo Selene revoca o rigenera. Verificare anche le richieste da schede già aperte.
- Separare le viste famiglia e admin con campi ammessi espliciti. Nessun accesso dal diario ai piani, alle note private, ai dati di fatturazione o ai documenti contrattuali. Pagine private senza cache, indicizzazione, tracciatori o risorse terze non necessarie. CSRF, limiti alle richieste e controllo permessi su tutte le operazioni.
- Scrittura proposta per singola voce con versione attesa e identificativo di operazione. Aggiornamento condizionato alla versione nella stessa transazione della revisione. Risposta di conflitto se il dato è cambiato. Impedire aggiornamenti tardivi dopo chiusura o permesso revocato.
- Servizi pianificati con chiave univoca per entità, tipo e ciclo di vita. Ricontrollare stato e scadenza prima di ogni operazione, anche dopo riavvii. Escludere cancellazioni concorrenti durante una riattivazione. Nessuna azione distruttiva finché la selezione in simulazione non è verificata.
- Misurare database e PDF con dati sintetici e revisioni realistiche prima del rilascio. Le stime precedenti non includono il peso effettivo dei piani caricati. Evitare copie ridondanti dei PDF e dei grafici.

### Decisioni tecniche da validare prima dell’attivazione

1. Confermare le regole per date mancanti, ora di scadenza, proroghe e preavviso di sospensione. Per i test si propone un preavviso di 7 giorni prima della chiusura automatica. Per la cancellazione si usano sei mesi di calendario con adattamento a fine mese.
2. Concordare come suddividere questionari e piani che contengono più bambini con scadenze diverse. Preferire documenti individuali. Evitare che un PDF comune conservi indirettamente i dati scaduti.
3. Prima di usare informazioni reali, verificare informativa, accesso condiviso, esportazioni, conservazione e ripristino dei backup. Verificare anche la compatibilità tra nuove offerte, durata dell’affiancamento, upgrade e condizioni vigenti. Nessuna interpretazione automatica delle vecchie accettazioni.
4. Distinguere conferma tecnica di invio da effettiva ricezione del piano. Definire una gestione verificabile del recupero senza inviare due volte né riaprire accessi revocati.

## 11. Indice delle decisioni del colloquio

I numeri rimandano alle domande. In caso di ripensamento vale la scelta successiva riportata nella specifica.

| Domande | Decisioni consolidate | Fasi |
|---|---|---|
| 1–8 | Diario dopo il piano, accesso condiviso, giornata dal risveglio, dati misti | 1–4 |
| 9–18 | Schede, orari indicativi, indicatori, anteprima, fasi e revisioni | 3–5 |
| 19–25 | Promemoria, chiusura, recupero, concorrenza, cancellazione e home | 1, 4, 6, 8 |
| 26–32 | Completezza, casi particolari, grafici e preparazione delle call | 4–6 |
| 33–37 | Indicazioni, PDF del piano solo via email, condivisione manuale e domande | 4, 6 |
| 38–41 | Interruttori al posto dell’editor libero, modelli combinabili e compatibilità | 3, 5 |
| 42–48 | Sospensioni, link, importazione, agenda riservata a Selene e quote | 1, 2, 6 |
| 49–54 | Pagamenti manuali, questionari esterni e gestione familiare | 1, 4, 6, 7 |
| 55–64 | Scadenze individuali, rotazione, rete, PDF amministrativo, copie comuni | 1, 2, 4, 8 |
| 65–69 | Notifiche, conservazione, mirata e proposte senza acquisto | 2, 6, 8 |
| 70–78 | Conversioni, provenienza, upgrade e durata indipendente del supporto | 7 |
| 79–82 | Navigazione, permessi, registri esistenti e sviluppo per fasi | 2, tutte |
