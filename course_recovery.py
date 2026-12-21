"""D-159 invitations with explicit application dependencies."""
from copy import deepcopy
from datetime import datetime, timedelta
import json
import secrets
VERSION = '2026-12-16-recovery'


def applies(extra):
    return extra.get('condizioni_corso_versione') == VERSION


def without_received_credit(extra):
    result = deepcopy(extra)
    if result.get('received_credit_excluded'):
        return result
    credit = sum(c['amount_cents'] for c in result.get('weaning_credits_received', []))
    if credit:
        result['balance_cents'] = result.get('balance_cents', 0) + credit
        if result.get('weaning_family'):
            result['weaning_family']['paid_cents'] -= credit
        result['received_credit_excluded'] = True
    return result


def recovery_preview(source):
    """One normalized economic snapshot for consent and persisted recovery."""
    extra = without_received_credit(source.extra_dict())
    if source.corso_tipo == 'bls-d' and extra.get('adult_count', 1) > 1:
        # The paid parent order covers several individual registrations.
        quote = deepcopy(extra['offer_quote'])
        for key in ('total_cents', 'due_cents', 'balance_cents'):
            quote[key] //= extra['adult_count']
        extra['offer_quote'] = quote
        extra['adult_count'] = 1
    return extra


def install(app, env):
    from flask import abort, request, render_template, redirect, url_for, make_response
    from flask_login import login_required
    db = env['db']
    Registration, Course, Invitation = (env[k] for k in ('IscrizioneCorso', 'Corso', 'CourseRecoveryInvitation'))
    now = env['utc_now']

    def start(course):
        local = datetime.fromisoformat(course.data + 'T' + (course.ora or '00:00'))
        return local.replace(tzinfo=env['FUSO_ORARIO']).astimezone(env['UTC_TIMEZONE']).replace(tzinfo=None)

    def eligible(registration):
        extra = registration.extra_dict()
        return (applies(extra) and extra.get('full_cancel_d159') and extra.get('recovery_pending') and not extra.get('recovery_used')
                and registration.stato == 'Annullato' and not registration.archiviata_il
                and not registration.dati_anonimizzati_il and registration.corso_tipo != 'baby-first-aid')

    def next_edition(registration):
        source = registration.corso
        if not source:
            return None
        return next((c for c in Course.query.filter(Course.archiviato_il.is_(None),
            Course.stato.in_(('Aperto', 'Completo'))).order_by(Course.data, Course.ora, Course.id).all()
            if env['same_course_activity'](source, c) and (c.data, c.ora or '', c.id) >
            (source.data, source.ora or '', source.id)), None)

    def holds_by_course(course_ids):
        if not course_ids:
            return {}
        totals = db.select(Invitation.edition_id, db.func.sum(Invitation.seats)).where(
            Invitation.edition_id.in_(course_ids),
            db.or_(Invitation.sent_at.isnot(None), Invitation.reserved_at.isnot(None)),
            Invitation.hold_until > now(), Invitation.completed_registration_id.is_(None),
            Invitation.send_status.notin_(['Rinunciato', 'Riserva liberata']),
        ).group_by(Invitation.edition_id)
        return dict(db.session.execute(totals).all())

    def holds(course_id):
        return holds_by_course([course_id]).get(course_id, 0)

    def lock_for_decline(registration_id):
        # A first invitation may be created while we wait for the source lock.
        # Reacquire the complete ordered course set before touching its hold.
        while True:
            edition_id = db.session.scalar(db.select(Invitation.edition_id).where(
                Invitation.source_registration_id == registration_id))
            registration, courses = env['lock_course_registration'](registration_id, edition_id)
            invitation = Invitation.query.filter_by(source_registration_id=registration_id).populate_existing().with_for_update().first()
            if invitation and invitation.edition_id not in courses:
                db.session.rollback()
                continue
            return registration, courses

    def release_declined_hold(registration):
        # Caller holds source and invited edition locks, then the registration.
        invitation = Invitation.query.filter_by(source_registration_id=registration.id).populate_existing().with_for_update().first()
        if invitation:
            if invitation.completed_registration_id:
                abort(409, description='Il recupero è già completato: gestisci la nuova pratica.')
            # Keep original send and expiry evidence, but remove current occupancy.
            invitation.send_status = 'Rinunciato'

    def room(course, seats, invitation=None):
        capacity = course.capienza_massima or env['catalog'].CAPACITY.get(env['catalog'].edition_key(course), 0)
        if env['catalog'].edition_key(course) == 'svezzamento':
            capacity = min(capacity, 8)
        own = invitation.seats if (invitation and (invitation.sent_at or invitation.reserved_at) and invitation.hold_until > now()
            and invitation.send_status not in {'Rinunciato', 'Riserva liberata'}) else 0
        return env['_posti_attivi_corso'](course.id) - own + seats <= capacity

    def send_invitation(registration, edition):
        registration, courses = env['lock_course_registration'](registration.id, edition.id)
        edition = courses[edition.id]
        following = next_edition(registration)
        if not eligible(registration) or not following or following.id != edition.id:
            abort(409)
        invitation = Invitation.query.filter_by(source_registration_id=registration.id).populate_existing().with_for_update().first()
        if invitation and invitation.edition_id != edition.id:
            abort(409, description='Invito già legato a un’edizione: verifica manualmente le modifiche dello Studio.')
        if not invitation:
            invitation = Invitation(source_registration_id=registration.id, edition_id=edition.id,
                token=secrets.token_urlsafe(36), seats=registration.posti_richiesti or 1)
            db.session.add(invitation)
            db.session.flush()
        if (invitation.completed_registration_id or start(edition) - now() < timedelta(days=7)
                or not room(edition, invitation.seats, invitation)):
            db.session.commit()
            return False
        if invitation.send_status in {'Rinunciato', 'Riserva liberata'}:
            abort(409)
        Delivery = env['AgendaDelivery']
        active = Delivery.query.filter_by(entity='IscrizioneCorso', entity_id=registration.id,
                                          action='recovery_invite').filter(
            Delivery.state.in_(['pending', 'sending', 'review'])).first()
        if active:
            db.session.commit()
            return False
        if not registration.email:
            invitation.send_status = 'Indirizzo mancante'
            db.session.commit()
            return False
        if not invitation.reserved_at:
            invitation.reserved_at = now()
        invitation.hold_until = invitation.hold_until or invitation.reserved_at + timedelta(days=7)
        invitation.send_status = 'In preparazione'
        notifications = env['CourseNotifications']()
        notifications.enqueue(registration, 'recovery_invite', invitation_id=invitation.id)
        db.session.commit()
        return notifications.send(registration, 'recovery_invite', env['_send_agenda_action']) is True

    def deliver_invitation(registration, invitation_id):
        preview = db.session.get(Invitation, invitation_id)
        if preview is None or preview.source_registration_id != registration.id:
            return False
        registration, courses = env['lock_course_registration'](registration.id, preview.edition_id)
        invitation = Invitation.query.filter_by(id=invitation_id).populate_existing().with_for_update().one()
        edition = courses[invitation.edition_id]
        if (not eligible(registration) or invitation.completed_registration_id
                or invitation.send_status in {'Rinunciato', 'Riserva liberata'}
                or not invitation.hold_until or invitation.hold_until <= now()
                or edition.archiviato_il or edition.stato not in ('Aperto', 'Completo')
                or start(edition) <= now()
                or not room(edition, invitation.seats, invitation)):
            db.session.rollback()
            return False
        deadline = invitation.hold_until
        body = (f'{edition.titolo} · {edition.data} {edition.ora or ""}\n'
                f'Sede: {getattr(edition, "luogo", "") or "Contatta lo Studio"}\n'
                f'Riserva fino al {deadline.isoformat()} UTC. Dopo la scadenza il link vale solo per questa edizione, nei posti disponibili. '
                'Composizione, quota, acconto e saldo restano quelli originari. Un solo recupero: una seconda rinuncia comporta la perdita definitiva dell’acconto.\n'
                + url_for('course_recovery_complete', token=invitation.token, _external=True))
        try:
            sent = env['_invia_email_tracciata'](env['Message'](
                subject='Invito al recupero', recipients=[registration.email], body=body),
                'IscrizioneCorso', registration.id, commit_before_send=False) if registration.email else False
        except Exception:
            db.session.rollback()
            invitation = db.session.get(Invitation, invitation_id)
            invitation.send_status = 'Da verificare'
            db.session.commit()
            raise
        invitation.send_status = 'Inviato' if sent else 'Da verificare'
        if sent and not invitation.sent_at:
            invitation.sent_at = now()
        db.session.commit()
        return sent is True

    def complete_recovery(token, form):
        invitation = Invitation.query.filter_by(token=token).first_or_404()
        source, courses = env['lock_course_registration'](invitation.source_registration_id, invitation.edition_id)
        invitation = Invitation.query.filter_by(id=invitation.id).populate_existing().with_for_update().one()
        edition = courses[invitation.edition_id]
        if invitation.completed_registration_id:
            return db.session.get(Registration, invitation.completed_registration_id)
        if (not (invitation.sent_at or invitation.reserved_at) or not eligible(source) or edition.archiviato_il
                or edition.stato not in ('Aperto', 'Completo') or not env['same_course_activity'](source.corso, edition)
                or start(edition) <= now()
                or not room(edition, invitation.seats, invitation)):
            abort(409, description='Edizione non disponibile. Contatta lo Studio.')
        if not form.get('conditions') or not form.get('privacy'):
            abort(400, description='Conferma condizioni e informativa privacy.')
        phone, email = form.get('telefono', '').strip(), form.get('email', '').strip()
        if not env['_telefono_valido'](phone) or len(phone) > 20 or not env['_email_valida'](email) or len(email) > 100:
            abort(400)
        billing = deepcopy(source.billing_details)
        if not billing:
            group_source = db.session.get(Registration, source.extra_dict().get('group_booking_id')) if source.extra_dict().get('group_booking_id') else None
            billing = deepcopy(group_source.billing_details) if group_source else None
        if not billing:
            try:
                billing = env['read_billing_details'](form)
            except ValueError as error:
                abort(400, description=str(error))
        extra = recovery_preview(source)
        if extra.get('weaning_family'):
            from course_workshops import weaning_details
            family = extra['weaning_family']
            values = form.to_dict()
            values.update(weaning_adults=str(family['adults']), weaning_children=str(len(family['child_ids'])))
            try:
                current = weaning_details(values, now())
            except ValueError as error:
                abort(400, description=str(error))
            for child, child_id in zip(current['children'], family['child_ids']):
                child['id'] = child_id
            extra['weaning'] = current
        if extra.get('academy'):
            from academy_forms import participant_details
            values = form.to_dict()
            for key in ('first_name', 'last_name'):
                values['academy_' + key] = extra['academy'][key]
            try:
                extra['academy'] = participant_details(values)
            except ValueError as error:
                abort(400, description=str(error))
        if form.get('course_notes'):
            if len(form['course_notes']) > 2000:
                abort(400)
            extra['recovery_course_notes'] = form['course_notes'].strip()
        for key in ('questionnaire_received', 'questionnaire_on_time', 'questionnaire_reminder',
                    'receipt_positions', 'weaning_reductions', 'weaning_credits_received', 'nexi_payment', 'nexi_quote'):
            extra.pop(key, None)
        extra.update(recovery_pending=False, recovery_used=True, recovery_source_id=source.id,
            recovery_invitation_id=invitation.id, recovery_accepted_at=now().isoformat())
        copy_fields = ('persona_id', 'persona_v2_id', 'nome', 'codice_fiscale', 'partecipazione',
                       'consenso_immagini', 'billing_details')
        recovered = Registration(**{key: deepcopy(getattr(source, key)) for key in copy_fields},
            corso_id=edition.id, corso_tipo=edition.tipo, corso_titolo=edition.titolo,
            data_corso=env['_etichetta_data_corso'](edition), telefono=phone, email=email,
            posti=invitation.seats, posti_richiesti=invitation.seats, consenso_privacy=True,
            stato='Confermato', dati_extra=json.dumps(extra, ensure_ascii=False))
        recovered.billing_details = billing
        db.session.add(recovered)
        db.session.flush()
        if source.persona_v2:
            for kind, value in (('telefono', phone), ('email', email)):
                env['queue_patient_contact_review'](source.persona_v2, kind, value)
            env['_sync_patient_privacy_consent'](source.persona_v2, 'IscrizioneCorso', recovered)
        invitation.completed_registration_id = recovered.id
        notifications = env['CourseNotifications']()
        notifications.enqueue(recovered, 'confirm')
        db.session.commit()
        notifications.send(recovered, 'confirm', env['_send_agenda_action'])
        return recovered

    @app.route('/admin/recuperi', methods=['GET', 'POST'])
    @login_required
    def course_recovery_admin():
        if env['showcase_enabled']():
            abort(404)
        if request.method == 'POST':
            if not env['validate_csrf_token']():
                abort(400)
            for id in sorted(set(request.form.getlist('registration_id', type=int))):
                registration = db.get_or_404(Registration, id)
                if request.form.get('action') == 'contacted':
                    registration, _ = env['lock_course_registration'](id)
                    if not eligible(registration):
                        abort(409)
                    extra = registration.extra_dict()
                    extra['recovery_contact'] = 'Contattato'
                    registration.dati_extra = json.dumps(extra)
                    db.session.commit()
                elif request.form.get('action') == 'release_hold':
                    registration, _ = env['lock_course_registration'](id)
                    invitation = Invitation.query.filter_by(source_registration_id=id).populate_existing().with_for_update().first()
                    Delivery = env['AgendaDelivery']
                    deliveries = Delivery.query.filter_by(entity='IscrizioneCorso', entity_id=id,
                        action='recovery_invite').with_for_update().all()
                    if (invitation is None or invitation.completed_registration_id
                            or any(row.state == 'sending' for row in deliveries)):
                        abort(409)
                    invitation.send_status = 'Riserva liberata'
                    for row in deliveries:
                        if row.state in {'review', 'pending'}:
                            row.state = 'resolved' if row.state == 'review' else 'obsolete'
                    db.session.commit()
                    env['registra_modifica']('liberazione_riserva_recupero', 'IscrizioneCorso', id)
                elif request.form.get('action') == 'send':
                    edition = next_edition(registration)
                    if edition:
                        send_invitation(registration, edition)
                else:
                    abort(400)
            return redirect(url_for('course_recovery_admin'))
        rows = [(r, next_edition(r), Invitation.query.filter_by(source_registration_id=r.id).first())
                for r in Registration.query.filter_by(stato='Annullato').all() if eligible(r)]
        return render_template('admin/course_recovery.html', rows=rows)

    @app.route('/recupero-corso/<token>', methods=['GET', 'POST'])
    @env['limiter'].limit('30 per minute')
    def course_recovery_complete(token):
        if env['showcase_enabled']():
            abort(404)
        invitation = Invitation.query.filter_by(token=token).first_or_404()
        registration = db.get_or_404(Registration, invitation.source_registration_id)
        edition = db.get_or_404(Course, invitation.edition_id)
        completed = None
        if request.method == 'POST':
            if not env['validate_csrf_token']():
                abort(400)
            completed = complete_recovery(token, request.form)
        response = make_response(render_template('course_recovery.html', registration=registration,
            edition=edition, invitation=invitation, completed=completed, academy_fields=env['ACADEMY_FIELDS'],
            recovery_preview=recovery_preview(registration)))
        response.headers.update({'X-Robots-Tag': 'noindex, nofollow', 'Referrer-Policy': 'no-referrer', 'Cache-Control': 'no-store'})
        return response

    return dict(holds=holds, holds_by_course=holds_by_course, send_invitation=send_invitation, deliver_invitation=deliver_invitation, complete_recovery=complete_recovery,
                lock_for_decline=lock_for_decline, release_declined_hold=release_declined_hold)
