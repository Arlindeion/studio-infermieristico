# Revisione e pulizia del sito completo — 13 dicembre 2026

Su richiesta del committente, le modifiche locali precedenti sono state salvate
e inviate nel commit `908e2b4` di `codex/sito-completo` prima di questa revisione.
Il controllo è stato esteso ai moduli applicativi Python, JavaScript, template
e stili del sito completo. La vetrina e gli artefatti generati in `output/`
sono esclusi. Non è un'autorizzazione al rilascio del sito completo.

## Standards

Le due letture indipendenti non hanno individuato violazioni certe degli
standard nei cambiamenti esaminati. Sono state applicate queste semplificazioni:

- Unico insieme degli stati che non occupano posti, usato nei controlli Python
  e nelle query SQLAlchemy.
- Etichette delle quote manuali ricavate dal catalogo, mantenendo gli importi
  e le stringhe correnti; eliminata la condizione annidata.
- Ordine dei lock esplicitato senza cambiare la sequenza corso → iscrizione.
- Collegamento paziente e prova privacy condivisi per appuntamenti e call;
  conservati i wrapper dei chiamanti e il percorso distinto delle iscrizioni.
- Rimossi due helper senza chiamanti e il vecchio `carosello.js`, privo di
  riferimenti o markup utilizzatore.
- Una sola mappa canonica per la navigazione admin, con alias storici preservati.
- Calcolo unico della visibilità della partecipazione manuale e dello stato
  di sola lettura dei posti.
- Sezione pagamenti delle condizioni storiche identificata da una chiave
  stabile anziché dalla posizione nella lista.

Non applicata l'unificazione dei due gestori della fatturazione manuale:
coinvolge anche il comportamento amministrativo della modalità vetrina,
esclusa dal perimetro. Non introdotti nuovi componenti, palette o dipendenze.

## Spec

Nessuna nuova violazione confermata dei requisiti nel diff di pulizia.
Preservati conferma aggiornata della capienza, limiti pubblici, proposte dei
recapiti, protezioni admin, importi correnti, consenso analytics e condizioni
storiche. Il requisito D-151 relativo alle famiglie con due bambini e alle
riduzioni resta incompleto come già documentato: questa pulizia non lo completa.

I test della navigazione eseguono ora gli hash canonici e i due alias,
sostituendo due controlli sulla forma del sorgente. Una regressione aggiuntiva
verifica il riordino delle sezioni e l'integrità dei termini correnti.

Esito finale delle due letture: **Standards: 0 blocchi; Spec: 0 blocchi**.
Evidenze di collaudo e stato del ramo nella [roadmap](../../ROADMAP.md).
