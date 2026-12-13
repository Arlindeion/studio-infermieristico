# Svezzamento familiare — revisione D-151

Base `31311d8`, ramo `codex/sito-completo`. Implementazione autorizzata il
13 dicembre 2026; vetrina e artefatti preesistenti in `output/` esclusi.

## Standards e frontend

Regole commerciali centralizzate nel catalogo; lettura dei dati dei bambini
in `course_workshops.py`; contabilità delle riduzioni in `weaning_families.py`.
Nessuna nuova dipendenza o tabella. Riutilizzati layout, controlli, token e
tipografia esistenti. Il controllo indipendente non ha individuato blocchi
frontend; i campi condizionali ereditano correttamente la disabilitazione del
fieldset del bambino non partecipante.

Verificati nel browser a 1440/390 px i passaggi due→uno→due, la conservazione
dei valori, svezzamento Sì/No/Altro, allergie Sì/No, quote e saldo, riduzione e
credito applicato. Nessun errore JavaScript osservato nel percorso collaudato.

## Spec e contabilità

Coperti prezzi/acconti delle quattro composizioni, massimo otto bambini,
riduzioni senza aumenti o sostituzioni di bambini, preavviso, credito e perdita,
uso singolo nella prossima edizione, stessa anagrafica, scadenza, login/CSRF,
pagamenti manuali e conservazione dei documenti originali. Dati del checkout
inclusi nell’impronta dell’ordine; nessuna chiamata di rimborso automatico.

La revisione indipendente ha individuato due casi corretti con regressioni
prima fallite e poi superate:

- Lista d’attesa confermata senza pagamento: nessun acconto da cui generare
  credito. Le richieste pubbliche partono con versato zero e solo il pagamento
  verificato aggiorna l’importo; le modalità manuali dichiarano il versamento.
- Credito ricevuto sul saldo: non diventa acconto da riportare a una terza
  edizione. Il totale coperto e l’acconto effettivamente versato sono distinti.

La rilettura finale non ha individuato ulteriori difetti backend significativi.
Per un saldo già interamente versato, l’eventuale eccedenza oltre la regola
dell’acconto viene segnalata all’admin, senza inventare una politica di rimborso.

Evidenze finali e limiti di rilascio nella [roadmap](../../ROADMAP.md).
