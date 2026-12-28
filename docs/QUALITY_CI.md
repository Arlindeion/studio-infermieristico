# Controlli automatici di qualità e sicurezza

Patch 0003 del consolidamento tecnico. Nessuna modifica di deploy, configurazione
Render, database o integrazione reale. I workflow operano su pull request, push
su `main` e `codex/sito-completo`, oltre all’avvio manuale; i token GitHub hanno sola lettura. Non viene usato
`pull_request_target` e le credenziali checkout non restano nella copia di lavoro.

## Gate e baseline

| Controllo | Politica iniziale |
| --- | --- |
| Pytest (SQLite isolato), Node test | Bloccanti; preservati nel workflow pre-release |
| Ruff E9/F63/F7/F82 | Bloccante per errori di correttezza selezionati |
| Ruff E/F/I/B/UP e format | Informativi per i rilievi; errore di esecuzione bloccante |
| Bandit | Bloccante per rilievi contemporaneamente HIGH severity e HIGH confidence; altri da triage |
| pip-audit | Bloccante per advisory rilevati o audit incompleto; nessuna esclusione |
| Gitleaks | Bloccante per snapshot versionato e nuovi commit, anche in caso di errore dello scanner |
| Coverage | Bloccante sotto 81% righe o 71% rami complessivi, oltre ai minimi per modulo |

I gate possono risultare rossi al primo avvio: non aggiungere esclusioni generiche
per ottenere un verde. Per ogni falso positivo documentare motivo, perimetro,
responsabile e scadenza; per un segreto reale revocare/ruotare prima di bonificare.
La protezione del branch e il deploy manuale restano decisioni operative separate:
la presenza di un workflow non rende automaticamente obbligatori i check su GitHub.

## Pillow e CVE-2026-137940

Il 22 dicembre 2026 la versione stabile 13.0.0 è ancora interessata da
[CVE-2026-137940](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9).
`requirements.txt` fissa temporaneamente l'archivio della
[correzione ufficiale](https://github.com/python-pillow/Pillow/commit/f1d7ae17507a9131ee5f7599dd045a6ef4d40e08)
con SHA-256. La build si identifica come 13.1.0.dev0 e non è pubblicata su PyPI.
Per questo `pip-audit` interroga OSV in modalità stretta per tutte le dipendenze.
Non ci sono esclusioni. L'assenza di segnalazioni per una versione di sviluppo
non prova la correzione, che va verificata sulla revisione sorgente.
Alla prima release stabile corretta tornare ai pacchetti PyPI, aggiornare il minimo
e ripetere audit, test di caricamento immagini e generazione PDF.

## Copertura complessiva

Il gate globale confronta i conteggi interi prima dell’arrotondamento.
Rifiuta conteggi mancanti, negativi, booleani, non interi, copertura superiore
al totale e assenza di misure dei rami. Il fallimento del controllo produce
un codice di uscita diverso da zero. Le soglie iniziali conservative sono
81% delle righe e 71% dei rami, ricavate dai collaudi locali della serie.
Non impediscono ogni piccolo calo sopra questi valori. Aumentarle dopo
miglioramenti misurati sulla stessa suite SQLite. L’obiettivo di accettazione
resta 85% e 75%, documentato in [REFACTOR_ACCEPTANCE.md](REFACTOR_ACCEPTANCE.md).

I push al ramo completo attivano entrambi i workflow. I check remoti devono
essere verificati sulla revisione pubblicata. L’avvio automatico non configura
la protezione del ramo e non distribuisce il sito.

## Misurazione dei sottoprocessi

La copertura include anche i processi Python avviati dai test, ad esempio le
migrazioni Flask CLI su SQLite sintetico. `patch = subprocess` e `parallel = True`
registrano le esecuzioni separate; `coverage combine` unisce i dati prima del
report e dei gate. Le soglie esistenti non vengono abbassate. Confrontare i
risultati successivi usando la stessa configurazione di misurazione.

## Riproduzione locale

In un ambiente virtuale dedicato, con dati esclusivamente sintetici:

```bash
python -m pip install -r requirements.txt -r requirements-ci.txt
FLASK_ENV=testing DISABLE_SCHEDULER=true PYTHON_DOTENV_DISABLED=1 python -m coverage run -m pytest -q
python -m coverage combine
python -m coverage report
python -m coverage json -o coverage.json
python scripts/ci_quality.py coverage coverage.json
node --test tests/js/*.test.js
ruff check --target-version py314 --select E9,F63,F7,F82 --statistics .
python scripts/ci_quality.py ruff
python scripts/ci_quality.py bandit
python scripts/ci_quality.py audit
```

Per dettagli Ruff eseguire `ruff check --target-version py314 --select E,F,I,B,UP .`
e `ruff format --target-version py314 --check .`. Per i dettagli Bandit e
pip-audit eseguire i tool direttamente in un terminale privato, senza copiare
output grezzi in ticket, chat, CI o repository. L'audit risolve le dipendenze
runtime di `requirements.txt`; non certifica l'ambiente già installato su Render.
Le versioni dirette degli strumenti CI sono fissate; il lock transitivo e gli
hash delle dipendenze restano da consolidare.

Gitleaks usa l'immagine ufficiale fissata a digest (workflow quality-security).
Il pin deve riferirsi al manifest eseguibile `linux/amd64` del runner, non a una
voce `unknown/unknown` di tipo `attestation-manifest`. Il digest precedente
`e4037a…` era un’attestazione: il pull falliva con «mismatched image rootfs and
manifest layers» prima della scansione. Il pin della stessa versione v8.30.1
ora usa il manifest `b109bc…`, verificato nell’indice del registry ufficiale.
Per aggiornamenti confrontare piattaforma e tipo del descriptor con la
[pagina ufficiale del pacchetto](https://github.com/gitleaks/gitleaks/pkgs/container/gitleaks).
Per una scansione locale impostare `GITLEAKS_IMAGE` con il valore del workflow ed
eseguire `bash scripts/ci_secret_scan.sh current` (snapshot di HEAD, non file
locali non versionati). Per la cronologia eseguire `bash scripts/ci_secret_scan.sh
history` dopo aver acquisito tutte le ref autorizzate. In GitHub Actions usare
Run workflow e selezionare `scan_history`. La scansione storica è separata dai
check ordinari; non equivale alla rimozione dei segreti storici. Non mostrare
né esportare i risultati grezzi; il container scanner non ha accesso alla rete.

## Limiti e prossimi passi

- Non vengono pubblicati report grezzi degli scanner; le statistiche non sono
  prova di assenza di dati personali. PDF, immagini, archivi e dati clinici
  richiedono un'ispezione dedicata. I log nativi dei test vanno mantenuti sintetici.
- GitHub Actions analizza le ref effettivamente ottenute dal checkout, non ref
  cancellate, cache, fork o oggetti irraggiungibili. Le scansioni a pattern non
  sostituiscono la revisione manuale né la rotazione delle credenziali.
- Patch 0012: minimi di copertura su quattordici moduli, incluse le sincronizzazioni Calendar dei corsi, e job PostgreSQL
  obbligatorio per i gruppi di accettazione. Misurare la baseline globale sul
  candidato; vedere [REFACTOR_ACCEPTANCE.md](REFACTOR_ACCEPTANCE.md).
- Bandit esclude la directory dei test per i gate di sicurezza del runtime;
  Gitleaks comprende i test versionati. Type checking, Playwright e scansione
  indipendente della storia restano interventi successivi.
- Nessuna esecuzione CI storica costituisce prova del nuovo workflow. Richiedere
  esiti verdi sulla revisione effettiva e riesaminare periodicamente gli strumenti.
