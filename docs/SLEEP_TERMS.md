# Condizioni sonno: versioni e copie conservate

## Vincolo per ogni modifica futura

Ogni modifica al testo contrattuale o alle dichiarazioni di avvio richiede una
**nuova versione**, la creazione della relativa copia in `legal/sleep-terms/`
e la rigenerazione del PDF generale. Non modificare o sovrascrivere una versione
già distribuita o accettata: aggiungere la nuova e conservare quelle precedenti.
Lo stesso vincolo vale per le due opzioni e per il testo della dichiarazione
di avvio anticipato, anche quando il cambiamento avviene soltanto nel modulo.

La sorgente competente è `sleep_terms.py`. Il controllo
`verify_current_archive()` confronta testo e dichiarazioni con l’archivio:
il generatore PDF e l’accettazione di nuovi acquisti rifiutano il disallineamento.
Il generatore di archivio rifiuta di sovrascrivere una versione diversa.

Procedura:

1. Modificare la sorgente e incrementare `SLEEP_TERMS_VERSION`, aggiornando la data.
2. Eseguire `venv/bin/python tools/freeze_sleep_terms.py`. Versionare il nuovo JSON
   insieme al codice. Non sostituire i JSON delle versioni precedenti.
3. Eseguire `venv/bin/python tools/genera_pdf_condizioni_sonno.py`, conservando
   il nuovo file datato in `output/pdf/`. Aggiornare l’inventario dei materiali.
   Il parametro `STUDIO_PDF_FONT_DIR` permette di usare i TTF dei font di brand;
   la versione del 21 dicembre usa Atkinson Hyperlegible e Bricolage Grotesque
   convertiti dai WOFF2 già presenti, senza nuove dipendenze applicative.
4. Verificare che pagina, modulo, email e PDF descrivano lo stesso flusso;
   renderizzare e controllare tutte le pagine del PDF e il modulo a 1440/390 px.
5. Eseguire i test di `tests/test_sleep_contracts.py`, le regressioni dei pagamenti,
   le migrazioni, la suite generale e `git diff --check`.
6. Aggiornare decisioni, stato e inventario nelle rispettive fonti. Applicare
   le migrazioni necessarie prima del rilascio, che resta un passaggio esplicito.

## Copia del singolo acquisto

Prima di aprire il gateway il sito salva `SleepContractRecord(kind='purchase')`
nella stessa transazione dell’accettazione. Comprende versione, testo integrale,
formula, importo, metodo di pagamento, dichiarazione di accettazione e istante UTC,
oltre ai **byte del PDF individuale**. Non include questionario, dati sanitari,
nome del bambino o credenziali del pagamento. La relazione collega il record
alla pratica amministrativa protetta.

Il PDF allegato alle email viene letto dal record conservato, non ricostruito
dal testo corrente. Nuove accettazioni producono nuovi record, senza riscrivere
quelli precedenti. I moduli inviano la versione mostrata: un invio da una vecchia
pagina viene rifiutato e richiede una nuova lettura. Una vecchia accettazione
non preseleziona la casella per una versione nuova.

I PDF di acquisto sono scaricabili dal dettaglio admin della call sonno; l’accesso è
autenticato e la risposta non è memorizzabile in cache. Il downgrade della
migrazione `b126c0a12001` è bloccato se la tabella contiene copie.

## Scelta nel questionario

Prima della scadenza dei 14 giorni il cliente deve scegliere tra richiesta
di avvio anticipato e attesa della scadenza. Nessuna opzione è preselezionata;
la privacy resta separata. Dopo la scadenza non viene inventata una richiesta
anticipata: si registra che il periodo è trascorso. I questionari legacy senza
data di conferma non attestano una scadenza mai documentata e mantengono le
autorizzazioni già registrate.

La scelta, il testo, la versione della dichiarazione e l’istante vengono salvati
come record `start_choice`, insieme al questionario, senza intervento di Selene.
Dopo il salvataggio lo Studio invia alla famiglia un riepilogo via email (D-169).
La pagina conferma la registrazione e segnala eventuali errori di invio.
La dichiarazione resta consultabile nel dettaglio admin. Un secondo invio del
modulo conserva la scelta e non genera un altro messaggio. L’invio non è equiparato alla completa esecuzione del
percorso. Con avvio consentito, il nuovo stato «diario in lavorazione» distingue
la ricezione del questionario dal diario già elaborato; gli importi contrattuali
restano quelli approvati, salvi i diritti inderogabili.

## Limiti e conservazione

L’immutabilità è **applicativa**: le normali modifiche ORM sono rifiutate e i PDF
vengono riutilizzati senza rigenerazione. Non è conservazione a norma, firma
digitale, marcatura temporale o protezione da un amministratore del database.
Non estendere questa proprietà a tali garanzie.

I record individuali seguono la conservazione della pratica sonno e vengono
rimossi durante la sua anonimizzazione; l’eventuale documentazione necessaria
per una controversia deve essere conservata separatamente secondo la disciplina
applicabile. I JSON generali non contengono dati dei clienti e restano in archivio.

Per pratiche precedenti senza snapshot non inventare una prova retroattiva.
Le versioni 31 agosto, 19 novembre e 12 dicembre sono ricostruite dalle rispettive
sorgenti Git, non da dati reali: consentono la riproduzione del testo noto, non
certificano quali byte fossero stati consegnati al singolo cliente. Una versione
sconosciuta non viene sostituita silenziosamente con quella attuale.
