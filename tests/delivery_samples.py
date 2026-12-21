"""Explicit operator verification for synthetic delivery acceptance tests."""
import secrets
from flask import g
from datetime import timedelta


def verify_and_retry(site, client=None):
    client = client or site.app.test_client()
    operator = site.Admin.query.filter_by(username='delivery-review-qa').first()
    if operator is None:
        operator = site.Admin(username='delivery-review-qa', password='synthetic-unused')
        site.db.session.add(operator)
        site.db.session.commit()
    csrf = secrets.token_hex(16)
    with client.session_transaction() as session:
        session.update(_user_id=str(operator.id), _fresh=True, _csrf_token=csrf)
    # The outer app fixture persists g across test-client requests. Reload the
    # user from the new synthetic session before exercising the real route.
    g.pop('_login_user', None)
    for event in site.RegistroEvento.query.filter_by(categoria='agenda_delivery', risolto_il=None).all():
        response = client.post(f'/admin/errore/{event.id}/risolvi', data={
            '_csrf_token': csrf, 'delivery_action': 'retry',
            'nota_risoluzione': 'Verificato sul servizio simulato che il messaggio non è stato accettato',
        })
        assert response.status_code == 302 and '/admin/login' not in response.location
        assert event.risolto_il is not None
    site.AgendaDelivery.query.filter_by(state='pending').update({
        'available_at': site.utc_now() - timedelta(seconds=1),
    })
    site.db.session.commit()
    return site.recover_agenda_deliveries()
