# Blueprint Flask — prima estrazione (patch 0010)

Dipende dalle patch 0001–0009, in particolare dal registry ORM condiviso
introdotto dalla 0009 e dal composition root della 0008. Non cambia schema,
variabili d'ambiente, modalità vetrina o `gunicorn app:app`.

## Confine introdotto

- `studio_routes/public_pages.py`: 11 pagine informative, compreso il redirect
  storico della pagina nascita; contenuti forniti esplicitamente mediante
  `PublicPageData`, senza importare `app.py`.
- `studio_routes/booking_confirmations.py`: sei pagine di conferma in sola lettura.
  La call conserva il recupero del record associato alla sessione e le iscrizioni
  conservano il parametro `lista_attesa`.
- `endpoint_contract.py`: manifest esplicito, non euristico, dei 17 endpoint.
- `studio_routes/registration.py`: registra Blueprint Flask nativi; gli alias
  storici sono esclusivamente regole `build_only`. Non registrano un secondo
  handler, non si applicano al matching e non aggirano `before_request`,
  Talisman o il rate limiting globale.

Gli endpoint di dispatch sono ora `public_pages.<nome>` e
`booking_confirmations.<nome>`. I vecchi `url_for('<nome>')`, URL generati,
query string, anchor, import delle funzioni da `app` e redirect restano validi.
Gli alias non sono nuovi elementi in `app.view_functions`; chi ispeziona il
registry deve usare il nome canonico. Il template base usa `legacy_endpoint`
per preservare CSS, navigazione, modalità pagina e CTA; il middleware vetrina
usa lo stesso mapping esplicito senza ampliare la propria allowlist. Non usare
`split('.')[-1]` per classificare gli endpoint: normalizzerebbe anche route
estranee e potrebbe alterare il controllo della vetrina.

La registrazione avviene prima dell'avvio dello scheduler. Le pagine GET
migrano con HEAD e OPTIONS automatici; i POST di prenotazione, autenticazione,
questionari, pagamenti, gestione amministrativa e tutte le rispettive policy
rimangono nei controller precedenti. Nessuna nuova dipendenza. Il resto di
`app.py` resta deliberatamente un composition root legacy, non ancora una
factory dell'intera applicazione multi-istanza.

## Collaudo locale

Applicare in ordine dopo le patch precedenti; usare un ambiente virtuale e DB
esclusivamente di prova, con invio email e scheduler disabilitati.

```sh
export FLASK_ENV=testing DISABLE_SCHEDULER=true PYTHON_DOTENV_DISABLED=1
python -m pytest -q tests/test_endpoint_contract.py
python -m pytest -q tests/test_blueprint_registration.py tests/test_blueprint_routes.py
python -m pytest -q tests/test_public_showcase.py tests/test_confirmation_csrf.py
python -m pytest -q
node --test tests/js/*.test.js
git diff --check
```

Verificare anche la resa delle 17 route con i template effettivi: classi body,
link attivi, CTA mobile, termini, modalità vetrina, redirect storico 301,
assenza di doppio dispatch e blocco delle route di prenotazione in vetrina.
La suite Flask completa è condizione per approvare il merge. Il manifest
puro è testabile anche senza Flask; non sostituisce le prove di integrazione.

## Seguito

Estrarre prima l'autenticazione e le route amministrative per dominio usando
dipendenze esplicite; mantenere i controlli CSRF/login/rate-limit e verificare
ogni confronto con `request.endpoint`. Rinviare la conversione dei POST
transazionali finché i test di concorrenza PostgreSQL non siano disponibili.
Non procedere a deploy o scritture su servizi reali come parte del collaudo.
