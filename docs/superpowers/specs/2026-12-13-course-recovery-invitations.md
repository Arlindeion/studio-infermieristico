# Inviti per il recupero dopo rinuncia completa

Specifica raccolta nell’intervista grill-me del 13 dicembre 2026.
**Regole commerciali approvate:** [D-159](../../DECISIONS.md#d-159--recupero-dopo-rinuncia-completa-tramite-invito-alla-nuova-edizione).
Il flusso è implementato nel ramo completo dal 16 dicembre 2026; il collaudo locale e i limiti sono registrati in [OPERATIONS](../../OPERATIONS.md#collaudo-locale-gestione-corsi-16-dicembre-2026). Non è distribuito. Il ramo di lavoro resta `codex/sito-completo`.

## Percorso previsto

1. L’admin registra la disdetta e l’esito della verifica del preavviso. Il sito
   salva la rinuncia, libera i posti e invia la conferma. Se il recupero spetta,
   indica che seguirà l’invito per una nuova iscrizione.
2. Quando è disponibile la prima edizione successiva, una schermata permette
   di selezionare i destinatari entro la capienza effettivamente disponibile.
   Mostra anche gli esclusi da contattare e i casi non automatizzabili di D-159.
3. L’email di invito indica data, luogo, condizioni del recupero, scadenza della
   riserva e collegamento personale. Il link e il posto riservato si riferiscono
   alla singola pratica, con il numero di posti della composizione originaria.
4. Il paziente verifica i dati della nuova iscrizione e le condizioni mostrate.
   Il sito riutilizza la posizione economica originaria e conferma il posto
   senza richiedere un nuovo pagamento Nexi, inviando l’email di conferma.
5. La prenotazione di recupero è collegata alla rinuncia e all’invito consumato.
   Una seconda disdetta non può generare un altro recupero.

## Separazioni necessarie

- Conservare la pratica originaria, il pagamento verificato, le condizioni
  accettate e il successivo invito/nuova iscrizione come evidenze distinte.
- Distinguere stato del contatto manuale, esito di invio, riserva, invito
  consumato e diritto al recupero. Il termine della riserva non equivale alla
  cessazione tecnica del link.
- Introdurre una versione delle condizioni distinta da quelle già accettate;
  non riconoscere il nuovo regime soltanto in base alla data del corso o della
  disdetta. La versione registrata deve governare l’applicabilità di D-159.
- Non convertire gli ordini storici e non inglobare in questo flusso Baby First
  Aid o i crediti parziali dello svezzamento.

## Verifiche da prevedere nell’implementazione

- Disponibilità atomica: iscrizioni pubbliche, inviti attivi e completamento
  dei recuperi non devono poter assegnare gli stessi posti contemporaneamente.
- Invio fallito: non fa partire i sette giorni e non può causare perdita
  dell’acconto. Segnalazione e ritentativo controllato, senza duplicare inviti
  o mantenere riserve tecniche indefinite per email non inviate.
- Reinvio dello stesso invito: mantenere la scadenza del primo invio riuscito;
  non estendere involontariamente la riserva a ogni ritentativo.
- Link personale non riutilizzabile per ottenere più iscrizioni; due invii
  simultanei del modulo devono produrre una sola reiscrizione/conferma.
- Entro il termine si utilizza la riserva; dopo si verifica nuovamente la
  disponibilità reale, senza aggirare la capienza. Non accettare il link per
  un corso già iniziato o per un’edizione diversa.
- Un invito non costituisce una deroga agli altri requisiti di ammissione o
  alle eccezioni al recupero già previste dalle condizioni del corso.
- Conservare i controlli di fatturazione, consensi, recapiti discrepanti,
  dati dei partecipanti e condizioni originali; nessun dato sensibile negli
  URL o nei log. Aggiornare le informazioni necessarie senza sostituire
  automaticamente i recapiti verificati dell’anagrafica.
- Annullamenti o modifiche dello Studio non devono essere interpretati come
  una seconda rinuncia del paziente con automatica perdita dell’acconto;
  restano applicabili le condizioni specifiche preesistenti per tali casi.
- Prima del rilascio, regressione anche sul difetto attuale riprodotto con
  dati sintetici: credito parziale svezzamento applicato al saldo, seguito da
  rinuncia totale e recupero, può trascinare lo sconto alla terza edizione.
  Il nuovo regime futuro non costituisce di per sé la correzione di quel caso.

Nessuna lettura della casella email o risposta automatica a messaggi in arrivo
fa parte di questa specifica: l’ingresso della disdetta resta amministrativo.
Collaudi autonomi esclusivamente con dati sintetici e integrazioni simulate;
nessuna email reale, evento Calendar, transazione o deploy autorizzato dalla
sola intervista.
