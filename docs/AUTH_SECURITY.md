# Hardening autenticazione e configurazione (patch 0004)

## Profili consentiti

| FLASK_ENV | APP_ENV |
| --- | --- |
| development / default | development |
| production | staging o production |
| testing | testing (imposto dalla configurazione) |
| paz_a2_postgres_testing | testing (imposto dalla configurazione) |
| payment_sandbox | payment_sandbox (imposto dalla configurazione) |
| paypal_sandbox | paypal_sandbox (imposto dalla configurazione) |

Il controllo viene effettuato prima dell'inizializzazione delle estensioni e
ripetuto nel gate runtime. Un profilo production senza APP_ENV esplicito non
parte: non usare development come fallback per un deployment. I valori
operativi attesi sono già presenti nei blueprint Render versionati. Non
modificare in automatico il pannello Render: verificare la configurazione
reale con il committente prima di un deploy autorizzato.

PUBLIC_BASE_URL, se presente in staging, e obbligatorio in produzione, deve
essere un'origine HTTPS senza credenziali, query, frammenti o percorsi (porta
standard 443). Il mittente SMTP deve corrispondere esattamente all'indirizzo
approvato, non soltanto contenerlo nella stringa del nome visualizzato.

## Autenticazione

Il login mantiene Flask-Login, CSRF, hashing, limite per IP, cookie sicuri in
produzione e durata esistente. Rifiuta campi mancanti o eccessivamente lunghi
prima della query e della verifica password. Per username non esistenti
esegue comunque una verifica su un hash fittizio locale, così da ridurre la
possibile enumerazione temporale; non è una garanzia di tempi identici.

Dopo un login valido vengono eliminati i dati della sessione anonima prima
di creare lo stato autenticato. I redirect `next` sono ricondotti a percorsi
locali; quelli esterni o ambigui vengono rifiutati. La Basic Auth staging
confronta byte UTF-8 senza generare errori per input Unicode non corrispondenti.
La sessione Flask resta un cookie firmato: questo intervento non introduce
una revoca server-side dei cookie già emessi.

## Verifiche e rollout

Eseguire in ambiente virtuale isolato (senza database, email o Calendar reali):

```sh
python -m pytest -q tests/test_auth_security.py
python -m pytest -q tests/test_app.py -k 'login or staging or validazione or user_loader'
python -m pytest -q
node --test tests/js/*.test.js
git diff --check
```

Verificare manualmente login/logout, navigazione con più schede, flussi
pubblici e modalità vetrina/full. Non eseguire il bootstrap admin o il deploy
su ambienti reali durante il collaudo. In una copia isolata configurare i
profili come sopra e usare il comando esistente `flask --app app validate-config`.

## Gate MFA e rischi residui

MFA non è attivata né implementata da questa tranche. Prima di introdurla:
progettare l'enrollment e la revoca per account individuali, scegliere TOTP o
passkey, prevedere recovery codes monouso protetti, recupero documentato,
limiti dei tentativi, audit minimizzato e test anti-replay. Collaudare tutto
su database isolato; non imporre il secondo fattore live senza approvazione
esplicita e procedura di recupero verificata. Non aggiungere un bypass MFA.

Restano da verificare la trust chain del reverse proxy e la allowlist host
reale (incluso il health check Render), la revoca server-side delle sessioni,
la scadenza assoluta, il rate limiting distribuito e la copertura auth/CSRF
completa. Non dichiarare questi gate chiusi. Nessuna modifica di schema,
credenziale reale o attivazione di pagamenti è richiesta da questa patch.
