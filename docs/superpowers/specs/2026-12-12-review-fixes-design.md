# Correzioni della revisione del sito completo

Richiesta approvata dal committente il 12 dicembre 2026, punti 1–5. Punto 6 soltanto spiegato: nessuna attivazione o modifica Analytics compresa.

- I recapiti in ingresso diversi da quelli attivi generano una verifica amministrativa persistente. Il recapito principale rimane invariato. L’admin può sostituirlo, aggiungere il nuovo come secondario oppure scartare la proposta; la decisione è autenticata, protetta da CSRF e tracciata. Non duplicare proposte pendenti equivalenti. Conservare i dati della pratica e cancellare le proposte nell’anonimizzazione della persona.
- Gli inserimenti manuali calcolano quote e saldi da un numero esplicito di partecipanti, con compatibilità per i valori storici; non deducono importi da un’etichetta libera.
- L’admin può confermare oltre capienza dopo un popup che mostra occupati, limite e totale previsto. Il server rivaluta disponibilità e conferma sotto lock; se i conteggi sono cambiati, richiede una nuova conferma. Non cambiare capienza nominale né limiti pubblici. La capienza bambini dello svezzamento resta vincolata da D-151.
- Spostamenti singoli e fusioni soltanto tra edizioni della stessa attività, distinguendo anche il laboratorio di svezzamento. Protezione server e filtri nell’interfaccia.
- Nascondere il secondo partecipante disabilita anche la sua email e rimuove gli errori non pertinenti.

Approccio: riuso di SQLAlchemy, recapiti e scheda paziente esistenti, con tabella additiva delle verifiche. Una semplice sovrascrittura o una sola nota non offre le tre decisioni persistenti richieste; un nuovo sottosistema anagrafico sarebbe superfluo. Popup nativo dialog con fallback senza JavaScript e conferma server per evitare il superamento silenzioso.

Vincoli: soltanto `codex/sito-completo`; dati sintetici e integrazioni simulate; nessuna lettura `.env`, migrazione su database reale, modifica Calendar, incasso, commit/push o deploy inclusi. Nuovi nomi Python in inglese. Fonte delle scelte durevoli: docs/DECISIONS.md.
