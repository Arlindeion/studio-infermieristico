# Recupero delle sincronizzazioni Calendar di corsi e incontri

## Flussi coperti

La coda `agenda_delivery` registra la modifica Calendar nella stessa
transazione del corso o dell’incontro. L’operazione viene presa in carico
prima di contattare Calendar. Se il processo si arresta prima della presa
in carico, il job `recover_agenda_deliveries` la recupera.

| Operazione locale | Azione Calendar |
|---|---|
| Creazione di corso, corso da richiesta aziendale e duplicazione | Sincronizzazione |
| Modifica dell’edizione | Sincronizzazione oppure rimozione, se annullata |
| Archiviazione e annullamento di edizione | Rimozione |
| Fusione di edizioni | Rimozione dell’evento dell’edizione originaria |
| Creazione di percorso con più incontri | Un’azione indipendente per ciascun incontro |
| Aggiunta e modifica di incontro | Sincronizzazione |
| Archiviazione di incontro | Rimozione |
| Riallineamento periodico e sincronizzazione amministrativa | Stesso protocollo persistente |
| Sovrascrittura o ripristino esplicitamente richiesti in amministrazione | Azione persistente con la decisione esplicita |

Un errore Calendar non annulla il salvataggio principale e non interrompe
le notifiche email indipendenti. La preparazione Calendar non rende obsolete
le email già preparate nella stessa transazione. Una modifica successiva
rende obsolete soltanto le sincronizzazioni superate.

## Identificazione dell’evento

Prima di inserire un evento privo di identificativo locale, il sistema
cerca gli eventi con il riferimento della stessa entità e controlla tutte
le pagine restituite. Accetta un solo evento attivo con origine del sito,
tipo, identificativo locale e data di creazione del record corrispondenti.
I nuovi corpi evento includono `studioEntityCreatedAt` nelle proprietà private,
senza aggiungere recapiti o dati dei partecipanti.

La data di creazione distingue record diversi che hanno riutilizzato lo
stesso identificativo numerico. Un risultato ambiguo, una risposta incompleta,
un limite di paginazione superato o più eventi corrispondenti fermano la
scrittura e richiedono verifica. Non viene creato un nuovo evento per aggirare
un risultato ambiguo. Il recupero del collegamento viene registrato nell’audit.

I collegamenti con `google_event_id` già salvato mantengono la compatibilità
esistente. Un vecchio evento senza collegamento locale e senza prova della
generazione del record richiede identificazione manuale. Non modificare
Calendar reale durante i test autonomi. Prima del rilascio, verificare con
lo studio i collegamenti storici eventualmente privi di questa informazione.

Le proprietà private e la ricerca paginata seguono la documentazione di
[Google sulle proprietà estese](https://developers.google.com/workspace/calendar/api/guides/extended-properties)
e il contratto di
[Events.list](https://developers.google.com/workspace/calendar/api/v3/reference/events/list).
Il codice usa un filtro per identificativo e verifica gli altri attributi
localmente.

## Concorrenza ed esiti incerti

La presa in carico acquisisce il lock del record locale e verifica che non
esista un’altra operazione Calendar in corso o da verificare sulla stessa
entità. Due worker non possono iniziare contemporaneamente due modifiche
dello stesso corso o incontro. Le operazioni successive restano in attesa
finché il predecessore incerto non è stato gestito.

Un rifiuto rilevato prima dell’inizio della scrittura ammette altri tre
tentativi, dopo 1, 5 e 15 minuti. Una risposta persa durante una scrittura,
un errore ambiguo o una presa in carico interrotta richiedono verifica.
Non vengono ripetuti automaticamente. Dopo dieci minuti una presa in carico
rimasta aperta viene segnalata nel registro. Oltre un giorno una richiesta
non iniziata richiede verifica secondo il protocollo generale.

Prima di ogni tentativo il worker ricontrolla la versione locale. Non
ricrea un corso annullato o un incontro archiviato. La rimozione dell’evento
resta consentita proprio per i record annullati o archiviati. Se la pratica
è stata riattivata, la vecchia rimozione viene scartata. Un conflitto esterno
segnalato non viene sovrascritto senza la decisione amministrativa prevista.

## Procedura per lo studio

Aprire la pratica e confrontare il registro con Calendar. Dopo aver verificato
l’esito, scegliere l’azione sulla voce `agenda_delivery` corrispondente.
La chiusura del solo errore del fornitore non chiude la verifica della coda.

- **Segna risolto** chiude la verifica senza richiedere un nuovo tentativo.
- **Riprova l’operazione Calendar verificata**, con nota obbligatoria, chiede
  un nuovo tentativo al job periodico. Il collegamento viene ricontrollato
  prima di scrivere. Un risultato ancora ambiguo rimane da verificare.

Durante una presa in carico o una verifica aperta, il riallineamento periodico
e le azioni manuali di sincronizzazione non avviano una scrittura concorrente.
La forza di sovrascrittura prevista dalla pratica resta una decisione esplicita,
soggetta ad autenticazione e CSRF.

## Rilascio e limiti

Questa estensione non aggiunge una migrazione. Il candidato completo richiede
comunque le revisioni precedenti fino a `f916c0a12001`. Aggiornare insieme i
processi che scrivono l’agenda. Mantenere il deployment con un solo worker
previsto dalle istruzioni operative, anche se le prese in carico concorrenti
sono state collaudate su SQLite e PostgreSQL temporanei.

Calendar e Arzamed restano esterni alla transazione SQL. La ricerca e la
successiva scrittura non sono un’operazione atomica del fornitore. Il protocollo
non impedisce modifiche esterne o cambiamenti locali durante la chiamata e
non garantisce consegna esattamente una volta. I collegamenti storici già
salvati restano una fonte da verificare prima del rilascio. Il collaudo usa
servizi simulati e non certifica l’interoperabilità live con Arzamed.
