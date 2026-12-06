"""Run a local-only PayPal experiment without loading .env or real integrations."""

import argparse
import json
import os
from pathlib import Path
import secrets
import sys


def main():
    parser = argparse.ArgumentParser(description='Collaudo locale PayPal a rate per il sonno.')
    parser.add_argument('--credentials-file', type=Path)
    parser.add_argument('--port', type=int, default=5059)
    parser.add_argument('--probe', action='store_true')
    args = parser.parse_args()
    os.environ['PYTHON_DOTENV_DISABLED'] = '1'
    os.environ['FLASK_ENV'] = 'paypal_sandbox'
    os.environ['DISABLE_SCHEDULER'] = 'true'
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    credentials = {}
    if args.credentials_file:
        try:
            credentials = json.loads(args.credentials_file.read_text())
            if not all(isinstance(credentials.get(key), str) and credentials[key].strip()
                       for key in ('client_id', 'client_secret')):
                raise ValueError()
        except (OSError, ValueError):
            parser.error('Il file deve contenere client_id e client_secret sandbox non vuoti.')
    if args.probe:
        from paypal_sandbox_gateway import PayPalError, PayPalSandboxClient
        try:
            PayPalSandboxClient(credentials.get('client_id'), credentials.get('client_secret')).authenticate()
        except PayPalError:
            print('Accesso sandbox non riuscito. Nessun pagamento avviato.')
            return 1
        print('Accesso sandbox riuscito. Nessun pagamento avviato.')
        return 0

    from app import app, db, CallSonno, utc_now, timedelta
    app.config.update(PAYPAL_SANDBOX_CLIENT_ID=credentials.get('client_id'),
                      PAYPAL_SANDBOX_CLIENT_SECRET=credentials.get('client_secret'))
    with app.app_context():
        db.create_all()
        token = secrets.token_urlsafe(48)
        db.session.add(CallSonno(
            nome='Famiglia di prova', telefono='0000000000', email='famiglia@example.invalid',
            eta_bambino_mesi=8, difficolta_principale='Prova sintetica', consenso_privacy=True,
            data='2026-12-01', ora='10:00', stato='Conclusa', proposta_tipo='percorso',
            proposta_token=token, proposta_scade_il=utc_now() + timedelta(days=7),
        ))
        db.session.commit()
    print('Collaudo PayPal: solo sandbox, dati in memoria, email simulate, Calendar disabilitato.')
    print(f'Proposta: http://127.0.0.1:{args.port}/offerta-sonno/{token}')
    app.run(host='127.0.0.1', port=args.port, debug=False, use_reloader=False, threaded=False)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
