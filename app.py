import hashlib
import logging
import calendar as calendar_module
import click
import csv
import io
import json
import re
import textwrap
from html import unescape
from urllib.parse import urlsplit
from xml.etree import ElementTree
from flask import (
    Flask, Response, abort, current_app, flash, jsonify, redirect, render_template,
    request, session, url_for, make_response,
)
from dotenv import load_dotenv
import os
import secrets
import threading
import time
from collections import defaultdict
from zoneinfo import ZoneInfo
from apscheduler.schedulers.background import BackgroundScheduler
import icalendar
import google_auth_httplib2
import httplib2
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
load_dotenv()
from academy_forms import ACADEMY_CHECKBOXES, ACADEMY_FIELDS, PHOTO_PROMPT, academy_pdf, participant_details, portrait_bytes
from course_workshops import MANUAL_PAYMENTS, WEANING_DECLARATION, WEANING_METHODS, weaning_details
from weaning_families import new_family, reduce_family
from billing import BILLING_FIELDS, BillingError, read_billing_details
from config import config
from flask_sqlalchemy import SQLAlchemy
try:
    from flask_migrate import Migrate
except ImportError:  # Flask-Migrate è dichiarato in requirements, ma resta opzionale in locale finché non reinstalli.
    Migrate = None
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from flask_mail import Mail, Message
from datetime import datetime, date, time as datetime_time, timedelta, timezone
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.middleware.proxy_fix import ProxyFix
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_talisman import Talisman
from sqlalchemy import event, false as sql_false, inspect as sa_inspect, text as sql_text, tuple_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as SASession, selectinload
from patient_backfill import (
    BackfillModels,
    PatientBackfillError,
    apply_backfill_plan,
    build_backfill_plan,
    delete_plan_file,
    dry_run_result,
    paths_equivalent,
    read_plan_file_secure,
    resolve_code_revision,
    write_plan_file,
    write_report_file,
)
from patient_cutover_preflight import (
    PAZ_A4_ALEMBIC_REVISION,
    build_patient_cutover_preflight,
)
from patient_service import (
    AmbiguousPatientMatchError,
    find_active_patient_by_tax_code,
    load_patient_practice_counts,
)
from patient_data import (
    ANONYMIZED_PERSON_PLACEHOLDER,
    PatientDataValidationError,
    normalize_email_address,
    normalize_patient_name,
    normalize_phone_number,
    normalize_tax_code,
    validate_relationship_role,
    validate_sex_code,
)
from sleep_terms import (
    SLEEP_TERMS_SECTIONS,
    sections_for_version,
    SLEEP_TERMS_UPDATED_LABEL,
    SLEEP_TERMS_VERSION,
)
from payment_sandbox import register_payment_sandbox
import course_catalog as catalog
from nexi_checkout import register_nexi_checkout, nexi_only_mode, checkout_ready, quote_for_edition, read_edition_pricing
from paypal_sleep_sandbox import register_paypal_sleep_sandbox
from public_showcase import register_public_showcase, showcase_enabled
from course_payment_sandbox import (
    COURSE_PRICES, deposit_quote, register_course_payment_sandbox, staging_course_sandbox_enabled,
)
from course_terms import (
    COURSE_TERMS_VERSION, COURSE_TERMS_UPDATED_LABEL, COURSE_TERMS_SECTIONS,
    LAB_UPDATES_CONSENT_TEXT,
    COURSE_PHOTO_CONSENT_TEXT,
    ACTIVITY_TERMS, course_terms_document,
)

# Configurazione del logging: su Render si usa soltanto stdout/stderr. Il file
# locale resta disponibile in sviluppo e non viene mai usato come archivio.
config_name = os.environ.get('FLASK_ENV', 'development')
log_handlers = [logging.StreamHandler()]
if config_name == 'development':
    log_handlers.insert(0, logging.FileHandler('app.log'))
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(levelname)s:%(name)s: %(message)s',
    handlers=log_handlers,
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.jinja_env.globals.update(academy_choices=tuple(ACADEMY_CHECKBOXES) + ('Altro',), academy_fields=ACADEMY_FIELDS,
                             manual_payments=MANUAL_PAYMENTS, weaning_declaration=WEANING_DECLARATION,
                             weaning_methods=WEANING_METHODS)
app.jinja_env.globals['course_capacity'] = catalog.CAPACITY
app.jinja_env.globals['course_prices'] = catalog.PRICES
app.jinja_env.globals['weaning_family_quotes'] = {
    f'{adults}:{children}': catalog.catalog_quote('svezzamento', adults, children=children)
    for adults in (1, 2) for children in (1, 2)
}
app.jinja_env.globals['uses_catalog_fees'] = catalog.uses_catalog_fees
app.jinja_env.globals["billing_field_specs"] = BILLING_FIELDS


def current_course_document(course_type):
    if not showcase_enabled() and course_type == 'accompagnamento-nascita':
        return dict(key=course_type, version=catalog.VERSION, updated_label=catalog.UPDATED_LABEL, slug=None,
                    title='Condizioni dell’open day nascita', sections=(('Open day gratuito', (
                    'La richiesta riguarda soltanto la data dell’open day scelta. Lo Studio conferma il posto via email. L’iscrizione al percorso completo avviene direttamente con lo Studio.',)),))
    if not showcase_enabled() and course_type == 'laboratorio-infanzia':
        return dict(key=course_type, slug='laboratori', title='Condizioni di iscrizione ai laboratori',
                    version=catalog.VERSION, updated_label=catalog.UPDATED_LABEL, sections=(('Iscrizione al laboratorio', (
                    'La quota e il saldo sono indicati nel modulo dell’edizione scelta. Per il laboratorio di svezzamento consulta le condizioni dedicate.',)),))
    if not showcase_enabled() and course_type in catalog.NAMES:
        return catalog.terms_document(course_type)
    return course_terms_document(course_type)


def course_terms_url(course_type=None):
    document = current_course_document(course_type)
    if document['slug']:
        return url_for('activity_course_terms', activity=document['slug'])
    return url_for('condizioni_iscrizione_corsi')


app.jinja_env.globals['course_terms_url'] = course_terms_url

# Caricamento della configurazione
app.config.from_object(config[config_name])
if config_name == 'paz_a2_postgres_testing':
    dedicated_url = app.config.get('SQLALCHEMY_DATABASE_URI')
    if (
        not app.config.get('PAZ_A2_POSTGRES_TEST_URL_IS_EXPLICIT')
        or not isinstance(dedicated_url, str)
        or not dedicated_url.startswith('postgresql')
    ):
        raise RuntimeError(
            'PAZ-A2 PostgreSQL test config richiede PAZ_A2_TEST_DATABASE_URL esplicito.'
        )
if config_name == 'production':
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

# Limite applicativo aggregato per IP sulle sole richieste dinamiche. I limiti
# più stretti dei moduli vengono applicati separatamente ai soli POST.
def _escludi_dal_limite_generale():
    return request.endpoint in {'static', 'healthz'}


limiter = Limiter(
    get_remote_address,
    app=app,
    application_limits=["10000 per day", "1000 per hour"],
    application_limits_exempt_when=_escludi_dal_limite_generale,
    headers_enabled=True,
    storage_uri="memory://",
)

# Protezione CSRF
def generate_csrf_token():
    if '_csrf_token' not in session:
        session['_csrf_token'] = secrets.token_hex(32)
    return session['_csrf_token']


def validate_csrf_token():
    """Validate the submitted form token without consuming the session token."""
    supplied = request.form.get('_csrf_token')
    expected = session.get('_csrf_token')
    return bool(
        supplied and supplied.isascii() and expected
        and secrets.compare_digest(expected, supplied)
    )


app.jinja_env.globals['csrf_token'] = generate_csrf_token

# La configurazione email (server, porta, TLS, username, password, mittente)
# è già definita in config.py a partire dalle variabili d'ambiente in .env.
# NON va duplicata/sovrascritta qui: farlo renderebbe inutile qualsiasi
# modifica al file .env. Assicurati che nel tuo .env siano presenti sia
# MAIL_USERNAME che MAIL_PASSWORD.

class MailWithRecipientOverride(Mail):
    """Redirect every outgoing message to the configured test recipient."""

    def send(self, message):
        recipient = current_app.config.get('MAIL_RECIPIENT_OVERRIDE')
        if recipient:
            message.recipients = [recipient.strip()]
            message.cc = []
            message.bcc = []
            message.reply_to = recipient.strip()
        return super().send(message)


db = SQLAlchemy(app)
mail = MailWithRecipientOverride(app)
migrate = Migrate(app, db) if Migrate else None
scheduler = BackgroundScheduler()
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.session_protection = 'basic'

talisman = Talisman(
    app,
    content_security_policy={
        'default-src': "'self'",
        'style-src': ["'self'", "'unsafe-inline'"],
        'script-src': ["'self'", "https://w.behold.so", "https://www.googletagmanager.com"],
        'connect-src': [
            "'self'",
            "https://feeds.behold.so",
            "https://www.google-analytics.com",
            "https://region1.google-analytics.com",
            "https://analytics.google.com",
        ],
        'img-src': [
            "'self'",
            "data:",
            "https://behold.pictures",
            "https://cdn2.behold.pictures",
            "https://*.cdninstagram.com",
            "https://www.google-analytics.com",
        ],
        'media-src': ["'self'", "https://*.cdninstagram.com"],
        'font-src': ["'self'"],
        'frame-src': ["'self'", "https://www.google.com"],
    },
    force_https=config_name == 'production',
    session_cookie_secure=os.environ.get('FLASK_ENV') == 'production',
    session_cookie_http_only=True,
    session_cookie_samesite='Lax',
    # Le URL dei questionari e delle proposte contengono token privati.
    # La policy globale evita il leak anche se Talisman sovrascrive altri hook.
    referrer_policy='no-referrer',
)


# Only fixed public pages can initialize GA4; new routes are excluded by default.
ANALYTICS_PUBLIC_PAGES = {
    '/': 'S.C. Studio Infermieristico',
    '/chi-sono': 'Selene Campetta',
    '/faq': 'Domande frequenti',
    '/consulenze-online': 'Consulenza del sonno infantile',
    '/prestazioni-infermieristiche': 'Prestazioni infermieristiche',
    '/iscrizione-corsi': 'Corsi in presenza',
    '/corso-accompagnamento-nascita': 'Open day percorso nascita',
    '/iscrizione-corsi/blsd': 'Corso BLS-D',
    '/iscrizione-corsi/disostruzione-pediatrica': 'Disostruzione pediatrica',
    '/iscrizione-corsi/accompagnamento-nascita': 'Open day percorso nascita',
    '/iscrizione-corsi/laboratorio-infanzia': 'Laboratori infanzia',
    '/iscrizione-corsi/svezzamento': 'Laboratorio di svezzamento',
    '/iscrizione-corsi/baby-first-aid': 'Baby First Aid',
    '/iscrizione-corsi/incontro-sonno': 'Incontro sul sonno infantile',
}


@app.context_processor
def inject_tracking_config():
    analytics_title = ANALYTICS_PUBLIC_PAGES.get(request.path) if request.method == 'GET' else None
    consent_controls = bool(analytics_title) or (request.method == 'GET' and request.endpoint == 'privacy')
    return {
        'google_analytics_id': app.config.get('GOOGLE_ANALYTICS_ID') if consent_controls else None,
        'analytics_page_title': analytics_title,
        'public_url': public_url,
        'prestazioni_categorie': PRESTAZIONI_CATEGORIE,
        'servizi_prenotabili': SERVIZI_PRENOTABILI,
        'showcase_mode': showcase_enabled(),
    }


# ─── COSTANTI ───

PRESTAZIONI_CATEGORIE = [
    {
        'nome': 'Terapie e somministrazioni',
        'slug': 'terapie-somministrazioni',
        'prestazioni': [
            {'nome': 'Iniezione intramuscolare', 'prezzo': '12 €'},
            {'nome': 'Iniezione sottocutanea', 'prezzo': '10 €'},
            {'nome': 'Terapia infusionale / flebo', 'prezzo': 'da 20 €'},
            {'nome': 'Posizionamento accesso venoso', 'prezzo': '15 €'},
            {'nome': 'Gestione e medicazione PICC/CVC', 'prezzo': 'da 25 €'},
            {'nome': 'Lavaggio e mantenimento PICC/CVC', 'prezzo': 'da 20 €'},
            {'nome': 'Gestione della terapia farmacologica', 'prezzo': 'su valutazione'},
        ],
    },
    {
        'nome': 'Medicazioni',
        'slug': 'medicazioni',
        'nota': 'Il prezzo può variare in base alle condizioni della lesione, al tempo necessario e ai materiali utilizzati.',
        'prestazioni': [
            {'nome': 'Medicazione semplice', 'prezzo': '15 €'},
            {'nome': 'Medicazione chirurgica', 'prezzo': 'da 20 €'},
            {'nome': 'Rimozione punti di sutura o graffette', 'prezzo': '20 €'},
            {'nome': 'Medicazione avanzata di lesioni complesse', 'prezzo': 'da 30 €'},
            {'nome': 'Valutazione infermieristica della lesione', 'prezzo': '20 €'},
            {'nome': 'Cambio o gestione cannula tracheostomica', 'prezzo': 'da 25 €'},
        ],
    },
    {
        'nome': 'Controlli e diagnostica',
        'slug': 'controlli-diagnostica',
        'prestazioni': [
            {'nome': 'Controllo parametri vitali', 'prezzo': '10 €'},
            {'nome': 'Glicemia capillare', 'prezzo': '5 €'},
            {'nome': 'Elettrocardiogramma con referto', 'prezzo': '20 €'},
            {'nome': 'Holter pressorio 24 ore', 'prezzo': '55 €'},
            {'nome': 'Holter ECG 24 ore', 'prezzo': '80 €'},
            {'nome': 'Profilo lipidico capillare', 'prezzo': '20 €'},
            {'nome': 'Emoglobina glicata - HbA1c', 'prezzo': '15 €'},
            {'nome': 'Vitamina D', 'prezzo': '20 €'},
            {'nome': 'PSA', 'prezzo': '15 €'},
            {'nome': 'Profilo tiroideo TSH, FT3 e FT4', 'prezzo': '30 €'},
        ],
    },
    {
        'nome': 'Altre prestazioni',
        'slug': 'altre-prestazioni',
        'prestazioni': [
            {'nome': 'Lavaggio auricolare', 'prezzo': '30 €'},
            {'nome': 'Clistere evacuativo', 'prezzo': '30 €'},
            {'nome': 'Gestione stomia', 'prezzo': 'da 20 €'},
            {'nome': 'Gestione PEG', 'prezzo': 'da 20 €'},
            {'nome': 'Cateterismo vescicale', 'prezzo': 'da 25 €'},
            {'nome': 'Sostituzione catetere vescicale', 'prezzo': 'da 30 €'},
            {'nome': 'Educazione del caregiver', 'prezzo': 'da 30 €'},
            {'nome': 'Consulenza infermieristica', 'prezzo': '30 € all’ora'},
        ],
    },
]

SERVIZI_PRENOTABILI = [
    prestazione['nome']
    for categoria in PRESTAZIONI_CATEGORIE
    for prestazione in categoria['prestazioni']
]

# Mantiene validi i nomi usati dalle richieste create prima del nuovo listino.
SERVIZI_VALIDI = list(dict.fromkeys(SERVIZI_PRENOTABILI + [
    'Flebo e terapia infusionale',
    'Medicazione complessa',
    'Assistenza domiciliare',
    'Gestione terapia farmacologica',
]))

STATI_VALIDI = ['Confermato', 'Annullato', 'In attesa']
STATI_APPUNTAMENTO_ADMIN = ['In attesa', 'Confermato', 'Concluso', 'Assente', 'Annullato']
STATI_CALL_SONNO_VALIDI = ['In attesa', 'Confermata', 'Annullata', 'Conclusa']
FORMULE_SONNO = {
    'mirata': 'Consulenza mirata',
    'percorso': 'Percorso sonno personalizzato',
    'affiancamento': 'Percorso sonno con affiancamento',
}
PREZZI_SONNO_CENTESIMI = {
    'mirata': 7500,
    'percorso': 20000,
    'affiancamento': 32000,
}
TIPI_PROPOSTA_SONNO = {
    'mirata': 'Consulenza mirata',
    'percorso': 'Percorso di 60 giorni',
}
STATI_PAGAMENTO_SONNO = ['Non avviato', 'In attesa', 'Confermato', 'Rimborsato parziale', 'Rimborsato']
FASI_PERCORSO_SONNO = {
    'non_avviato': ('Lavoro non iniziato', 20000),
    'diario_preparato': ('Diario elaborato, prima call non svolta', 15000),
    'prima_call': ('Prima call svolta e diario consegnato', 10000),
    'seconda_call': ('Prima e seconda call svolte', 5000),
    'terza_call': ('Terza call svolta', 0),
}
GIORNI_VALIDITA_PROPOSTA_SONNO = 7
DIFFICOLTA_SONNO = [
    'Addormentamento difficile la sera',
    'Risvegli notturni frequenti',
    'Pisolini difficili o brevi',
    'Addormentamento solo con forte supporto (braccio/seno)',
    'Cambiamenti / regressioni / distacchi',
    'Altro',
]
RUOLI_RICHIEDENTE_SONNO = [
    'Genitore con responsabilità genitoriale',
    'Tutore legale',
]
DURATE_DIFFICOLTA_SONNO = [
    'Da meno di 2 settimane',
    'Da 2 a 4 settimane',
    'Da 1 a 3 mesi',
    'Da più di 3 mesi',
    'Da sempre o quasi',
]
QUESTIONARIO_SONNO_LABELS = {
    'nome_bambino': 'Nome del bambino',
    'data_nascita': 'Data di nascita',
    'nascita': 'Nascita e prematurità',
    'eta_corretta': 'Età corretta',
    'gestione_sonno': 'Chi gestisce il sonno',
    'alimentazione': 'Alimentazione',
    'poppate_notturne': 'Poppate o pasti notturni',
    'addormentamento_seno': 'Addormentamento al seno',
    'risveglio_mattino': 'Risveglio del mattino',
    'pisolini': 'Pisolini',
    'routine_serale': 'Routine serale',
    'ora_addormentamento': 'Orario di addormentamento',
    'cambiamenti_routine': 'Cambiamenti della routine',
    'dove_si_addormenta': 'Dove si addormenta',
    'dove_dorme': 'Dove dorme',
    'supporti_addormentamento': 'Supporti per addormentarsi',
    'risvegli_dettaglio': 'Risvegli',
    'riaddormentamento': 'Come si riaddormenta',
    'risveglio_precoce': 'Risveglio precoce',
    'durata_difficolta': 'Durata della difficoltà',
    'tentativi_fatti': 'Tentativi già fatti',
    'eventi_recenti': 'Eventi recenti',
    'momento_piu_difficile': 'Momento più difficile',
    'cambiamento_desiderato': 'Cambiamento desiderato',
    'cosa_non_cambiare': 'Cosa non cambiare',
    'partecipanti_consulenza': 'Partecipanti alla consulenza',
    'condizioni_note': 'Condizioni già valutate',
    'terapie_indicazioni': 'Terapie o indicazioni',
    'professionisti_coinvolti': 'Professionisti coinvolti',
    'note_finali': 'Note finali',
}
DURATA_CALL_SONNO_MINUTI = 20
BLOCCO_CALL_SONNO_MINUTI = 30
ORARI_CALL_SONNO = [
    f'{ora:02d}:{minuto:02d}'
    for ora in [8, 9, 10, 11, 12, 15, 16, 17, 18]
    for minuto in [0, 30]
]
STATI_ISCRIZIONE_VALIDI = ['Nuova', 'Contattato', 'Confermato', 'Lista attesa', 'Invitato', 'Annullato']
STATI_LISTA_ATTESA = {'Lista attesa', 'Invitato'}
NON_OCCUPYING_REGISTRATION_STATUSES = frozenset(STATI_LISTA_ATTESA | {'Annullato'})
STATI_ISCRIZIONE_DA_GESTIRE = {'Nuova', 'Contattato', 'Lista attesa', 'Invitato'}
STATI_CORSO_VALIDI = ['Aperto', 'Completo', 'Chiuso', 'Annullato', 'Concluso']
STATI_PERCORSO_ACCOMPAGNAMENTO_VALIDI = ['Bozza', 'Aperto', 'Chiuso', 'Concluso']
VERSIONE_INFORMATIVA_PRIVACY = '2026-12-13'
VERSIONE_CONDIZIONI_ISCRIZIONE_CORSI = COURSE_TERMS_VERSION
GIORNI_CONSERVAZIONE_RICHIESTE = 180
GIORNI_CONSERVAZIONE_CORSI_E_SONNO = 365
GIORNI_CONSERVAZIONE_PRENOTAZIONI = 730
TIPI_SOGGETTO_IMMAGINI = {'Adulto', 'Minore'}
STATI_RICHIESTA_AZIENDA = [
    'Nuova',
    'Contattata',
    'Qualificata',
    'Proposta inviata',
    'Confermata',
    'Chiusa',
]
TIPI_ORGANIZZAZIONE = [
    'Azienda',
    'Associazione',
    'Scuola o servizio educativo',
    'Gruppo privato',
    'Altro',
]
SEDI_AZIENDA = [
    'Presso lo studio',
    'Presso l’organizzazione',
    'Da valutare insieme',
]
MESI_ITALIANI = ['gennaio', 'febbraio', 'marzo', 'aprile', 'maggio', 'giugno', 'luglio', 'agosto', 'settembre', 'ottobre', 'novembre', 'dicembre']
GIORNI_SETTIMANA_BREVI = ['Lun', 'Mar', 'Mer', 'Gio', 'Ven', 'Sab', 'Dom']

TIPI_RICHIESTA_CORSO = {
    'richiesta_iscrizione': 'Richiesta iscrizione',
    'open_day': 'Open day',
    'iscrizione_effettiva': 'Iscrizione effettiva',
    'ricontatto': 'Da ricontattare',
}

CORSI_ADMIN_TIPI = {
    'bls-d': {
        'label': 'BLSD',
        'titolo': 'BLSD',
        'durata_ore': 5,
    },
    'disostruzione-pediatrica': {
        'label': 'Disostruzione pediatrica e tagli sicuri',
        'titolo': 'Disostruzione pediatrica e tagli sicuri',
        'durata_ore': 2.5,
    },
    'accompagnamento-nascita': {
        'label': 'Corso di accompagnamento alla nascita',
        'titolo': 'Corso di accompagnamento alla nascita',
        'durata_ore': 2,
    },
    'laboratorio-infanzia': {
        'label': "Laboratorio per l'infanzia",
        'titolo': "Laboratorio per l'infanzia",
        'durata_ore': 2,
    },
}

FORMAZIONE_AZIENDA_TIPI = {
    'bls-d': 'BLSD',
    'disostruzione-pediatrica': 'Disostruzione pediatrica e tagli sicuri',
    'altro': 'Altro corso o progetto da valutare',
}

CORSI_ISCRIVIBILI = {
    'bls-d': {
        'titolo': 'Corso BLSD',
        'partecipazione_options': ['Iscrizione individuale'],
    },
    'disostruzione-pediatrica': {
        'titolo': 'Disostruzione pediatrica e tagli sicuri',
        'partecipazione_options': list(COURSE_PRICES),
    },
    'accompagnamento-nascita': {
        'titolo': 'Corso di accompagnamento alla nascita',
    },
    'laboratorio-infanzia': {
        'titolo': 'Laboratori svezzamento, gioco e sviluppo',
        'partecipazione_options': ['Iscrizione individuale'],
    },
}

CORSI_SLUG_PUBBLICI = {
    'bls-d': 'blsd',
}

COURSE_INTEREST_TOPICS = {
    'disostruzione-tagli-sicuri': {
        'label': 'Disostruzione pediatrica e tagli sicuri',
        'course_type': 'disostruzione-pediatrica',
    },
    'blsd': {
        'label': 'BLSD',
        'course_type': 'bls-d',
    },
    'accompagnamento-nascita': {
        'label': 'Accompagnamento alla nascita',
        'course_type': 'accompagnamento-nascita',
    },
    'laboratori': {
        'label': "Laboratori per l'infanzia",
        'course_type': 'laboratorio-infanzia',
    },
    'gioco-sviluppo': {
        'label': 'Gioco e sviluppo',
        'course_type': 'laboratorio-infanzia',
    },
}

COURSE_INTEREST_TOPIC_BY_TYPE = {
    'disostruzione-pediatrica': 'disostruzione-tagli-sicuri',
    'bls-d': 'blsd',
    'accompagnamento-nascita': 'accompagnamento-nascita',
    'laboratorio-infanzia': 'laboratori',
}

for course_key in ('baby-first-aid', 'incontro-sonno'):
    CORSI_ADMIN_TIPI[course_key] = dict(label=catalog.NAMES[course_key], titolo=catalog.NAMES[course_key], durata_ore=None)
    CORSI_ISCRIVIBILI[course_key] = dict(titolo=catalog.NAMES[course_key])
    COURSE_INTEREST_TOPIC_BY_TYPE[course_key] = course_key

STUDIO_MAP_EMBED_SRC = "https://www.google.com/maps?q=Via%20C.%20D%27Agnese%2043%2C%2065015%20Montesilvano%20PE&output=embed"
STUDIO_MAP_LINK = "https://www.google.com/maps/search/?api=1&query=Via%20C.%20D%27Agnese%2043%2C%2065015%20Montesilvano%20PE"


FAQ_ITEMS = [
    {
        'id': 'corsi-disponibili',
        'question': 'Quali corsi in presenza sono disponibili per famiglie, genitori e aziende?',
        'answer': "Puoi scegliere tra BLSD, disostruzione pediatrica e tagli sicuri, corso di accompagnamento alla nascita e laboratori per l'infanzia. Ogni pagina indica a chi è rivolto il corso, che cosa si fa e come richiedere l'iscrizione.",
        'link_href': '/iscrizione-corsi',
        'link_text': 'Scopri i corsi',
    },
    {
        'id': 'iscrizione-corsi-online',
        'question': 'Come funziona l\'iscrizione online ai corsi?',
        'answer': "Dalla pagina corsi scegli il corso, compili il modulo e invii la richiesta. Se c'è una data aperta, la richiesta viene collegata a quella data; se non ci sono date disponibili, puoi lasciare i tuoi dati e ti ricontatterò quando si apre una nuova possibilità.",
        'link_href': '/iscrizione-corsi',
        'link_text': 'Vai alle iscrizioni',
    },
    {
        'id': 'blsd-privati-aziende',
        'question': 'Come posso iscrivermi a un corso BLSD o richiederlo per un\'azienda?',
        'answer': "Se partecipi come privato, usa il modulo di iscrizione individuale per una delle date aperte. Per aziende e gruppi, contatta direttamente lo studio per concordare sede, data e numero di partecipanti.",
        'link_href': '/iscrizione-corsi/blsd',
        'link_text': 'Vedi BLSD',
    },
    {
        'id': 'disostruzione-pediatrica-tagli-sicuri',
        'question': 'A cosa serve il corso di disostruzione pediatrica e tagli sicuri?',
        'answer': "Il corso aiuta genitori, nonni e caregiver a conoscere le manovre di disostruzione su lattante e bambino e a ridurre il rischio a tavola con indicazioni pratiche sui tagli sicuri degli alimenti.",
        'link_href': '/iscrizione-corsi/disostruzione-pediatrica',
        'link_text': 'Scopri disostruzione pediatrica',
    },
    {
        'id': 'accompagnamento-nascita-open-day',
        'question': 'Come funziona il corso di accompagnamento alla nascita?',
        'answer': "Si comincia con un open day gratuito, durante il quale conosci il percorso e puoi fare domande. Se scegli il corso completo, puoi iscriverti direttamente con lo studio.",
        'link_href': '/iscrizione-corsi/accompagnamento-nascita',
        'link_text': 'Vai all\'open day',
    },
    {
        'id': 'percorso-privato-accompagnamento-nascita',
        'question': "L’iscrizione all’open day vale anche per il percorso completo?",
        'answer': "L’iscrizione online riserva la partecipazione al solo open day. Per il percorso di 9+1 incontri rivolgiti allo studio. Riceverai via email il promemoria di ogni appuntamento.",
        'link_href': '/iscrizione-corsi/accompagnamento-nascita',
        'link_text': 'Scopri il percorso nascita',
    },
    {
        'id': 'durata-corsi',
        'question': 'Quanto durano i corsi?',
        'answer': "La durata dipende dal tipo di corso: il BLSD dura 5 ore, disostruzione pediatrica e tagli sicuri dura circa 2 ore e 30 minuti, i laboratori per l'infanzia durano circa 2 ore, mentre il corso completo di accompagnamento alla nascita è una serie di 9 incontri con infermiera, ostetrica, psicologa, osteopata e nutrizionista.",
        'link_href': '/iscrizione-corsi',
        'link_text': 'Vedi i corsi',
    },
    {
        'id': 'consulenza-sonno-infantile',
        'question': 'Quando può essere utile una consulenza sul sonno infantile?',
        'answer': "La consulenza può essere utile quando addormentamento, risvegli o pisolini sono difficili da capire. La call gratuita serve a raccontare la difficoltà principale e verificare se il servizio è adatto alla famiglia.",
        'link_href': '/consulenze-online',
        'link_text': 'Scopri la consulenza del sonno',
    },
    {
        'id': 'consulenze-online-presenza',
        'question': 'La consulenza sul sonno è online o in presenza?',
        'answer': "Selene Campetta offre la consulenza sul sonno infantile online alle famiglie di tutta Italia e in presenza nel suo studio a Montesilvano, in provincia di Pescara.",
        'link_href': '/consulenze-online',
        'link_text': 'Vedi consulenze',
    },
    {
        'id': 'prenotare-prestazione-infermieristica',
        'question': 'Come posso prenotare una prestazione infermieristica?',
        'answer': "Dalla pagina Prenota inserisci i tuoi dati, scegli la prestazione, la data e l'orario, poi invii la richiesta. L'appuntamento è fissato solo dopo la conferma dello studio.",
        'link_href': '/prenota',
        'link_text': 'Vai alla prenotazione',
    },
    {
        'id': 'prenotazione-corsi',
        'question': 'La pagina Prenota serve anche per iscriversi ai corsi?',
        'answer': 'No. La pagina Prenota è dedicata alle prestazioni sanitarie. Le iscrizioni ai corsi, agli open day e alle richieste di ricontatto hanno un flusso separato nella sezione Corsi e iscrizioni.',
        'link_href': '/iscrizione-corsi',
        'link_text': 'Vai ai corsi',
    },
    {
        'id': 'prestazioni-disponibili',
        'question': 'Quali prestazioni infermieristiche posso prenotare?',
        'answer': 'Puoi richiedere iniezioni intramuscolari e sottocutanee, flebo e terapie infusionali, medicazioni semplici o complesse, controllo dei parametri vitali, assistenza domiciliare e supporto nella gestione della terapia farmacologica. Per gli interventi a domicilio contatta lo studio: zona e fattibilità vengono valutate prima di fissare l’appuntamento.',
        'link_href': '/prestazioni-infermieristiche',
        'link_text': 'Vedi le prestazioni',
    },
    {
        'id': 'giorni-orari-prenotabili',
        'question': 'In quali giorni e orari posso prenotare un appuntamento?',
        'answer': "Gli appuntamenti sono prenotabili dal lunedì al venerdì negli orari disponibili del calendario. Il sabato l'ultimo orario prenotabile è le 11:30. Domeniche e festivi non sono prenotabili.",
        'link_href': '/prenota',
        'link_text': 'Controlla gli orari disponibili',
    },
    {
        'id': 'dopo-invio-prenotazione',
        'question': 'Cosa succede dopo aver inviato una prenotazione sanitaria?',
        'answer': "Dopo l'invio, lo studio verifica manualmente disponibilità e indicazioni necessarie. L'appuntamento è fissato quando ricevi la conferma.",
        'link_href': '/prenota',
        'link_text': 'Invia una richiesta',
    },
    {
        'id': 'privacy-dati-sanitari',
        'question': 'Come vengono trattati i dati personali e sanitari inviati dal sito?',
        'answer': "I dati inseriti nei moduli vengono usati per gestire prenotazioni, iscrizioni ai corsi e comunicazioni necessarie. I dati sanitari sono trattati come dati particolari ai sensi del GDPR e l'invio richiede l'accettazione dell'informativa privacy.",
        'link_href': '/privacy',
        'link_text': 'Leggi la privacy',
    },
    {
        'id': 'dove-si-trova-studio',
        'question': 'Dove si trova S.C. Studio Infermieristico e come posso contattarlo?',
        'answer': "Lo studio si trova in Via C. D'Agnese 43 a Montesilvano, in provincia di Pescara. Puoi contattarmi al numero 3806317175 o tramite il pulsante WhatsApp presente sul sito.",
        'map_embed_src': STUDIO_MAP_EMBED_SRC,
        'link_href': 'https://wa.me/393806317175',
        'link_text': 'Scrivimi su WhatsApp',
        'link_external': True,
    },
]

# Slot orari prenotabili (durata 30 minuti ciascuno). È la stessa lista
# mostrata nei menu a tendina di prenota.html e modifica_appuntamento.html.
ORARI_DISPONIBILI = [
    '08:00', '08:30', '09:00', '09:30', '10:00', '10:30',
    '11:00', '11:30', '12:00', '12:30', '15:00', '15:30',
    '16:00', '16:30', '17:00', '17:30', '18:00', '18:30',
]
DURATA_SLOT_MINUTI = 30
APPOINTMENT_DURATION_MIN_MINUTES = 1
APPOINTMENT_DURATION_MAX_MINUTES = 480
DURATA_CORSO_DEFAULT_ORE = 2
FESTIVI_FISSI = {
    (1, 1),    # Capodanno
    (1, 6),    # Epifania
    (4, 25),   # Festa della Liberazione
    (5, 1),    # Festa dei Lavoratori
    (6, 2),    # Festa della Repubblica
    (8, 15),   # Ferragosto
    (11, 1),   # Ognissanti
    (12, 8),   # Immacolata
    (12, 25),  # Natale
    (12, 26),  # Santo Stefano
}

FUSO_ORARIO = ZoneInfo('Europe/Rome')
UTC_TIMEZONE = timezone.utc


def utc_now():
    """Return an unambiguous UTC instant for timezone-naive DB columns."""
    return datetime.now(UTC_TIMEZONE).replace(tzinfo=None)


def format_euro(cents):
    if cents is None:
        return ''
    euros = cents / 100
    return f'{euros:,.2f} €'.replace(',', 'X').replace('.', ',').replace('X', '.')


def _formule_per_proposta_sonno(proposal_type):
    if proposal_type == 'mirata':
        return ['mirata']
    if proposal_type == 'percorso':
        return ['percorso', 'affiancamento']
    return []


def _paypal_link_sonno(formula):
    if not app.config.get('SONNO_PAYPAL_ENABLED', False):
        return None
    config_key = {
        'mirata': 'PAYPAL_LINK_SONNO_MIRATA',
        'percorso': 'PAYPAL_LINK_SONNO_PERCORSO',
        'affiancamento': 'PAYPAL_LINK_SONNO_AFFIANCAMENTO',
    }.get(formula)
    value = app.config.get(config_key) if config_key else None
    if not value:
        return None
    parsed = urlsplit(value)
    return value if parsed.scheme == 'https' and parsed.netloc else None


def _bonifico_sonno_configurato():
    return bool(app.config.get('BONIFICO_INTESTATARIO') and app.config.get('BONIFICO_IBAN'))


def _cognome_prenotante(nome_completo):
    parti = str(nome_completo or '').split()
    if len(parti) <= 1:
        return parti[0] if parti else ''
    return ' '.join(parti[1:])


def _causale_bonifico_sonno(call):
    formula = FORMULE_SONNO.get(call.formula_scelta, call.formula_scelta or '')
    return f'{formula} - {_cognome_prenotante(call.nome)}'


def _proposta_sonno_valida(call):
    return bool(
        call.proposta_token
        and call.proposta_scade_il
        and call.proposta_scade_il >= utc_now()
        and call.proposta_revocata_il is None
    )


def _data_avvio_lavoro_sonno(call):
    if not call.pagamento_confermato_il or not call.questionario:
        return None
    questionario_compilato_il = call.questionario.compilato_il
    if call.avvio_anticipato:
        return questionario_compilato_il
    return max(
        questionario_compilato_il,
        call.pagamento_confermato_il + timedelta(days=14),
    )


def _rimborso_whatsapp_centesimi(call, reference_time=None):
    if call.formula_scelta != 'affiancamento':
        return 0
    if not call.supporto_whatsapp_attivato_il:
        return 12000
    elapsed = max(
        1,
        ((reference_time or utc_now()).date() - call.supporto_whatsapp_attivato_il.date()).days + 1,
    )
    if elapsed <= 15:
        return 9000
    if elapsed <= 30:
        return 6000
    if elapsed <= 45:
        return 3000
    return 0


def _rimborso_sonno_centesimi(call, reference_time=None):
    reference_time = reference_time or utc_now()
    if (
        call.pagamento_confermato_il
        and not call.avvio_anticipato
        and reference_time < call.pagamento_confermato_il + timedelta(days=14)
    ):
        return call.prezzo_centesimi or PREZZI_SONNO_CENTESIMI.get(call.formula_scelta)
    if call.formula_scelta == 'mirata':
        return None
    percorso = FASI_PERCORSO_SONNO.get(
        call.fase_percorso or 'non_avviato',
        FASI_PERCORSO_SONNO['non_avviato'],
    )[1]
    return percorso + _rimborso_whatsapp_centesimi(call, reference_time)


def local_now():
    """Return the current civil time in Italy for business-calendar rules."""
    return datetime.now(FUSO_ORARIO)


def local_now_naive():
    """Return Italian wall time for legacy business-deadline columns."""
    return local_now().replace(tzinfo=None)


def local_today():
    return local_now().date()


def as_local_time(value):
    """Convert a persisted UTC instant to Europe/Rome, including DST rules."""
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC_TIMEZONE)
    return value.astimezone(FUSO_ORARIO)


@app.template_filter('local_timestamp')
def format_local_timestamp(value, format_string='%d/%m/%Y %H:%M %Z'):
    local_value = as_local_time(value)
    return local_value.strftime(format_string) if local_value else ''


@app.template_filter('iso_local_timestamp')
def format_iso_local_timestamp(value):
    return format_local_timestamp(datetime.fromisoformat(value)) if value else ''


def calcola_pasqua(anno):
    a = anno % 19
    b = anno // 100
    c = anno % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mese = (h + l - 7 * m + 114) // 31
    giorno = ((h + l - 7 * m + 114) % 31) + 1
    return date(anno, mese, giorno)


def is_festivo(giorno):
    return (
        giorno.weekday() == 6
        or (giorno.month, giorno.day) in FESTIVI_FISSI
        or giorno == calcola_pasqua(giorno.year) + timedelta(days=1)
    )


def orario_prenotabile(data_str, ora):
    try:
        giorno = datetime.strptime(data_str, '%Y-%m-%d').date()
    except ValueError:
        return False

    if ora not in ORARI_DISPONIBILI or is_festivo(giorno):
        return False

    if giorno.weekday() == 5 and ora > '11:30':
        return False

    return True


def parse_appointment_duration(value):
    try:
        duration_minutes = int(value)
    except (TypeError, ValueError):
        return None
    if (
        duration_minutes < APPOINTMENT_DURATION_MIN_MINUTES
        or duration_minutes > APPOINTMENT_DURATION_MAX_MINUTES
    ):
        return None
    return duration_minutes


def is_appointment_interval_bookable(data_str, ora, duration_minutes):
    if not orario_prenotabile(data_str, ora):
        return False
    try:
        start, end = _intervallo_locale(data_str, ora, duration_minutes)
    except (TypeError, ValueError):
        return False

    day = start.date()
    if day.weekday() == 5:
        closing_time = datetime.combine(day, datetime_time(12, 0), tzinfo=FUSO_ORARIO)
        return end <= closing_time

    if start.time() < datetime_time(14, 0):
        closing_time = datetime.combine(day, datetime_time(13, 0), tzinfo=FUSO_ORARIO)
    else:
        closing_time = datetime.combine(day, datetime_time(19, 0), tzinfo=FUSO_ORARIO)
    return end <= closing_time


def orari_non_prenotabili_per_chiusura(data_str):
    try:
        giorno = datetime.strptime(data_str, '%Y-%m-%d').date()
    except ValueError:
        return set(ORARI_DISPONIBILI)

    if is_festivo(giorno):
        return set(ORARI_DISPONIBILI)

    if giorno.weekday() == 5:
        return {ora for ora in ORARI_DISPONIBILI if ora > '11:30'}

    return set()


def is_safe_redirect_target(target):
    """Accept local paths or absolute HTTP(S) URLs pointing to this host."""
    if not target or any(char in target for char in ('\\', '\r', '\n')):
        return False
    try:
        ref_url = urlsplit(request.host_url)
        test_url = urlsplit(target)
    except ValueError:
        return False
    if test_url.scheme:
        return (
            test_url.scheme in {'http', 'https'}
            and test_url.netloc == ref_url.netloc
            and test_url.username is None
            and test_url.password is None
        )
    return target.startswith('/') and not target.startswith('//') and not test_url.netloc

# ─── INTEGRAZIONE GOOGLE CALENDAR (via Arzamed) ───
#
# Arzamed sincronizza appuntamenti e chiusure studio sul calendario Google
# operativo. Il sito usa lo stesso account di servizio sia per leggere gli
# intervalli occupati sia per creare, modificare e cancellare i propri eventi.
# La lettura usa singleEvents=True, così Google espande anche le ricorrenze.

_cache_calendario = {
    'per_data': {},
    'errore_registrato_il': 0.0,
    'circuito_aperto_fino': 0.0,
    'ultimo_errore': None,
}
_lock_stato_calendario = threading.RLock()
_lock_letture_calendario = tuple(threading.Lock() for _ in range(16))
_lock_riconciliazione_admin = threading.Lock()
_ultima_riconciliazione_admin = 0.0


def _invalida_cache_calendario():
    with _lock_stato_calendario:
        _cache_calendario['per_data'].clear()


def _azzera_stato_calendario():
    """Azzera cache e circuito; usato dai test e dopo cambi di configurazione."""
    global _ultima_riconciliazione_admin
    with _lock_stato_calendario:
        _cache_calendario['per_data'].clear()
        _cache_calendario['errore_registrato_il'] = 0.0
        _cache_calendario['circuito_aperto_fino'] = 0.0
        _cache_calendario['ultimo_errore'] = None
    with _lock_riconciliazione_admin:
        _ultima_riconciliazione_admin = 0.0


def _chiave_cache_calendario(data_str):
    return app.config.get('GOOGLE_CALENDAR_ID') or '', data_str


def _lock_lettura_calendario(chiave):
    indice = sum(ord(carattere) for parte in chiave for carattere in parte) % len(
        _lock_letture_calendario
    )
    return _lock_letture_calendario[indice]


def _circuito_calendario_aperto(adesso=None):
    adesso = time.monotonic() if adesso is None else adesso
    with _lock_stato_calendario:
        return adesso < _cache_calendario['circuito_aperto_fino']


def _apri_circuito_calendario(errore):
    adesso = time.monotonic()
    durata = max(1, app.config.get('CALENDARIO_CACHE_ERRORE_SECONDI', 30))
    with _lock_stato_calendario:
        _cache_calendario['circuito_aperto_fino'] = max(
            _cache_calendario['circuito_aperto_fino'],
            adesso + durata,
        )
        _cache_calendario['ultimo_errore'] = type(errore).__name__


def _chiudi_circuito_calendario():
    with _lock_stato_calendario:
        _cache_calendario['circuito_aperto_fino'] = 0.0
        _cache_calendario['ultimo_errore'] = None


def _registra_errore_lettura_calendario(tipo_errore, adesso, durata_cache):
    with _lock_stato_calendario:
        # Il valore 0 indica nessun errore ancora registrato. Un processo
        # avviato da pochi secondi può avere monotonic() < durata_cache.
        ultima_registrazione = _cache_calendario['errore_registrato_il']
        if ultima_registrazione and adesso < ultima_registrazione + durata_cache:
            return
        _cache_calendario['errore_registrato_il'] = adesso
    registra_evento(
        'google_calendar',
        'errore',
        'Lettura del calendario non disponibile; usata la copia in cache quando presente.',
        dettagli={'tipo_errore': tipo_errore},
    )


def _intervalli_cache_fallback(voce_cache, adesso):
    if not voce_cache:
        return []
    durata_stale = max(
        app.config.get('CALENDARIO_CACHE_SECONDI', 300),
        app.config.get('CALENDARIO_CACHE_STALE_SECONDI', 900),
    )
    if adesso <= voce_cache['scaricato_il'] + durata_stale:
        return voce_cache['intervalli']
    return []


def _datetime_evento_google(valore, timezone_evento=None):
    """Normalizza date e dateTime restituite dalla Calendar API."""
    if not valore:
        return None
    if 'T' not in valore:
        return datetime.combine(
            datetime.strptime(valore, '%Y-%m-%d').date(),
            datetime.min.time(),
            tzinfo=FUSO_ORARIO,
        )

    data_ora = datetime.fromisoformat(valore.replace('Z', '+00:00'))
    if data_ora.tzinfo is None:
        try:
            fuso_evento = ZoneInfo(timezone_evento) if timezone_evento else FUSO_ORARIO
        except (KeyError, ValueError):
            fuso_evento = FUSO_ORARIO
        data_ora = data_ora.replace(tzinfo=fuso_evento)
    return data_ora.astimezone(FUSO_ORARIO)


def _intervallo_da_evento_google(evento):
    inizio_dati = evento.get('start') or {}
    fine_dati = evento.get('end') or {}
    inizio = _datetime_evento_google(
        inizio_dati.get('dateTime') or inizio_dati.get('date'),
        inizio_dati.get('timeZone'),
    )
    fine = _datetime_evento_google(
        fine_dati.get('dateTime') or fine_dati.get('date'),
        fine_dati.get('timeZone'),
    )
    if inizio is None:
        return None
    if fine is None:
        fine = inizio
    return inizio, fine, str(evento.get('id') or '')


def _scarica_intervalli_calendario(data_str):
    """Legge via API gli intervalli di un giorno, con cache e fallback stale."""
    try:
        giorno = datetime.strptime(data_str, '%Y-%m-%d').date()
    except (TypeError, ValueError):
        return []

    if not _integrazione_calendar_abilitata():
        return []

    adesso = time.monotonic()
    durata_cache = app.config.get('CALENDARIO_CACHE_SECONDI', 300)
    chiave_cache = _chiave_cache_calendario(data_str)
    with _lock_stato_calendario:
        voce_cache = _cache_calendario['per_data'].get(chiave_cache)
    if voce_cache and adesso < voce_cache['scaricato_il'] + durata_cache:
        return voce_cache['intervalli']

    calendar_id = app.config.get('GOOGLE_CALENDAR_ID')
    if not calendar_id:
        return _intervalli_cache_fallback(voce_cache, adesso)
    if _circuito_calendario_aperto(adesso):
        return _intervalli_cache_fallback(voce_cache, adesso)

    # Più richieste possono arrivare insieme con cache fredda. Una sola legge
    # Google; le altre ricontrollano la cache dopo aver atteso lo stesso giorno.
    with _lock_lettura_calendario(chiave_cache):
        adesso = time.monotonic()
        with _lock_stato_calendario:
            voce_cache = _cache_calendario['per_data'].get(chiave_cache)
        if voce_cache and adesso < voce_cache['scaricato_il'] + durata_cache:
            return voce_cache['intervalli']
        if _circuito_calendario_aperto(adesso):
            return _intervalli_cache_fallback(voce_cache, adesso)

        servizio = _ottieni_servizio_calendario()
        if servizio is None:
            _registra_errore_lettura_calendario(
                'servizio_non_disponibile',
                adesso,
                durata_cache,
            )
            return _intervalli_cache_fallback(voce_cache, adesso)

        inizio_giornata = datetime.combine(giorno, datetime.min.time(), tzinfo=FUSO_ORARIO)
        fine_giornata = inizio_giornata + timedelta(days=1)
        intervalli = []
        page_token = None

        try:
            while True:
                parametri = {
                    'calendarId': calendar_id,
                    'timeMin': inizio_giornata.isoformat(),
                    'timeMax': fine_giornata.isoformat(),
                    'singleEvents': True,
                    'showDeleted': False,
                    'orderBy': 'startTime',
                    'maxResults': 2500,
                }
                if page_token:
                    parametri['pageToken'] = page_token
                richiesta = servizio.events().list(**parametri)
                risposta = _esegui_richiesta_calendario(richiesta)
                for evento in risposta.get('items', []):
                    if evento.get('status') == 'cancelled':
                        continue
                    intervallo = _intervallo_da_evento_google(evento)
                    if intervallo is not None:
                        intervalli.append(intervallo)
                page_token = risposta.get('nextPageToken')
                if not isinstance(page_token, str) or not page_token:
                    break

            with _lock_stato_calendario:
                _cache_calendario['per_data'][chiave_cache] = {
                    'intervalli': intervalli,
                    'scaricato_il': adesso,
                }
            return intervalli
        except Exception as errore:
            logger.error(
                '>>> Errore nella lettura Google Calendar API (%s).',
                type(errore).__name__,
                exc_info=True,
            )
            _registra_errore_lettura_calendario(
                type(errore).__name__,
                adesso,
                durata_cache,
            )
            return _intervalli_cache_fallback(voce_cache, adesso)


def _intervalli_calendario(data_str, ignore_google_event_id=None):
    """Restituisce gli intervalli occupati nel giorno richiesto."""
    return [
        (inizio, fine)
        for inizio, fine, event_id in _scarica_intervalli_calendario(data_str)
        if not ignore_google_event_id or event_id != ignore_google_event_id
    ]


def intervallo_occupato_da_calendario(data_str, ora, durata_minuti, ignore_google_event_id=None):
    try:
        giorno = datetime.strptime(data_str, '%Y-%m-%d').date()
        ore, minuti = map(int, ora.split(':'))
    except (ValueError, TypeError):
        return True
    inizio_slot = datetime.combine(giorno, datetime.min.time(), tzinfo=FUSO_ORARIO).replace(
        hour=ore,
        minute=minuti,
    )
    fine_slot = inizio_slot + timedelta(minutes=durata_minuti)
    return any(
        inizio_slot < fine_evento and inizio_evento < fine_slot
        for inizio_evento, fine_evento in _intervalli_calendario(data_str, ignore_google_event_id)
    )


def orari_occupati_da_calendario(data_str, ignore_google_event_id=None):
    """Restituisce gli slot sanitari da 30 minuti occupati su Calendar."""
    try:
        giorno = datetime.strptime(data_str, '%Y-%m-%d').date()
    except (TypeError, ValueError):
        return set()
    intervalli = _intervalli_calendario(data_str, ignore_google_event_id)
    occupati = set()
    for ora in ORARI_DISPONIBILI:
        ore, minuti = map(int, ora.split(':'))
        inizio_slot = datetime.combine(
            giorno,
            datetime.min.time(),
            tzinfo=FUSO_ORARIO,
        ).replace(hour=ore, minute=minuti)
        fine_slot = inizio_slot + timedelta(minutes=DURATA_SLOT_MINUTI)
        if any(
            inizio_slot < fine_evento and inizio_evento < fine_slot
            for inizio_evento, fine_evento in intervalli
        ):
            occupati.add(ora)
    return occupati


# ─── CLIENT GOOGLE CALENDAR (account di servizio) ───
#
# Quando un appuntamento viene confermato dall'area admin, creiamo un evento
# corrispondente sul calendario Google (lo stesso usato da Arzamed), così chi
# controlla il calendario vede anche le prenotazioni arrivate dal sito.
# Se l'appuntamento viene poi annullato o spostato, aggiorniamo/eliminiamo
# anche l'evento, per restare sincronizzati nei due sensi.
#
# Lettura e scrittura passano dalla stessa Calendar API e dallo stesso account
# di servizio, condiviso soltanto sul calendario operativo.

def _integrazione_calendar_abilitata():
    """Richiede l'opt-in esplicito soltanto nell'ambiente di staging."""
    return not (
        app.config.get('APP_ENV') == 'staging'
        and not app.config.get('STAGING_LIVE_INTEGRATIONS')
    )


def _ottieni_servizio_calendario():
    """Crea un client Calendar isolato con un proprio trasporto HTTP."""
    if not _integrazione_calendar_abilitata():
        return None
    if _circuito_calendario_aperto():
        return None

    percorso_chiave = app.config.get('GOOGLE_SERVICE_ACCOUNT_FILE')
    if not percorso_chiave:
        logger.warning('>>> Google Calendar non configurato: GOOGLE_SERVICE_ACCOUNT_FILE mancante.')
        return None

    try:
        credenziali = service_account.Credentials.from_service_account_file(
            percorso_chiave,
            scopes=['https://www.googleapis.com/auth/calendar.events']
        )
        trasporto = httplib2.Http(
            timeout=max(1, app.config.get('GOOGLE_CALENDAR_TIMEOUT_SECONDI', 5))
        )
        http_autorizzato = google_auth_httplib2.AuthorizedHttp(
            credenziali,
            http=trasporto,
        )
        return build(
            'calendar',
            'v3',
            http=http_autorizzato,
            cache_discovery=False,
        )
    except Exception as e:
        _apri_circuito_calendario(e)
        logger.error(f'>>> Errore nell\'autenticazione con Google Calendar: {e}', exc_info=True)
        return None


def _esegui_richiesta_calendario(richiesta, ignora_assenza_evento=False):
    """Esegue senza retry sincroni lunghi e aggiorna il circuito di errore."""
    try:
        risposta = richiesta.execute(num_retries=0)
    except Exception as errore:
        status = (
            getattr(getattr(errore, 'resp', None), 'status', None)
            or getattr(errore, 'status_code', None)
        )
        if not (ignora_assenza_evento and status in (404, 410)):
            _apri_circuito_calendario(errore)
        raise
    _chiudi_circuito_calendario()
    return risposta


def _corpo_evento_da_appuntamento(appuntamento):
    """Costruisce il corpo dell'evento Google Calendar a partire da un Appuntamento."""
    ora, minuto = map(int, appuntamento.ora.split(':'))
    giorno = datetime.strptime(appuntamento.data, '%Y-%m-%d').date()
    inizio = datetime.combine(giorno, datetime.min.time(), tzinfo=FUSO_ORARIO).replace(hour=ora, minute=minuto)
    fine = inizio + timedelta(
        minutes=appuntamento.duration_minutes or DURATA_SLOT_MINUTI
    )

    return {
        'summary': f'{appuntamento.nome} {appuntamento.servizio}',
        'description': (
            f'Telefono: {appuntamento.telefono}\n'
            f'Email: {appuntamento.email}\n'
            f'Note: {appuntamento.note or "Nessuna"}\n'
            f'(Prenotazione confermata dal sito web)'
        ),
        'start': {'dateTime': inizio.isoformat(), 'timeZone': 'Europe/Rome'},
        'end': {'dateTime': fine.isoformat(), 'timeZone': 'Europe/Rome'},
        'extendedProperties': {'private': {
            'studioSource': 'sito-admin',
            'studioEntity': 'Appuntamento',
            'studioEntityId': str(appuntamento.id),
        }},
    }


def _corpo_evento_da_corso(corso):
    """Costruisce il corpo dell'evento Google Calendar a partire da un Corso."""
    giorno = datetime.strptime(corso.data, '%Y-%m-%d').date()
    descrizione = corso.descrizione or 'Nessuna descrizione'
    durata_ore = corso.durata_ore or DURATA_CORSO_DEFAULT_ORE
    corpo = {
        'summary': f'Corso: {corso.titolo}',
        'description': f'{descrizione}\n\n(Corso inserito dall\'area admin del sito web)',
        'extendedProperties': {'private': {
            'studioSource': 'sito-admin',
            'studioEntity': 'Corso',
            'studioEntityId': str(corso.id),
        }},
    }
    if corso.luogo:
        corpo['location'] = corso.luogo

    if corso.ora:
        ora, minuto = map(int, corso.ora.split(':'))
        inizio = datetime.combine(giorno, datetime.min.time(), tzinfo=FUSO_ORARIO).replace(hour=ora, minute=minuto)
        fine = inizio + timedelta(hours=durata_ore)
        corpo['start'] = {'dateTime': inizio.isoformat(), 'timeZone': 'Europe/Rome'}
        corpo['end'] = {'dateTime': fine.isoformat(), 'timeZone': 'Europe/Rome'}
    else:
        corpo['start'] = {'date': giorno.isoformat()}
        corpo['end'] = {'date': (giorno + timedelta(days=1)).isoformat()}

    return corpo


def _durata_corso_da_form(valore, tipo_corso):
    durata_default = CORSI_ADMIN_TIPI.get(tipo_corso, {}).get('durata_ore') or DURATA_CORSO_DEFAULT_ORE
    if not valore:
        return durata_default
    try:
        durata = float(valore.replace(',', '.'))
    except ValueError:
        return durata_default
    if durata <= 0 or durata > 12:
        return durata_default
    return durata


def crea_o_aggiorna_evento_calendario(appuntamento):
    """Crea l'evento su Google Calendar per un appuntamento appena confermato,
    oppure aggiorna orario/contenuto se esiste già (es. dopo uno spostamento).
    Non blocca mai il flusso dell'admin: eventuali errori vengono registrati."""
    calendar_id = app.config.get('GOOGLE_CALENDAR_ID')
    servizio = _ottieni_servizio_calendario()
    if not calendar_id:
        appuntamento.sincronizzazione = 'errore'
        logger.warning('>>> Scrittura Google Calendar non configurata: GOOGLE_CALENDAR_ID mancante.')
        registra_evento(
            'google_calendar',
            'avviso',
            'Evento appuntamento non creato: GOOGLE_CALENDAR_ID mancante.',
            'Appuntamento',
            appuntamento.id,
        )
        return False
    if servizio is None:
        appuntamento.sincronizzazione = 'errore'
        registra_evento(
            'google_calendar',
            'errore',
            'Evento appuntamento non creato: servizio Google Calendar non disponibile.',
            'Appuntamento',
            appuntamento.id,
        )
        return False

    corpo = _corpo_evento_da_appuntamento(appuntamento)
    try:
        if appuntamento.google_event_id:
            _esegui_richiesta_calendario(servizio.events().patch(
                calendarId=calendar_id,
                eventId=appuntamento.google_event_id,
                body=corpo
            ))
            logger.info(f'>>> Evento Google Calendar aggiornato per appuntamento {appuntamento.id}.')
            registra_evento(
                'google_calendar',
                'successo',
                'Evento Google Calendar aggiornato per appuntamento confermato.',
                'Appuntamento',
                appuntamento.id,
                {'google_event_id': appuntamento.google_event_id},
            )
        else:
            evento_creato = _esegui_richiesta_calendario(
                servizio.events().insert(calendarId=calendar_id, body=corpo)
            )
            appuntamento.google_event_id = evento_creato.get('id')
            db.session.commit()
            logger.info(f'>>> Evento Google Calendar creato per appuntamento {appuntamento.id}.')
            registra_evento(
                'google_calendar',
                'successo',
                'Evento Google Calendar creato per appuntamento confermato.',
                'Appuntamento',
                appuntamento.id,
                {'google_event_id': appuntamento.google_event_id},
            )
        appuntamento.sincronizzazione = 'sincronizzato'
        appuntamento.difformita_calendario = None
        db.session.commit()
        _invalida_cache_calendario()
        return True
    except HttpError as e:
        appuntamento.sincronizzazione = 'errore'
        logger.error(f'>>> Errore nella scrittura su Google Calendar per appuntamento {appuntamento.id}: {e}', exc_info=True)
        registra_evento(
            'google_calendar',
            'errore',
            'Errore Google Calendar durante la sincronizzazione di un appuntamento.',
            'Appuntamento',
            appuntamento.id,
            {'errore': str(e)},
        )
    except Exception as e:
        appuntamento.sincronizzazione = 'errore'
        logger.error(f'>>> Errore imprevisto nella scrittura su Google Calendar: {e}', exc_info=True)
        registra_evento(
            'google_calendar',
            'errore',
            'Errore imprevisto durante la sincronizzazione Calendar di un appuntamento.',
            'Appuntamento',
            appuntamento.id,
            {'errore': str(e)},
        )
    return False


def _corpo_evento_da_call_sonno(call):
    inizio, fine = _intervallo_locale(call.data, call.ora, BLOCCO_CALL_SONNO_MINUTI)
    in_attesa = call.stato == 'In attesa'
    return {
        'summary': f'Call sonno{" (da confermare)" if in_attesa else ""}: {call.nome}',
        'description': (
            f'Telefono: {call.telefono}\n'
            f'Email: {call.email}\n'
            f'Stato: {call.stato}\n'
            f'(Richiesta dal sito web)'
        ),
        'start': {'dateTime': inizio.isoformat(), 'timeZone': 'Europe/Rome'},
        'end': {'dateTime': fine.isoformat(), 'timeZone': 'Europe/Rome'},
        'status': 'tentative' if in_attesa else 'confirmed',
        'transparency': 'opaque',
        'extendedProperties': {'private': {
            'studioSource': 'sito-admin',
            'studioEntity': 'CallSonno',
            'studioEntityId': str(call.id),
        }},
    }


def crea_o_aggiorna_evento_calendario_call_sonno(call):
    """Blocca subito la call su Calendar; il salvataggio DB resta prioritario."""
    calendar_id = app.config.get('GOOGLE_CALENDAR_ID')
    servizio = _ottieni_servizio_calendario()
    if not calendar_id or servizio is None:
        call.sincronizzazione = 'errore'
        registra_evento(
            'google_calendar',
            'avviso',
            'Call sonno salvata, ma il blocco su Google Calendar non è stato creato.',
            'CallSonno',
            call.id,
        )
        return False
    corpo = _corpo_evento_da_call_sonno(call)
    try:
        if call.google_event_id:
            _esegui_richiesta_calendario(servizio.events().patch(
                calendarId=calendar_id,
                eventId=call.google_event_id,
                body=corpo,
            ))
        else:
            evento = _esegui_richiesta_calendario(
                servizio.events().insert(calendarId=calendar_id, body=corpo)
            )
            call.google_event_id = evento.get('id')
            db.session.commit()
        call.sincronizzazione = 'sincronizzato'
        call.difformita_calendario = None
        db.session.commit()
        _invalida_cache_calendario()
        registra_evento(
            'google_calendar',
            'successo',
            'Call sonno sincronizzata su Google Calendar.',
            'CallSonno',
            call.id,
            {'google_event_id': call.google_event_id},
        )
        return True
    except Exception as errore:
        call.sincronizzazione = 'errore'
        logger.error(f'>>> Errore Calendar per call sonno {call.id}: {errore}', exc_info=True)
        registra_evento(
            'google_calendar',
            'errore',
            'Errore durante la sincronizzazione Calendar della call sonno.',
            'CallSonno',
            call.id,
            {'errore': str(errore)},
        )
        return False


def elimina_evento_calendario_call_sonno(call):
    if not call.google_event_id:
        return True
    calendar_id = app.config.get('GOOGLE_CALENDAR_ID')
    servizio = _ottieni_servizio_calendario()
    if not calendar_id or servizio is None:
        registra_evento(
            'google_calendar',
            'errore',
            'Call annullata, ma il blocco non è stato rimosso da Google Calendar.',
            'CallSonno',
            call.id,
        )
        return False
    try:
        _esegui_richiesta_calendario(
            servizio.events().delete(calendarId=calendar_id, eventId=call.google_event_id),
            ignora_assenza_evento=True,
        )
        call.google_event_id = None
        db.session.commit()
        _invalida_cache_calendario()
        return True
    except HttpError as errore:
        if getattr(errore, 'status_code', None) not in (404, 410):
            registra_evento('google_calendar', 'errore', 'Errore eliminazione call sonno da Calendar.', 'CallSonno', call.id, {'errore': str(errore)})
            return False
        call.google_event_id = None
        db.session.commit()
        _invalida_cache_calendario()
        return True
    except Exception as errore:
        registra_evento('google_calendar', 'errore', 'Errore eliminazione call sonno da Calendar.', 'CallSonno', call.id, {'errore': str(errore)})
        return False


def crea_o_aggiorna_evento_calendario_corso(corso):
    """Crea o aggiorna l'evento Google Calendar collegato a un corso admin.
    Non blocca mai l'area admin: eventuali errori vengono registrati."""
    calendar_id = app.config.get('GOOGLE_CALENDAR_ID')
    servizio = _ottieni_servizio_calendario()
    if not calendar_id:
        corso.sincronizzazione = 'errore'
        logger.warning('>>> Scrittura Google Calendar non configurata: GOOGLE_CALENDAR_ID mancante.')
        registra_evento(
            'google_calendar',
            'avviso',
            'Evento corso non creato: GOOGLE_CALENDAR_ID mancante.',
            'Corso',
            corso.id,
        )
        return False
    if servizio is None:
        corso.sincronizzazione = 'errore'
        registra_evento(
            'google_calendar',
            'errore',
            'Evento corso non creato: servizio Google Calendar non disponibile.',
            'Corso',
            corso.id,
        )
        return False

    corpo = _corpo_evento_da_corso(corso)
    try:
        if corso.google_event_id:
            _esegui_richiesta_calendario(servizio.events().patch(
                calendarId=calendar_id,
                eventId=corso.google_event_id,
                body=corpo
            ))
            logger.info(f'>>> Evento Google Calendar aggiornato per corso {corso.id}.')
            registra_evento(
                'google_calendar',
                'successo',
                'Evento Google Calendar aggiornato per corso.',
                'Corso',
                corso.id,
                {'google_event_id': corso.google_event_id},
            )
        else:
            evento_creato = _esegui_richiesta_calendario(
                servizio.events().insert(calendarId=calendar_id, body=corpo)
            )
            corso.google_event_id = evento_creato.get('id')
            db.session.commit()
            logger.info(f'>>> Evento Google Calendar creato per corso {corso.id}.')
            registra_evento(
                'google_calendar',
                'successo',
                'Evento Google Calendar creato per corso.',
                'Corso',
                corso.id,
                {'google_event_id': corso.google_event_id},
            )
        corso.sincronizzazione = 'sincronizzato'
        db.session.commit()
        _invalida_cache_calendario()
        return True
    except HttpError as e:
        corso.sincronizzazione = 'errore'
        logger.error(f'>>> Errore nella scrittura su Google Calendar per corso {corso.id}: {e}', exc_info=True)
        registra_evento(
            'google_calendar',
            'errore',
            'Errore Google Calendar durante la sincronizzazione di un corso.',
            'Corso',
            corso.id,
            {'errore': str(e)},
        )
    except Exception as e:
        corso.sincronizzazione = 'errore'
        logger.error(f'>>> Errore imprevisto nella scrittura su Google Calendar per corso: {e}', exc_info=True)
        registra_evento(
            'google_calendar',
            'errore',
            'Errore imprevisto durante la sincronizzazione Calendar di un corso.',
            'Corso',
            corso.id,
            {'errore': str(e)},
        )
    return False


def elimina_evento_calendario(appuntamento):
    """Elimina l'evento Google Calendar collegato a un appuntamento (se esiste),
    ad esempio quando l'appuntamento viene annullato."""
    calendar_id = app.config.get('GOOGLE_CALENDAR_ID')
    servizio = _ottieni_servizio_calendario()
    if not appuntamento.google_event_id:
        return True
    if not calendar_id or servizio is None:
        registra_evento(
            'google_calendar',
            'errore',
            'Evento appuntamento non eliminato da Calendar: configurazione o servizio non disponibile.',
            'Appuntamento',
            appuntamento.id,
            {'google_event_id': appuntamento.google_event_id},
        )
        return False

    eliminato = False
    try:
        _esegui_richiesta_calendario(
            servizio.events().delete(calendarId=calendar_id, eventId=appuntamento.google_event_id),
            ignora_assenza_evento=True,
        )
        eliminato = True
        registra_evento(
            'google_calendar',
            'successo',
            'Evento Google Calendar eliminato per appuntamento annullato.',
            'Appuntamento',
            appuntamento.id,
            {'google_event_id': appuntamento.google_event_id},
        )
    except HttpError as e:
        # Se l'evento è già stato cancellato manualmente su Google Calendar,
        # l'API risponde 410/404: non è un errore su cui allarmarsi.
        if getattr(e, 'status_code', None) not in (404, 410):
            logger.error(f'>>> Errore nell\'eliminazione dell\'evento Google Calendar per appuntamento {appuntamento.id}: {e}', exc_info=True)
            registra_evento(
                'google_calendar',
                'errore',
                'Errore Google Calendar durante l\'eliminazione di un appuntamento.',
                'Appuntamento',
                appuntamento.id,
                {'errore': str(e), 'google_event_id': appuntamento.google_event_id},
            )
            return False
        registra_evento(
            'google_calendar',
            'avviso',
            'Evento appuntamento già assente da Google Calendar.',
            'Appuntamento',
            appuntamento.id,
            {'google_event_id': appuntamento.google_event_id},
        )
        eliminato = True
    except Exception as e:
        logger.error(f'>>> Errore imprevisto nell\'eliminazione dell\'evento Google Calendar: {e}', exc_info=True)
        registra_evento(
            'google_calendar',
            'errore',
            'Errore imprevisto durante l\'eliminazione Calendar di un appuntamento.',
            'Appuntamento',
            appuntamento.id,
            {'errore': str(e), 'google_event_id': appuntamento.google_event_id},
        )
        return False

    if eliminato:
        appuntamento.google_event_id = None
        db.session.commit()
        _invalida_cache_calendario()
    return eliminato


def elimina_evento_calendario_corso(corso):
    """Elimina l'evento Google Calendar collegato a un corso (se esiste)."""
    calendar_id = app.config.get('GOOGLE_CALENDAR_ID')
    servizio = _ottieni_servizio_calendario()
    if not corso.google_event_id and not calendar_id:
        return True
    if not calendar_id or servizio is None:
        registra_evento(
            'google_calendar',
            'errore',
            'Evento corso non eliminato da Calendar: configurazione o servizio non disponibile.',
            'Corso',
            corso.id,
            {'google_event_id': corso.google_event_id},
        )
        return False

    if not corso.google_event_id:
        try:
            evento_recuperato = _recupera_evento_calendar_esistente('Corso', corso.id)
        except Exception as errore:
            registra_evento(
                'google_calendar',
                'errore',
                'Impossibile verificare l’evento Calendar del corso prima dell’annullamento.',
                'Corso',
                corso.id,
                {'errore': str(errore)},
            )
            return False
        if not evento_recuperato:
            return True
        corso.google_event_id = evento_recuperato
        db.session.commit()
        registra_evento(
            'google_calendar',
            'avviso',
            'Collegamento all’evento corso recuperato prima dell’annullamento.',
            'Corso',
            corso.id,
            {'google_event_id': evento_recuperato},
        )

    eliminato = False
    try:
        _esegui_richiesta_calendario(
            servizio.events().delete(calendarId=calendar_id, eventId=corso.google_event_id),
            ignora_assenza_evento=True,
        )
        eliminato = True
        registra_evento(
            'google_calendar',
            'successo',
            'Evento Google Calendar eliminato per corso.',
            'Corso',
            corso.id,
            {'google_event_id': corso.google_event_id},
        )
    except HttpError as e:
        if getattr(e, 'status_code', None) not in (404, 410):
            logger.error(f'>>> Errore nell\'eliminazione dell\'evento Google Calendar per corso {corso.id}: {e}', exc_info=True)
            registra_evento(
                'google_calendar',
                'errore',
                'Errore Google Calendar durante l\'eliminazione di un corso.',
                'Corso',
                corso.id,
                {'errore': str(e), 'google_event_id': corso.google_event_id},
            )
            return False
        registra_evento(
            'google_calendar',
            'avviso',
            'Evento corso già assente da Google Calendar.',
            'Corso',
            corso.id,
            {'google_event_id': corso.google_event_id},
        )
        eliminato = True
    except Exception as e:
        logger.error(f'>>> Errore imprevisto nell\'eliminazione dell\'evento Google Calendar per corso: {e}', exc_info=True)
        registra_evento(
            'google_calendar',
            'errore',
            'Errore imprevisto durante l\'eliminazione Calendar di un corso.',
            'Corso',
            corso.id,
            {'errore': str(e), 'google_event_id': corso.google_event_id},
        )
        return False

    if eliminato:
        corso.google_event_id = None
        corso.sincronizzazione = 'non_collegato'
        db.session.commit()
        _invalida_cache_calendario()
    return eliminato


def _corpo_evento_da_incontro(incontro):
    inizio, fine = _intervallo_locale(incontro.data, incontro.ora or '09:00', incontro.duration_minutes)
    return {
        'summary': f'{incontro.percorso.titolo} · {incontro.numero}/{10 if incontro.percorso.reminder_emails is not None else 9} · {incontro.tema}',
        'description': (
            f'Professionista: {incontro.professionista}\n'
            f'Note: {incontro.note or "Nessuna"}\n'
            '(Incontro inserito dall’area admin del sito web)'
        ),
        'location': incontro.luogo or 'Studio infermieristico',
        'start': {'dateTime': inizio.isoformat(), 'timeZone': 'Europe/Rome'},
        'end': {'dateTime': fine.isoformat(), 'timeZone': 'Europe/Rome'},
        'extendedProperties': {'private': {
            'studioSource': 'sito-admin',
            'studioEntity': 'IncontroAccompagnamento',
            'studioEntityId': str(incontro.id),
        }},
    }


def _corpo_evento_da_blocco(blocco):
    inizio, fine = _intervallo_locale(blocco.data, blocco.ora, blocco.durata_minuti)
    return {
        'summary': f'Blocco studio: {blocco.titolo}',
        'description': blocco.note or 'Pausa o chiusura inserita dall’area admin.',
        'start': {'dateTime': inizio.isoformat(), 'timeZone': 'Europe/Rome'},
        'end': {'dateTime': fine.isoformat(), 'timeZone': 'Europe/Rome'},
        'transparency': 'opaque',
        'extendedProperties': {'private': {
            'studioSource': 'sito-admin',
            'studioEntity': 'BloccoAgenda',
            'studioEntityId': str(blocco.id),
        }},
    }


def _sincronizza_evento_generico(entita, tipo, corpo):
    calendar_id = app.config.get('GOOGLE_CALENDAR_ID')
    servizio = _ottieni_servizio_calendario()
    if not calendar_id or servizio is None:
        entita.sincronizzazione = 'errore'
        db.session.commit()
        registra_evento('google_calendar', 'errore', f'{tipo} salvato, ma Calendar non è disponibile.', tipo, entita.id)
        return False
    try:
        if entita.google_event_id:
            _esegui_richiesta_calendario(
                servizio.events().patch(
                    calendarId=calendar_id,
                    eventId=entita.google_event_id,
                    body=corpo,
                )
            )
        else:
            evento = _esegui_richiesta_calendario(
                servizio.events().insert(calendarId=calendar_id, body=corpo)
            )
            entita.google_event_id = evento.get('id')
        entita.sincronizzazione = 'sincronizzato'
        db.session.commit()
        _invalida_cache_calendario()
        registra_evento('google_calendar', 'successo', f'{tipo} sincronizzato su Google Calendar.', tipo, entita.id, {'google_event_id': entita.google_event_id})
        return True
    except Exception as errore:
        entita.sincronizzazione = 'errore'
        db.session.commit()
        registra_evento('google_calendar', 'errore', f'Errore Calendar durante la sincronizzazione di {tipo}.', tipo, entita.id, {'errore': str(errore)})
        return False


def crea_o_aggiorna_evento_calendario_incontro(incontro):
    return _sincronizza_evento_generico(incontro, 'IncontroAccompagnamento', _corpo_evento_da_incontro(incontro))


def crea_o_aggiorna_evento_calendario_blocco(blocco):
    return _sincronizza_evento_generico(blocco, 'BloccoAgenda', _corpo_evento_da_blocco(blocco))


def elimina_evento_calendario_generico(entita, tipo):
    if not entita.google_event_id:
        entita.sincronizzazione = 'non_collegato'
        db.session.commit()
        return True
    calendar_id = app.config.get('GOOGLE_CALENDAR_ID')
    servizio = _ottieni_servizio_calendario()
    if not calendar_id or servizio is None:
        entita.sincronizzazione = 'errore'
        db.session.commit()
        registra_evento('google_calendar', 'errore', f'{tipo} archiviato, ma l’evento Calendar non è stato rimosso.', tipo, entita.id)
        return False
    try:
        _esegui_richiesta_calendario(
            servizio.events().delete(calendarId=calendar_id, eventId=entita.google_event_id),
            ignora_assenza_evento=True,
        )
    except HttpError as errore:
        if getattr(errore, 'status_code', None) not in (404, 410):
            entita.sincronizzazione = 'errore'
            db.session.commit()
            registra_evento('google_calendar', 'errore', f'Errore eliminazione Calendar di {tipo}.', tipo, entita.id, {'errore': str(errore)})
            return False
    entita.google_event_id = None
    entita.sincronizzazione = 'non_collegato'
    db.session.commit()
    _invalida_cache_calendario()
    return True


# ─── MODELLI DATABASE ───

class Admin(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)


class Appuntamento(db.Model):
    billing_details = db.Column(db.JSON(none_as_null=True), nullable=True)
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    telefono = db.Column(db.String(20), nullable=False)
    email = db.Column(db.String(100), nullable=False)
    servizio = db.Column(db.String(100), nullable=False)
    data = db.Column(db.String(20), nullable=False)
    ora = db.Column(db.String(10), nullable=False)
    duration_minutes = db.Column(
        db.Integer,
        default=DURATA_SLOT_MINUTI,
        nullable=False,
    )
    note = db.Column(db.Text, nullable=True)
    consenso_privacy = db.Column(db.Boolean, default=False, nullable=False)
    stato = db.Column(db.String(20), default='In attesa')
    creato_il = db.Column(db.DateTime, default=utc_now)
    # ID dell'evento creato su Google Calendar quando l'appuntamento viene
    # confermato (None se non ancora confermato, o se la scrittura su
    # Google Calendar non è configurata/è fallita).
    google_event_id = db.Column(db.String(255), nullable=True)
    scadenza_gestione = db.Column(db.DateTime, nullable=True, index=True)
    sincronizzazione = db.Column(db.String(30), default='da_sincronizzare', nullable=False, index=True)
    difformita_calendario = db.Column(db.Text, nullable=True)
    creato_da_admin = db.Column(db.Boolean, default=False, nullable=False)
    archiviato_il = db.Column(db.DateTime, nullable=True, index=True)
    dati_anonimizzati_il = db.Column(db.DateTime, nullable=True, index=True)
    persona_id = db.Column(
        db.Integer,
        db.ForeignKey('persona.id', name='fk_appuntamento_persona_v2', ondelete='RESTRICT'),
        nullable=True,
        index=True,
    )
    persona_v2 = db.relationship('Persona', foreign_keys=[persona_id])


class CallSonno(db.Model):
    billing_details = db.Column(db.JSON(none_as_null=True), nullable=True)
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    telefono = db.Column(db.String(20), nullable=False)
    email = db.Column(db.String(100), nullable=False)
    eta_bambino_mesi = db.Column(db.Integer, nullable=False)
    difficolta_principale = db.Column(db.String(120), nullable=False)
    difficolta_altro = db.Column(db.String(300), nullable=True)
    ruolo_richiedente = db.Column(db.String(60), nullable=True)
    durata_difficolta = db.Column(db.String(60), nullable=True)
    obiettivo_call = db.Column(db.String(300), nullable=True)
    presa_visione_offerta = db.Column(db.Boolean, default=False, nullable=False)
    conferma_ambito = db.Column(db.Boolean, default=False, nullable=False)
    consenso_privacy = db.Column(db.Boolean, default=False, nullable=False)
    data = db.Column(db.String(20), nullable=False, index=True)
    ora = db.Column(db.String(10), nullable=False)
    stato = db.Column(db.String(20), default='In attesa', nullable=False, index=True)
    google_event_id = db.Column(db.String(255), nullable=True)
    formula_scelta = db.Column(db.String(30), nullable=True)
    proposta_tipo = db.Column(db.String(20), nullable=True)
    proposta_token = db.Column(db.String(96), unique=True, nullable=True, index=True)
    proposta_scade_il = db.Column(db.DateTime, nullable=True)
    proposta_inviata_il = db.Column(db.DateTime, nullable=True)
    proposta_revocata_il = db.Column(db.DateTime, nullable=True)
    prezzo_centesimi = db.Column(db.Integer, nullable=True)
    metodo_pagamento = db.Column(db.String(20), nullable=True)
    stato_pagamento = db.Column(db.String(30), default='Non avviato', nullable=False, index=True)
    riferimento_pagamento = db.Column(db.String(120), nullable=True)
    pagamento_confermato_il = db.Column(db.DateTime, nullable=True)
    condizioni_versione = db.Column(db.String(20), nullable=True)
    condizioni_accettate_il = db.Column(db.DateTime, nullable=True)
    avvio_anticipato = db.Column(db.Boolean, default=False, nullable=False)
    avvio_anticipato_accettato_il = db.Column(db.DateTime, nullable=True)
    fase_percorso = db.Column(db.String(30), default='non_avviato', nullable=False)
    supporto_whatsapp_attivato_il = db.Column(db.DateTime, nullable=True)
    token_questionario = db.Column(db.String(96), unique=True, nullable=True, index=True)
    questionario_inviato_il = db.Column(db.DateTime, nullable=True)
    promemoria_email_24h_il = db.Column(db.DateTime, nullable=True)
    promemoria_email_2h_il = db.Column(db.DateTime, nullable=True)
    utm_source = db.Column(db.String(100), nullable=True)
    utm_medium = db.Column(db.String(100), nullable=True)
    utm_campaign = db.Column(db.String(100), nullable=True)
    utm_content = db.Column(db.String(100), nullable=True)
    creato_il = db.Column(db.DateTime, default=utc_now, nullable=False)
    aggiornato_il = db.Column(db.DateTime, default=utc_now, onupdate=utc_now, nullable=False)
    scadenza_gestione = db.Column(db.DateTime, nullable=True, index=True)
    sincronizzazione = db.Column(db.String(30), default='da_sincronizzare', nullable=False, index=True)
    difformita_calendario = db.Column(db.Text, nullable=True)
    archiviata_il = db.Column(db.DateTime, nullable=True, index=True)
    dati_anonimizzati_il = db.Column(db.DateTime, nullable=True, index=True)
    persona_id = db.Column(
        db.Integer,
        db.ForeignKey('persona.id', name='fk_call_sonno_persona_v2', ondelete='RESTRICT'),
        nullable=True,
        index=True,
    )
    persona_v2 = db.relationship('Persona', foreign_keys=[persona_id])


class QuestionarioSonno(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    call_sonno_id = db.Column(db.Integer, db.ForeignKey('call_sonno.id'), unique=True, nullable=False)
    risposte = db.Column(db.Text, nullable=False)
    consenso_dati_sanitari = db.Column(db.Boolean, default=False, nullable=False)
    consenso_marketing = db.Column(db.Boolean, default=False, nullable=False)
    compilato_il = db.Column(db.DateTime, default=utc_now, nullable=False)
    call_sonno = db.relationship(
        'CallSonno',
        backref=db.backref('questionario', uselist=False, cascade='all, delete-orphan'),
    )

    def risposte_dict(self):
        try:
            return json.loads(self.risposte)
        except (TypeError, json.JSONDecodeError):
            return {}


class NexiPaymentAttempt(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    kind = db.Column(db.String(10), nullable=False)
    environment = db.Column(db.String(12), nullable=False)
    sleep_call_id = db.Column(db.Integer, db.ForeignKey('call_sonno.id'), nullable=True)
    registration_id = db.Column(db.Integer, db.ForeignKey('iscrizione_corso.id'), nullable=True)
    active_purchase_key = db.Column(db.String(80), unique=True, nullable=True)
    order_id = db.Column(db.String(18), unique=True, nullable=False)
    access_token = db.Column(db.String(96), unique=True, nullable=False)
    amount_cents = db.Column(db.Integer, nullable=False)
    currency = db.Column(db.String(3), nullable=False, default='EUR')
    purchase_digest = db.Column(db.String(64), nullable=False)
    status = db.Column(db.String(30), nullable=False, default='creating')
    security_token_hash = db.Column(db.String(64), nullable=True)
    checkout_url = db.Column(db.Text, nullable=True)
    operation_id = db.Column(db.String(120), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    expires_at = db.Column(db.DateTime, nullable=False)
    verified_at = db.Column(db.DateTime, nullable=True)


class SandboxPaymentAttempt(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.String(18), unique=True, nullable=False)
    access_token = db.Column(db.String(96), unique=True, nullable=False)
    sleep_call_id = db.Column(
        db.Integer,
        db.ForeignKey('call_sonno.id', name='fk_sandbox_payment_sleep_call', ondelete='CASCADE'),
        nullable=False,
    )
    active_call_id = db.Column(db.Integer, unique=True, nullable=True)
    amount_cents = db.Column(db.Integer, nullable=False)
    currency = db.Column(db.String(3), nullable=False, default='EUR')
    formula = db.Column(db.String(30), nullable=False)
    terms_version = db.Column(db.String(20), nullable=False)
    accepted_at = db.Column(db.DateTime, nullable=False)
    proposal_digest = db.Column(db.String(64), nullable=False)
    status = db.Column(db.String(30), nullable=False, default='creating')
    security_token_hash = db.Column(db.String(64), nullable=True)
    checkout_url = db.Column(db.Text, nullable=True)
    operation_id = db.Column(db.String(120), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    expires_at = db.Column(db.DateTime, nullable=False)
    verified_at = db.Column(db.DateTime, nullable=True)
    sleep_call = db.relationship(
        'CallSonno',
        backref=db.backref('sandbox_payments', cascade='all, delete-orphan'),
    )


class SandboxCoursePaymentAttempt(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.String(18), unique=True, nullable=False)
    access_token = db.Column(db.String(96), unique=True, nullable=False)
    registration_id = db.Column(db.Integer, db.ForeignKey(
        'iscrizione_corso.id', name='fk_sandbox_course_payment_registration', ondelete='CASCADE',
    ), nullable=False)
    active_registration_id = db.Column(db.Integer, unique=True, nullable=True)
    amount_cents = db.Column(db.Integer, nullable=False)
    currency = db.Column(db.String(3), nullable=False, default='EUR')
    participation = db.Column(db.String(100), nullable=False)
    purchase_digest = db.Column(db.String(64), nullable=False)
    status = db.Column(db.String(30), nullable=False, default='creating')
    security_token_hash = db.Column(db.String(64), nullable=True)
    checkout_url = db.Column(db.Text, nullable=True)
    operation_id = db.Column(db.String(120), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    expires_at = db.Column(db.DateTime, nullable=False)
    verified_at = db.Column(db.DateTime, nullable=True)
    registration = db.relationship('IscrizioneCorso', backref=db.backref(
        'sandbox_payment_attempts', cascade='all, delete-orphan', order_by='SandboxCoursePaymentAttempt.id',
    ))


class CourseReminder(db.Model):
    delivery_key = db.Column(db.String(64), primary_key=True)
    event_date = db.Column(db.Date, nullable=False)


class Corso(db.Model):
    questionnaire_deadline = db.Column(db.DateTime, nullable=True)
    academy_type = db.Column(db.String(100))
    weaning = db.Column(db.Boolean, nullable=False, default=False, server_default=sql_false())
    payment_price_cents = db.Column(db.Integer, nullable=True)
    payment_due_percent = db.Column(db.Integer, nullable=True)
    id = db.Column(db.Integer, primary_key=True)
    titolo = db.Column(db.String(200), nullable=False)
    tipo = db.Column(db.String(100), nullable=True)
    descrizione = db.Column(db.Text, nullable=True)
    data = db.Column(db.String(20), nullable=False)
    ora = db.Column(db.String(10), nullable=True)
    luogo = db.Column(db.String(200), nullable=True)
    durata_ore = db.Column(db.Float, default=DURATA_CORSO_DEFAULT_ORE, nullable=False)
    capienza_massima = db.Column(db.Integer, nullable=True)
    stato = db.Column(db.String(20), default='Aperto', nullable=False)
    creato_il = db.Column(db.DateTime, default=utc_now)
    google_event_id = db.Column(db.String(255), nullable=True)
    sincronizzazione = db.Column(db.String(30), default='da_sincronizzare', nullable=False, index=True)
    archiviato_il = db.Column(db.DateTime, nullable=True, index=True)


class PersonaCorso(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    telefono = db.Column(db.String(20), nullable=True)
    email = db.Column(db.String(100), nullable=True)
    codice_fiscale = db.Column(db.String(32), nullable=True)
    nome_bambino = db.Column(db.String(100), nullable=True)
    eta_bambino = db.Column(db.String(40), nullable=True)
    note = db.Column(db.Text, nullable=True)
    creato_il = db.Column(db.DateTime, default=utc_now)
    aggiornato_il = db.Column(db.DateTime, default=utc_now, onupdate=utc_now)
    dati_anonimizzati_il = db.Column(db.DateTime, nullable=True, index=True)


class Persona(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=True)
    cognome = db.Column(db.String(100), nullable=True)
    data_nascita = db.Column(db.Date, nullable=True)
    sesso_anagrafico = db.Column(db.String(1), nullable=True)
    codice_fiscale = db.Column(db.String(32), nullable=True, index=True)
    comune_nascita = db.Column(db.String(120), nullable=True)
    provincia_nascita = db.Column(db.String(10), nullable=True)
    stato_nascita = db.Column(db.String(120), nullable=True)
    indirizzo_residenza = db.Column(db.String(200), nullable=True)
    cap_residenza = db.Column(db.String(12), nullable=True)
    comune_residenza = db.Column(db.String(120), nullable=True)
    provincia_residenza = db.Column(db.String(10), nullable=True)
    stato_residenza = db.Column(db.String(120), nullable=True)
    stato = db.Column(db.String(20), nullable=False, default='attiva', server_default='attiva')
    anagrafica_da_verificare = db.Column(db.Boolean, nullable=False, default=False, server_default=sql_false())
    legacy_persona_corso_id = db.Column(
        db.Integer,
        db.ForeignKey('persona_corso.id', name='fk_persona_legacy_persona_corso', ondelete='RESTRICT'),
        nullable=True,
    )
    legacy_nome_completo = db.Column(db.String(200), nullable=True)
    creato_il = db.Column(db.DateTime, nullable=False, default=utc_now, server_default=db.func.current_timestamp())
    aggiornato_il = db.Column(db.DateTime, nullable=False, default=utc_now, onupdate=utc_now, server_default=db.func.current_timestamp())
    archiviato_il = db.Column(db.DateTime, nullable=True)
    dati_anonimizzati_il = db.Column(db.DateTime, nullable=True, index=True)

    legacy_persona_corso = db.relationship('PersonaCorso', foreign_keys=[legacy_persona_corso_id])
    recapiti = db.relationship('RecapitoPersona', back_populates='persona', lazy=True)

    @property
    def nome_completo(self):
        parti = [parte for parte in (self.nome, self.cognome) if parte]
        return ' '.join(parti) or self.legacy_nome_completo or f'Paziente #{self.id}'

    def recapito_principale(self, tipo):
        attivi = [
            recapito
            for recapito in self.recapiti
            if recapito.tipo == tipo and recapito.archiviato_il is None
        ]
        if not attivi:
            return None
        return next((recapito for recapito in attivi if recapito.principale), attivi[0])

    @property
    def telefono(self):
        recapito = self.recapito_principale('telefono')
        return recapito.valore if recapito else None

    @property
    def email(self):
        recapito = self.recapito_principale('email')
        return recapito.valore if recapito else None

    @property
    def numero_pratiche(self):
        preloaded = getattr(self, '_numero_pratiche_precaricato', None)
        if preloaded is not None:
            return preloaded
        return len(_patient_practices(self))

    __table_args__ = (
        db.CheckConstraint(
            "sesso_anagrafico IS NULL OR sesso_anagrafico IN ('F','M')",
            name='ck_persona_sesso_anagrafico',
        ),
        db.CheckConstraint(
            "stato IN ('attiva','archiviata')",
            name='ck_persona_stato',
        ),
        db.CheckConstraint(
            "(stato = 'archiviata' AND archiviato_il IS NOT NULL) OR "
            "(stato = 'attiva' AND archiviato_il IS NULL)",
            name='ck_persona_archiviazione_coerente',
        ),
        db.UniqueConstraint(
            'legacy_persona_corso_id',
            name='uq_persona_legacy_persona_corso_id',
        ),
        db.Index('ix_persona_cognome_nome', 'cognome', 'nome'),
        db.Index('ix_persona_data_nascita', 'data_nascita'),
        db.Index('ix_persona_stato', 'stato'),
    )


class CalendarPatientDecision(db.Model):
    """Manual decision that links or excludes one Calendar event for a patient."""

    id = db.Column(db.Integer, primary_key=True)
    persona_id = db.Column(
        db.Integer,
        db.ForeignKey(
            'persona.id',
            name='fk_calendar_patient_decision_persona',
            ondelete='RESTRICT',
        ),
        nullable=False,
    )
    google_event_id = db.Column(db.String(255), nullable=False)
    decision = db.Column(db.String(20), nullable=False)
    decided_at = db.Column(
        db.DateTime,
        nullable=False,
        default=utc_now,
        server_default=db.func.current_timestamp(),
    )
    admin_id = db.Column(
        db.Integer,
        db.ForeignKey(
            'admin.id',
            name='fk_calendar_patient_decision_admin',
            ondelete='SET NULL',
        ),
        nullable=True,
    )

    persona = db.relationship('Persona', foreign_keys=[persona_id])
    admin = db.relationship('Admin', foreign_keys=[admin_id])

    __table_args__ = (
        db.CheckConstraint(
            "decision IN ('linked','rejected')",
            name='ck_calendar_patient_decision_value',
        ),
        db.UniqueConstraint(
            'persona_id',
            'google_event_id',
            name='uq_calendar_patient_decision_patient_event',
        ),
        db.Index(
            'ix_calendar_patient_decision_patient_status',
            'persona_id',
            'decision',
        ),
        db.Index(
            'uq_calendar_patient_decision_linked_event',
            'google_event_id',
            unique=True,
            sqlite_where=sql_text("decision = 'linked'"),
            postgresql_where=sql_text("decision = 'linked'"),
        ),
    )


class RecapitoPersona(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    persona_id = db.Column(db.Integer, db.ForeignKey('persona.id', name='fk_recapito_persona_persona', ondelete='RESTRICT'), nullable=False)
    tipo = db.Column(db.String(20), nullable=False)
    valore = db.Column(db.String(254), nullable=False)
    valore_normalizzato = db.Column(db.String(254), nullable=False)
    principale = db.Column(db.Boolean, nullable=False, default=False, server_default=sql_false())
    etichetta = db.Column(db.String(80), nullable=True)
    creato_il = db.Column(db.DateTime, nullable=False, default=utc_now, server_default=db.func.current_timestamp())
    archiviato_il = db.Column(db.DateTime, nullable=True)

    persona = db.relationship('Persona', back_populates='recapiti')

    __table_args__ = (
        db.CheckConstraint("tipo IN ('telefono','email')", name='ck_recapito_persona_tipo'),
        db.CheckConstraint(
            'archiviato_il IS NULL OR principale = false',
            name='ck_recapito_persona_archiviato_non_principale',
        ),
        db.UniqueConstraint(
            'persona_id', 'tipo', 'valore_normalizzato',
            name='uq_recapito_persona_valore',
        ),
        db.Index('ix_recapito_persona_persona_id', 'persona_id'),
        db.Index('ix_recapito_persona_ricerca', 'tipo', 'valore_normalizzato'),
        db.Index(
            'uq_recapito_persona_principale_attivo',
            'persona_id', 'tipo',
            unique=True,
            sqlite_where=sql_text('principale = 1 AND archiviato_il IS NULL'),
            postgresql_where=sql_text('principale IS TRUE AND archiviato_il IS NULL'),
        ),
    )


class PatientContactReview(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('persona.id', ondelete='RESTRICT'), nullable=False, index=True)
    contact_type = db.Column(db.String(20), nullable=False)
    proposed_value = db.Column(db.String(254), nullable=False)
    normalized_value = db.Column(db.String(254), nullable=False)
    status = db.Column(db.String(20), nullable=False, default='pending', server_default='pending')
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    resolved_at = db.Column(db.DateTime)
    resolved_by_admin_id = db.Column(db.Integer, db.ForeignKey('admin.id', ondelete='SET NULL'))
    __table_args__ = (
        db.CheckConstraint("contact_type IN ('telefono','email')", name='ck_contact_review_type'),
        db.CheckConstraint("status IN ('pending','accepted','added','dismissed')", name='ck_contact_review_status'),
        db.Index('uq_pending_patient_contact_review', 'patient_id', 'contact_type', 'normalized_value',
                 unique=True, sqlite_where=sql_text("status = 'pending'"),
                 postgresql_where=sql_text("status = 'pending'")),
    )


class RelazionePersona(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    persona_assistita_id = db.Column(db.Integer, db.ForeignKey('persona.id', name='fk_relazione_persona_assistita', ondelete='RESTRICT'), nullable=False)
    persona_referente_id = db.Column(db.Integer, db.ForeignKey('persona.id', name='fk_relazione_persona_referente', ondelete='RESTRICT'), nullable=False)
    ruolo = db.Column(db.String(30), nullable=False)
    contatto_principale = db.Column(db.Boolean, nullable=False, default=False, server_default=sql_false())
    referente_comunicazioni = db.Column(db.Boolean, nullable=False, default=False, server_default=sql_false())
    referente_consensi = db.Column(db.Boolean, nullable=False, default=False, server_default=sql_false())
    note = db.Column(db.Text, nullable=True)
    stato = db.Column(db.String(20), nullable=False, default='attiva', server_default='attiva')
    creato_il = db.Column(db.DateTime, nullable=False, default=utc_now, server_default=db.func.current_timestamp())
    aggiornato_il = db.Column(db.DateTime, nullable=False, default=utc_now, onupdate=utc_now, server_default=db.func.current_timestamp())
    archiviato_il = db.Column(db.DateTime, nullable=True)

    persona_assistita = db.relationship('Persona', foreign_keys=[persona_assistita_id])
    persona_referente = db.relationship('Persona', foreign_keys=[persona_referente_id])

    __table_args__ = (
        db.CheckConstraint('persona_assistita_id <> persona_referente_id', name='ck_relazione_persona_no_self'),
        db.CheckConstraint(
            "ruolo IN ('madre','padre','tutore','affidatario','caregiver','altro')",
            name='ck_relazione_persona_ruolo',
        ),
        db.CheckConstraint("stato IN ('attiva','archiviata')", name='ck_relazione_persona_stato'),
        db.CheckConstraint(
            "(stato = 'attiva' AND archiviato_il IS NULL) OR "
            "(stato = 'archiviata' AND archiviato_il IS NOT NULL)",
            name='ck_relazione_persona_archiviazione_coerente',
        ),
        db.CheckConstraint(
            "archiviato_il IS NULL OR "
            "(contatto_principale = false AND referente_comunicazioni = false AND referente_consensi = false)",
            name='ck_relazione_persona_archiviata_senza_ruoli_attivi',
        ),
        db.UniqueConstraint(
            'persona_assistita_id', 'persona_referente_id', 'ruolo',
            name='uq_relazione_persona',
        ),
        db.Index('ix_relazione_persona_assistita_id', 'persona_assistita_id'),
        db.Index('ix_relazione_persona_referente_id', 'persona_referente_id'),
        db.Index(
            'uq_relazione_persona_contatto_principale_attivo',
            'persona_assistita_id',
            unique=True,
            sqlite_where=sql_text("contatto_principale = 1 AND stato = 'attiva' AND archiviato_il IS NULL"),
            postgresql_where=sql_text("contatto_principale IS TRUE AND stato = 'attiva' AND archiviato_il IS NULL"),
        ),
        db.Index(
            'uq_relazione_persona_comunicazioni_attivo',
            'persona_assistita_id',
            unique=True,
            sqlite_where=sql_text("referente_comunicazioni = 1 AND stato = 'attiva' AND archiviato_il IS NULL"),
            postgresql_where=sql_text("referente_comunicazioni IS TRUE AND stato = 'attiva' AND archiviato_il IS NULL"),
        ),
    )


class SegnalazioneDuplicato(db.Model):
    """Storage minimo per una futura segnalazione di possibile duplicato.

    PAZ-A1 conserva soltanto la coppia e il livello. Decisioni ``non_unire``/
    ``fuso``, motivi e fingerprint vengono introdotti insieme al workflow di
    deduplicazione, perché la loro semantica dipende dai dati confrontati.
    """

    id = db.Column(db.Integer, primary_key=True)
    persona_a_id = db.Column(
        db.Integer,
        db.ForeignKey('persona.id', name='fk_segnalazione_duplicato_persona_a', ondelete='RESTRICT'),
        nullable=False,
    )
    persona_b_id = db.Column(
        db.Integer,
        db.ForeignKey('persona.id', name='fk_segnalazione_duplicato_persona_b', ondelete='RESTRICT'),
        nullable=False,
    )
    livello = db.Column(db.String(20), nullable=False)
    creato_il = db.Column(db.DateTime, nullable=False, default=utc_now, server_default=db.func.current_timestamp())

    __table_args__ = (
        db.CheckConstraint('persona_a_id < persona_b_id', name='ck_segnalazione_duplicato_id_ordinati'),
        db.CheckConstraint("livello IN ('forte','probabile')", name='ck_segnalazione_duplicato_livello'),
        db.UniqueConstraint(
            'persona_a_id', 'persona_b_id',
            name='uq_segnalazione_duplicato_coppia',
        ),
        db.Index('ix_segnalazione_duplicato_persona_a_id', 'persona_a_id'),
        db.Index('ix_segnalazione_duplicato_persona_b_id', 'persona_b_id'),
    )


class FusionePersona(db.Model):
    """Header auditabile di una futura fusione già conclusa con successo.

    PAZ-A1 non conserva snapshot o mappe JSON. Il dettaglio dei record spostati
    sarà progettato insieme alla procedura transazionale di fusione, quando
    potrà essere validato e testato end-to-end.
    """

    id = db.Column(db.Integer, primary_key=True)
    persona_principale_id = db.Column(
        db.Integer,
        db.ForeignKey('persona.id', name='fk_fusione_persona_principale', ondelete='RESTRICT'),
        nullable=False,
    )
    persona_secondaria_id = db.Column(
        db.Integer,
        db.ForeignKey('persona.id', name='fk_fusione_persona_secondaria', ondelete='RESTRICT'),
        nullable=False,
    )
    operazione_id = db.Column(db.String(36), nullable=False)
    stato = db.Column(db.String(20), nullable=False, default='applicata', server_default='applicata')
    applicata_il = db.Column(db.DateTime, nullable=False, default=utc_now, server_default=db.func.current_timestamp())
    annullata_il = db.Column(db.DateTime, nullable=True)
    admin_id = db.Column(
        db.Integer,
        db.ForeignKey('admin.id', name='fk_fusione_persona_admin', ondelete='RESTRICT'),
        nullable=False,
    )

    __table_args__ = (
        db.CheckConstraint('persona_principale_id <> persona_secondaria_id', name='ck_fusione_persona_no_self'),
        db.CheckConstraint("stato IN ('applicata','annullata')", name='ck_fusione_persona_stato'),
        db.CheckConstraint(
            "(stato = 'applicata' AND annullata_il IS NULL) OR "
            "(stato = 'annullata' AND annullata_il IS NOT NULL)",
            name='ck_fusione_persona_stato_temporale',
        ),
        db.UniqueConstraint('operazione_id', name='uq_fusione_persona_operazione_id'),
        db.Index('ix_fusione_persona_principale_id', 'persona_principale_id'),
        db.Index('ix_fusione_persona_secondaria_id', 'persona_secondaria_id'),
    )


def _prepare_persona_for_storage(mapper, connection, target):
    target.nome = normalize_patient_name(target.nome)
    target.cognome = normalize_patient_name(target.cognome)
    target.codice_fiscale = normalize_tax_code(target.codice_fiscale)
    target.sesso_anagrafico = validate_sex_code(target.sesso_anagrafico)


def _prepare_recapito_for_storage(mapper, connection, target):
    target.tipo = str(target.tipo or '').strip().casefold()
    if target.tipo == 'telefono':
        target.valore = str(target.valore or '').strip()
        target.valore_normalizzato = normalize_phone_number(target.valore)
    elif target.tipo == 'email':
        target.valore = str(target.valore or '').strip()
        target.valore_normalizzato = normalize_email_address(target.valore)
    else:
        raise ValueError('Tipo recapito non ammesso.')
    if target.valore_normalizzato is None:
        raise ValueError('Il recapito non può essere vuoto.')


def _prepare_relazione_for_storage(mapper, connection, target):
    target.ruolo = validate_relationship_role(target.ruolo)


event.listen(Persona, 'before_insert', _prepare_persona_for_storage)
event.listen(Persona, 'before_update', _prepare_persona_for_storage)
event.listen(RecapitoPersona, 'before_insert', _prepare_recapito_for_storage)
event.listen(RecapitoPersona, 'before_update', _prepare_recapito_for_storage)
event.listen(RelazionePersona, 'before_insert', _prepare_relazione_for_storage)
event.listen(RelazionePersona, 'before_update', _prepare_relazione_for_storage)


class PercorsoAccompagnamento(db.Model):
    reminder_emails = db.Column(db.JSON(none_as_null=True))
    payment_price_cents = db.Column(db.Integer, nullable=True)
    payment_due_percent = db.Column(db.Integer, nullable=True)
    id = db.Column(db.Integer, primary_key=True)
    titolo = db.Column(db.String(200), nullable=False)
    slug = db.Column(db.String(120), unique=True, nullable=False)
    descrizione = db.Column(db.Text, nullable=True)
    capienza_coppie = db.Column(db.Integer, nullable=True)
    luogo = db.Column(db.String(200), nullable=True)
    contatti = db.Column(db.String(200), default='3806317175', nullable=True)
    stato = db.Column(db.String(20), default='Aperto', nullable=False)
    creato_il = db.Column(db.DateTime, default=utc_now)


class IncontroAccompagnamento(db.Model):
    end_time = db.Column(db.String(5))

    @property
    def duration_minutes(self):
        if not self.end_time or not self.ora:
            return 120
        return int((datetime.strptime(self.end_time, '%H:%M') - datetime.strptime(self.ora, '%H:%M')).total_seconds() / 60)

    id = db.Column(db.Integer, primary_key=True)
    percorso_id = db.Column(db.Integer, db.ForeignKey('percorso_accompagnamento.id'), nullable=False)
    numero = db.Column(db.Integer, nullable=False)
    data = db.Column(db.String(20), nullable=False)
    ora = db.Column(db.String(10), nullable=True)
    professionista = db.Column(db.String(100), nullable=False)
    tema = db.Column(db.String(200), nullable=False)
    luogo = db.Column(db.String(200), nullable=True)
    note = db.Column(db.Text, nullable=True)
    creato_il = db.Column(db.DateTime, default=utc_now)
    google_event_id = db.Column(db.String(255), nullable=True)
    sincronizzazione = db.Column(db.String(30), default='da_sincronizzare', nullable=False, index=True)
    archiviato_il = db.Column(db.DateTime, nullable=True, index=True)
    percorso = db.relationship('PercorsoAccompagnamento', backref=db.backref('incontri', lazy=True, cascade='all, delete-orphan'))


class IscrizioneCorso(db.Model):
    academy_photo = db.deferred(db.Column(db.LargeBinary))
    billing_details = db.Column(db.JSON(none_as_null=True), nullable=True)
    id = db.Column(db.Integer, primary_key=True)
    corso_id = db.Column(db.Integer, db.ForeignKey('corso.id'), nullable=True)
    persona_id = db.Column(db.Integer, db.ForeignKey('persona_corso.id'), nullable=True)
    persona_v2_id = db.Column(
        db.Integer,
        db.ForeignKey('persona.id', name='fk_iscrizione_corso_persona_v2', ondelete='RESTRICT'),
        nullable=True,
        index=True,
    )
    percorso_accompagnamento_id = db.Column(db.Integer, db.ForeignKey('percorso_accompagnamento.id'), nullable=True)
    corso_tipo = db.Column(db.String(80), nullable=False)
    corso_titolo = db.Column(db.String(200), nullable=False)
    nome = db.Column(db.String(100), nullable=False)
    telefono = db.Column(db.String(20), nullable=False)
    email = db.Column(db.String(100), nullable=True)
    codice_fiscale = db.Column(db.String(32), nullable=False)
    data_corso = db.Column(db.String(255), nullable=True)
    partecipazione = db.Column(db.String(100), nullable=True)
    note = db.Column(db.Text, nullable=True)
    dati_extra = db.Column(db.Text, nullable=True)
    tipo_richiesta = db.Column(db.String(40), default='richiesta_iscrizione', nullable=False)
    posti = db.Column(db.Integer, default=1, nullable=False)
    consenso_privacy = db.Column(db.Boolean, default=False, nullable=False)
    consenso_immagini = db.Column(db.Boolean, default=False, nullable=False)
    consenso_dati_gravidanza = db.Column(db.Boolean, default=False, nullable=False)
    consenso_dati_gravidanza_il = db.Column(db.DateTime, nullable=True)
    informativa_terzi_consegnata_il = db.Column(db.DateTime, nullable=True)
    informativa_terzi_destinatario = db.Column(db.String(160), nullable=True)
    stato = db.Column(db.String(20), default='Nuova', nullable=False)
    creato_il = db.Column(db.DateTime, default=utc_now)
    scadenza_gestione = db.Column(db.DateTime, nullable=True, index=True)
    posti_richiesti = db.Column(db.Integer, default=1, nullable=False)
    token_lista_attesa = db.Column(db.String(96), unique=True, nullable=True, index=True)
    invito_lista_attesa_il = db.Column(db.DateTime, nullable=True)
    scadenza_invito_lista_attesa = db.Column(db.DateTime, nullable=True, index=True)
    superamento_capienza_motivo = db.Column(db.Text, nullable=True)
    archiviata_il = db.Column(db.DateTime, nullable=True, index=True)
    dati_anonimizzati_il = db.Column(db.DateTime, nullable=True, index=True)
    corso = db.relationship('Corso', backref=db.backref('iscrizioni', lazy=True))
    persona = db.relationship('PersonaCorso', backref=db.backref('iscrizioni', lazy=True))
    persona_v2 = db.relationship('Persona', foreign_keys=[persona_v2_id])
    percorso_accompagnamento = db.relationship(
        'PercorsoAccompagnamento',
        backref=db.backref('iscrizioni', lazy=True)
    )

    def extra_dict(self):
        if not self.dati_extra:
            return {}
        try:
            return json.loads(self.dati_extra)
        except json.JSONDecodeError:
            return {}

    @property
    def autorizzazioni_immagini_attive(self):
        return [
            autorizzazione
            for autorizzazione in self.autorizzazioni_immagini
            if autorizzazione.revocato_il is None
        ]


class CourseRecoveryInvitation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    source_registration_id = db.Column(db.Integer, db.ForeignKey('iscrizione_corso.id'), nullable=False, unique=True)
    edition_id = db.Column(db.Integer, db.ForeignKey('corso.id'), nullable=False, index=True)
    token = db.Column(db.String(96), nullable=False, unique=True)
    seats = db.Column(db.Integer, nullable=False)
    sent_at = db.Column(db.DateTime)
    hold_until = db.Column(db.DateTime, index=True)
    send_status = db.Column(db.String(30), nullable=False, default='Da contattare')
    completed_registration_id = db.Column(db.Integer, db.ForeignKey('iscrizione_corso.id'), unique=True)


class CourseReceipt(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    registration_id = db.Column(db.Integer, db.ForeignKey('iscrizione_corso.id'), nullable=False, index=True)
    action = db.Column(db.String(20), nullable=False)
    member = db.Column(db.String(10), nullable=False)
    amount_cents = db.Column(db.Integer, nullable=False)
    method = db.Column(db.String(20))
    actor = db.Column(db.String(100), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    corrects_id = db.Column(db.Integer, db.ForeignKey('course_receipt.id'), unique=True)
    reason = db.Column(db.Text)
    before = db.Column(db.JSON, nullable=False)
    after = db.Column(db.JSON, nullable=False)


class RichiestaAzienda(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    organizzazione = db.Column(db.String(160), nullable=False, index=True)
    referente = db.Column(db.String(100), nullable=False, index=True)
    telefono = db.Column(db.String(20), nullable=False)
    email = db.Column(db.String(100), nullable=False, index=True)
    tipo_organizzazione = db.Column(db.String(60), nullable=False)
    corso_tipo = db.Column(db.String(80), nullable=False, index=True)
    partecipanti_stimati = db.Column(db.Integer, nullable=True)
    sede_preferita = db.Column(db.String(60), nullable=False)
    periodo_preferito = db.Column(db.String(160), nullable=True)
    note = db.Column(db.Text, nullable=True)
    consenso_privacy = db.Column(db.Boolean, default=False, nullable=False)
    stato = db.Column(db.String(30), default='Nuova', nullable=False, index=True)
    scadenza_gestione = db.Column(db.DateTime, nullable=True, index=True)
    corso_generato_id = db.Column(db.Integer, db.ForeignKey('corso.id'), nullable=True, index=True)
    creato_il = db.Column(db.DateTime, default=utc_now, nullable=False, index=True)
    aggiornato_il = db.Column(db.DateTime, default=utc_now, onupdate=utc_now, nullable=False)
    archiviata_il = db.Column(db.DateTime, nullable=True, index=True)
    dati_anonimizzati_il = db.Column(db.DateTime, nullable=True, index=True)
    corso_generato = db.relationship(
        'Corso',
        foreign_keys=[corso_generato_id],
        backref=db.backref('richiesta_azienda_origine', uselist=False),
    )


class AutorizzazioneImmagini(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    iscrizione_id = db.Column(
        db.Integer,
        db.ForeignKey('iscrizione_corso.id'),
        nullable=False,
        index=True,
    )
    soggetto_nome = db.Column(db.String(160), nullable=False)
    soggetto_tipo = db.Column(db.String(20), nullable=False)
    finalita_didattica = db.Column(db.Boolean, default=False, nullable=False)
    finalita_informativa = db.Column(db.Boolean, default=False, nullable=False)
    finalita_promozionale = db.Column(db.Boolean, default=False, nullable=False)
    canale_sito = db.Column(db.Boolean, default=False, nullable=False)
    canale_social = db.Column(db.Boolean, default=False, nullable=False)
    canale_materiali = db.Column(db.Boolean, default=False, nullable=False)
    primo_genitore_nome = db.Column(db.String(160), nullable=True)
    secondo_genitore_nome = db.Column(db.String(160), nullable=True)
    responsabilita_esclusiva = db.Column(db.Boolean, default=False, nullable=False)
    versione_informativa = db.Column(db.String(20), nullable=False)
    prestato_il = db.Column(db.DateTime, default=utc_now, nullable=False, index=True)
    revocato_il = db.Column(db.DateTime, nullable=True, index=True)
    note = db.Column(db.Text, nullable=True)
    iscrizione = db.relationship(
        'IscrizioneCorso',
        backref=db.backref(
            'autorizzazioni_immagini',
            lazy=True,
            cascade='all, delete-orphan',
        ),
    )


class PresenzaAccompagnamento(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    iscrizione_id = db.Column(db.Integer, db.ForeignKey('iscrizione_corso.id'), nullable=False)
    incontro_id = db.Column(db.Integer, db.ForeignKey('incontro_accompagnamento.id'), nullable=False)
    presente = db.Column(db.Boolean, nullable=True)
    note = db.Column(db.Text, nullable=True)
    aggiornata_il = db.Column(db.DateTime, default=utc_now, onupdate=utc_now)
    iscrizione = db.relationship('IscrizioneCorso', backref=db.backref('presenze_accompagnamento', lazy=True))
    incontro = db.relationship('IncontroAccompagnamento', backref=db.backref('presenze', lazy=True))


class RegistroEvento(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    categoria = db.Column(db.String(40), nullable=False, index=True)
    esito = db.Column(db.String(20), nullable=False, default='info', index=True)
    messaggio = db.Column(db.Text, nullable=False)
    entita_tipo = db.Column(db.String(80), nullable=True, index=True)
    entita_id = db.Column(db.Integer, nullable=True, index=True)
    dettagli = db.Column(db.Text, nullable=True)
    creato_il = db.Column(db.DateTime, default=utc_now, index=True)
    risolto_il = db.Column(db.DateTime, nullable=True, index=True)
    nota_risoluzione = db.Column(db.Text, nullable=True)

    def dettagli_dict(self):
        if not self.dettagli:
            return {}
        try:
            return json.loads(self.dettagli)
        except json.JSONDecodeError:
            return {}


class AttivitaAdmin(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    titolo = db.Column(db.String(180), nullable=False)
    stato = db.Column(db.String(20), default='Aperta', nullable=False, index=True)
    scadenza = db.Column(db.DateTime, nullable=False, index=True)
    entita_tipo = db.Column(db.String(40), nullable=True, index=True)
    entita_id = db.Column(db.Integer, nullable=True, index=True)
    note = db.Column(db.Text, nullable=True)
    creata_il = db.Column(db.DateTime, default=utc_now, nullable=False)
    aggiornata_il = db.Column(db.DateTime, default=utc_now, onupdate=utc_now, nullable=False)


class NotaAdmin(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    entita_tipo = db.Column(db.String(40), nullable=False, index=True)
    entita_id = db.Column(db.Integer, nullable=False, index=True)
    testo = db.Column(db.Text, nullable=False)
    creata_il = db.Column(db.DateTime, default=utc_now, nullable=False, index=True)
    aggiornata_il = db.Column(db.DateTime, default=utc_now, onupdate=utc_now, nullable=False)


class EmailOperativa(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    entita_tipo = db.Column(db.String(40), nullable=True, index=True)
    entita_id = db.Column(db.Integer, nullable=True, index=True)
    destinatario = db.Column(db.String(255), nullable=False)
    oggetto = db.Column(db.String(255), nullable=False)
    corpo = db.Column(db.Text, nullable=False)
    stato = db.Column(db.String(20), nullable=False, index=True)
    errore = db.Column(db.Text, nullable=True)
    inviata_il = db.Column(db.DateTime, nullable=True, index=True)
    creata_il = db.Column(db.DateTime, default=utc_now, nullable=False)
    scade_il = db.Column(db.DateTime, nullable=False, index=True)


class PropostaSlot(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    token = db.Column(db.String(96), unique=True, nullable=False, index=True)
    entita_tipo = db.Column(db.String(40), nullable=False, index=True)
    entita_id = db.Column(db.Integer, nullable=False, index=True)
    data_proposta = db.Column(db.String(20), nullable=False)
    ora_proposta = db.Column(db.String(10), nullable=False)
    durata_minuti = db.Column(db.Integer, nullable=False, default=30)
    stato = db.Column(db.String(20), nullable=False, default='Inviata', index=True)
    scade_il = db.Column(db.DateTime, nullable=False, index=True)
    creata_il = db.Column(db.DateTime, default=utc_now, nullable=False)
    accettata_il = db.Column(db.DateTime, nullable=True)


def can_receive_slot_proposal(booking):
    if isinstance(booking, CallSonno):
        return booking.stato in {'In attesa', 'Confermata'} and booking.archiviata_il is None
    return (isinstance(booking, Appuntamento)
            and booking.stato in {'In attesa', 'Confermato'} and booking.archiviato_il is None)


def pending_slot_revocation(booking):
    return db.update(PropostaSlot).where(
        PropostaSlot.entita_tipo == type(booking).__name__,
        PropostaSlot.entita_id == booking.id,
        PropostaSlot.stato == 'Inviata',
    ).values(stato='Revocata')


@event.listens_for(Appuntamento, 'after_update')
@event.listens_for(CallSonno, 'after_update')
def revoke_obsolete_slot_proposals(mapper, connection, booking):
    # Direct edits, Calendar reconciliation and cancellations all change the same booking.
    fields = sa_inspect(booking).attrs
    moved = any(fields[key].history.has_changes() for key in ('data', 'ora'))
    archive_field = 'archiviata_il' if isinstance(booking, CallSonno) else 'archiviato_il'
    eligibility_changed = fields.stato.history.has_changes() or fields[archive_field].history.has_changes()
    if moved or (eligibility_changed and not can_receive_slot_proposal(booking)):
        connection.execute(pending_slot_revocation(booking))


class BloccoAgenda(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    titolo = db.Column(db.String(160), nullable=False)
    data = db.Column(db.String(20), nullable=False, index=True)
    ora = db.Column(db.String(10), nullable=False)
    durata_minuti = db.Column(db.Integer, nullable=False, default=30)
    note = db.Column(db.Text, nullable=True)
    google_event_id = db.Column(db.String(255), nullable=True)
    sincronizzazione = db.Column(db.String(30), default='da_sincronizzare', nullable=False, index=True)
    creato_il = db.Column(db.DateTime, default=utc_now, nullable=False, index=True)
    archiviato_il = db.Column(db.DateTime, nullable=True, index=True)


class RegistroModifica(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    azione = db.Column(db.String(80), nullable=False, index=True)
    entita_tipo = db.Column(db.String(40), nullable=False, index=True)
    entita_id = db.Column(db.Integer, nullable=False, index=True)
    dettagli = db.Column(db.Text, nullable=True)
    admin_id = db.Column(db.Integer, db.ForeignKey('admin.id'), nullable=True)
    creato_il = db.Column(db.DateTime, default=utc_now, nullable=False, index=True)


class CollegamentoPersona(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    persona_id = db.Column(db.Integer, db.ForeignKey('persona_corso.id'), nullable=False, index=True)
    entita_tipo = db.Column(db.String(40), nullable=False, index=True)
    entita_id = db.Column(db.Integer, nullable=False, index=True)
    creato_il = db.Column(db.DateTime, default=utc_now, nullable=False)
    persona = db.relationship('PersonaCorso', backref=db.backref('collegamenti_pratiche', lazy=True))
    __table_args__ = (db.UniqueConstraint('entita_tipo', 'entita_id', name='uq_collegamento_persona_pratica'),)


class ConsensoPrivacyPaziente(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    persona_id = db.Column(db.Integer, db.ForeignKey('persona_corso.id'), nullable=True, index=True)
    persona_v2_id = db.Column(
        db.Integer,
        db.ForeignKey(
            'persona.id',
            name='fk_consenso_privacy_paziente_persona_v2',
            ondelete='RESTRICT',
        ),
        nullable=True,
        index=True,
    )
    entita_tipo = db.Column(db.String(40), nullable=False, index=True)
    entita_id = db.Column(db.Integer, nullable=False, index=True)
    accettato = db.Column(db.Boolean, default=False, nullable=False)
    accettato_il = db.Column(db.DateTime, nullable=True)
    creato_il = db.Column(db.DateTime, default=utc_now, nullable=False)
    persona = db.relationship(
        'PersonaCorso',
        backref=db.backref('consensi_privacy', lazy=True, cascade='all, delete-orphan'),
    )
    persona_v2 = db.relationship(
        'Persona',
        foreign_keys=[persona_v2_id],
        backref=db.backref('consensi_privacy_v2', lazy=True),
    )
    __table_args__ = (
        db.CheckConstraint(
            '(persona_id IS NOT NULL AND persona_v2_id IS NULL) OR '
            '(persona_id IS NULL AND persona_v2_id IS NOT NULL)',
            name='ck_consenso_privacy_paziente_un_solo_modello',
        ),
        db.UniqueConstraint(
            'entita_tipo',
            'entita_id',
            name='uq_consenso_privacy_pratica',
        ),
    )


def registra_evento(categoria, esito, messaggio, entita_tipo=None, entita_id=None, dettagli=None):
    """Registra un evento operativo senza interrompere il flusso principale."""
    try:
        evento = RegistroEvento(
            categoria=categoria,
            esito=esito,
            messaggio=messaggio,
            entita_tipo=entita_tipo,
            entita_id=entita_id,
            dettagli=json.dumps(dettagli, ensure_ascii=False) if dettagli else None,
        )
        db.session.add(evento)
        db.session.commit()
        return evento
    except Exception as errore:
        db.session.rollback()
        logger.error(f'>>> Impossibile registrare evento operativo: {errore}', exc_info=True)
        return None


def registra_modifica(azione, entita_tipo, entita_id, dettagli=None):
    """Conserva una traccia append-only delle operazioni amministrative."""
    admin_id = current_user.id if current_user.is_authenticated else None
    record = RegistroModifica(
        azione=azione,
        entita_tipo=entita_tipo,
        entita_id=entita_id,
        dettagli=json.dumps(dettagli, ensure_ascii=False) if dettagli else None,
        admin_id=admin_id,
    )
    db.session.add(record)
    db.session.commit()
    return record


def prossima_scadenza_lavorativa(adesso=None):
    """Restituisce le 18 del primo giorno lavorativo successivo."""
    riferimento = adesso or local_now()
    candidato = riferimento.date() + timedelta(days=1)
    while candidato.weekday() >= 6 or is_festivo(candidato):
        candidato += timedelta(days=1)
    return datetime.combine(candidato, datetime_time(hour=18))


def _scadenza_da_form(valore, fallback=None):
    if valore:
        try:
            return datetime.fromisoformat(valore)
        except ValueError:
            pass
    return fallback or prossima_scadenza_lavorativa()


def _invia_email_tracciata(msg, entita_tipo=None, entita_id=None, *, commit_before_send=True):
    """Invia via SMTP e conserva la copia per il termine della pratica collegata."""
    destinatario = ', '.join(str(destinatario or '') for destinatario in (msg.recipients or []))
    giorni_conservazione = {
        'RichiestaAzienda': GIORNI_CONSERVAZIONE_RICHIESTE,
        'CallSonno': GIORNI_CONSERVAZIONE_CORSI_E_SONNO,
        'IscrizioneCorso': GIORNI_CONSERVAZIONE_CORSI_E_SONNO,
        'IncontroAccompagnamento': GIORNI_CONSERVAZIONE_CORSI_E_SONNO,
    }.get(entita_tipo, GIORNI_CONSERVAZIONE_PRENOTAZIONI)
    record = EmailOperativa(
        entita_tipo=entita_tipo,
        entita_id=entita_id,
        destinatario=destinatario,
        oggetto=msg.subject or '',
        corpo=msg.body or '',
        stato='in_preparazione',
        scade_il=utc_now() + timedelta(days=giorni_conservazione),
    )
    db.session.add(record)
    if commit_before_send:
        db.session.commit()
    else:
        db.session.flush()
    try:
        mail.send(msg)
        record.stato = 'soppressa' if app.config.get('MAIL_SUPPRESS_SEND') else 'inviata'
        record.inviata_il = utc_now()
        db.session.commit()
        return True
    except Exception as errore:
        if not commit_before_send:
            db.session.rollback()
            raise
        record.stato = 'fallita'
        record.errore = str(errore)
        db.session.commit()
        raise


def elimina_email_scadute(adesso=None):
    """Elimina le copie operative al termine previsto per la relativa pratica."""
    limite = adesso or utc_now()
    eliminate = 0
    termini_per_tipo = {
        'RichiestaAzienda': GIORNI_CONSERVAZIONE_RICHIESTE,
        'CallSonno': GIORNI_CONSERVAZIONE_CORSI_E_SONNO,
        'IscrizioneCorso': GIORNI_CONSERVAZIONE_CORSI_E_SONNO,
        'IncontroAccompagnamento': GIORNI_CONSERVAZIONE_CORSI_E_SONNO,
    }
    for entita_tipo, giorni in termini_per_tipo.items():
        eliminate += EmailOperativa.query.filter(
            EmailOperativa.entita_tipo == entita_tipo,
            EmailOperativa.creata_il <= limite - timedelta(days=giorni),
        ).delete(synchronize_session=False)
    eliminate += EmailOperativa.query.filter(EmailOperativa.scade_il <= limite).delete(
        synchronize_session=False
    )
    db.session.commit()
    return eliminate


def _data_iso_scaduta(valore, limite):
    if not valore:
        return False
    try:
        return date.fromisoformat(str(valore)[:10]) <= limite
    except (TypeError, ValueError):
        return False


def _pulisci_dati_operativi_collegati(entita_tipo, entita_id):
    NotaAdmin.query.filter_by(entita_tipo=entita_tipo, entita_id=entita_id).delete(
        synchronize_session=False
    )
    AttivitaAdmin.query.filter_by(entita_tipo=entita_tipo, entita_id=entita_id).delete(
        synchronize_session=False
    )
    PropostaSlot.query.filter_by(entita_tipo=entita_tipo, entita_id=entita_id).delete(
        synchronize_session=False
    )
    RegistroModifica.query.filter_by(entita_tipo=entita_tipo, entita_id=entita_id).update(
        {'dettagli': None},
        synchronize_session=False,
    )
    RegistroEvento.query.filter_by(entita_tipo=entita_tipo, entita_id=entita_id).update(
        {'dettagli': None},
        synchronize_session=False,
    )


def _anonimizza_appuntamento(appuntamento, adesso):
    appuntamento.billing_details = None
    appuntamento.nome = ANONYMIZED_PERSON_PLACEHOLDER
    appuntamento.telefono = ''
    appuntamento.email = 'privacy-deleted@example.invalid'
    appuntamento.note = None
    appuntamento.google_event_id = None
    appuntamento.difformita_calendario = None
    appuntamento.dati_anonimizzati_il = adesso
    appuntamento.persona_v2 = None
    ConsensoPrivacyPaziente.query.filter_by(
        entita_tipo='Appuntamento',
        entita_id=appuntamento.id,
    ).delete(synchronize_session=False)
    CollegamentoPersona.query.filter_by(
        entita_tipo='Appuntamento',
        entita_id=appuntamento.id,
    ).delete(synchronize_session=False)
    _pulisci_dati_operativi_collegati('Appuntamento', appuntamento.id)


def _anonimizza_call_sonno(call, adesso):
    call.billing_details = None
    if call.questionario:
        db.session.delete(call.questionario)
    call.nome = ANONYMIZED_PERSON_PLACEHOLDER
    call.telefono = ''
    call.email = 'privacy-deleted@example.invalid'
    call.eta_bambino_mesi = 0
    call.difficolta_principale = ANONYMIZED_PERSON_PLACEHOLDER
    call.difficolta_altro = None
    call.ruolo_richiedente = None
    call.durata_difficolta = None
    call.obiettivo_call = None
    call.proposta_token = None
    call.riferimento_pagamento = None
    call.token_questionario = None
    call.google_event_id = None
    call.difformita_calendario = None
    call.utm_source = None
    call.utm_medium = None
    call.utm_campaign = None
    call.utm_content = None
    call.dati_anonimizzati_il = adesso
    call.persona_v2 = None
    ConsensoPrivacyPaziente.query.filter_by(
        entita_tipo='CallSonno',
        entita_id=call.id,
    ).delete(synchronize_session=False)
    CollegamentoPersona.query.filter_by(
        entita_tipo='CallSonno',
        entita_id=call.id,
    ).delete(synchronize_session=False)
    _pulisci_dati_operativi_collegati('CallSonno', call.id)


def _anonimizza_iscrizione(iscrizione, adesso):
    iscrizione.academy_photo = None
    iscrizione.billing_details = None
    iscrizione.nome = ANONYMIZED_PERSON_PLACEHOLDER
    iscrizione.telefono = ''
    iscrizione.email = None
    iscrizione.codice_fiscale = ''
    iscrizione.note = None
    iscrizione.dati_extra = None
    iscrizione.persona_id = None
    iscrizione.persona_v2_id = None
    iscrizione.token_lista_attesa = None
    iscrizione.superamento_capienza_motivo = None
    iscrizione.consenso_immagini = False
    iscrizione.dati_anonimizzati_il = adesso
    ConsensoPrivacyPaziente.query.filter_by(
        entita_tipo='IscrizioneCorso',
        entita_id=iscrizione.id,
    ).delete(synchronize_session=False)
    _pulisci_dati_operativi_collegati('IscrizioneCorso', iscrizione.id)


def _anonimizza_richiesta_azienda(richiesta, adesso):
    richiesta.organizzazione = ANONYMIZED_PERSON_PLACEHOLDER
    richiesta.referente = ANONYMIZED_PERSON_PLACEHOLDER
    richiesta.telefono = ''
    richiesta.email = 'privacy-deleted@example.invalid'
    richiesta.periodo_preferito = None
    richiesta.note = None
    richiesta.dati_anonimizzati_il = adesso
    _pulisci_dati_operativi_collegati('RichiestaAzienda', richiesta.id)


def _persona_ha_pratiche_identificabili(persona):
    if IscrizioneCorso.query.filter_by(
        persona_id=persona.id,
        dati_anonimizzati_il=None,
    ).first():
        return True
    for collegamento in CollegamentoPersona.query.filter_by(persona_id=persona.id):
        modello = {'Appuntamento': Appuntamento, 'CallSonno': CallSonno}.get(
            collegamento.entita_tipo
        )
        pratica = db.session.get(modello, collegamento.entita_id) if modello else None
        if pratica and pratica.dati_anonimizzati_il is None:
            return True
    return False


def _persona_v2_ha_pratiche_identificabili(persona):
    return bool(
        Appuntamento.query.filter_by(
            persona_id=persona.id,
            dati_anonimizzati_il=None,
        ).first()
        or CallSonno.query.filter_by(
            persona_id=persona.id,
            dati_anonimizzati_il=None,
        ).first()
        or IscrizioneCorso.query.filter_by(
            persona_v2_id=persona.id,
            dati_anonimizzati_il=None,
        ).first()
    )


def applica_conservazione_privacy(adesso=None):
    """Anonimizza i dati scaduti mantenendo riepiloghi e prove necessarie."""
    riferimento = adesso or utc_now()
    oggi = riferimento.date()
    conteggi = defaultdict(int)

    limite_prenotazioni = oggi - timedelta(days=GIORNI_CONSERVAZIONE_PRENOTAZIONI)
    for appuntamento in Appuntamento.query.filter(
        Appuntamento.dati_anonimizzati_il.is_(None),
        Appuntamento.stato.in_(['Concluso', 'Assente', 'Annullato']),
    ):
        if _data_iso_scaduta(appuntamento.data, limite_prenotazioni):
            _anonimizza_appuntamento(appuntamento, riferimento)
            conteggi['appuntamenti'] += 1

    limite_annuale = riferimento - timedelta(days=GIORNI_CONSERVAZIONE_CORSI_E_SONNO)
    for call in CallSonno.query.filter(
        CallSonno.dati_anonimizzati_il.is_(None),
        CallSonno.stato.in_(['Conclusa', 'Annullata']),
        CallSonno.aggiornato_il <= limite_annuale,
    ):
        _anonimizza_call_sonno(call, riferimento)
        conteggi['call_sonno'] += 1

    limite_corsi = oggi - timedelta(days=GIORNI_CONSERVAZIONE_CORSI_E_SONNO)
    for series in PercorsoAccompagnamento.query.filter(PercorsoAccompagnamento.reminder_emails.isnot(None)):
        if series.reminder_emails and max((m.data for m in series.incontri), default='') <= limite_corsi.isoformat():
            series.reminder_emails = []
            conteggi['elenchi_promemoria'] += 1
    limite_richieste = riferimento - timedelta(days=GIORNI_CONSERVAZIONE_RICHIESTE)
    for iscrizione in IscrizioneCorso.query.filter(
        IscrizioneCorso.dati_anonimizzati_il.is_(None)
    ):
        scaduta = False
        if iscrizione.tipo_richiesta == 'ricontatto':
            scaduta = bool(
                iscrizione.archiviata_il
                and iscrizione.archiviata_il <= limite_richieste
            )
        elif iscrizione.corso:
            scaduta = _data_iso_scaduta(iscrizione.corso.data, limite_corsi)
        elif iscrizione.percorso_accompagnamento:
            date_incontri = [
                incontro.data
                for incontro in iscrizione.percorso_accompagnamento.incontri
                if incontro.data
            ]
            scaduta = bool(date_incontri) and all(
                _data_iso_scaduta(data_incontro, limite_corsi)
                for data_incontro in date_incontri
            )
        elif iscrizione.archiviata_il:
            scaduta = iscrizione.archiviata_il <= limite_annuale
        if scaduta:
            _anonimizza_iscrizione(iscrizione, riferimento)
            conteggi['iscrizioni_corso'] += 1

    for richiesta in RichiestaAzienda.query.filter(
        RichiestaAzienda.dati_anonimizzati_il.is_(None),
        RichiestaAzienda.archiviata_il.is_not(None),
        RichiestaAzienda.archiviata_il <= limite_richieste,
    ):
        _anonimizza_richiesta_azienda(richiesta, riferimento)
        conteggi['richieste_azienda'] += 1

    limite_persone = riferimento - timedelta(days=GIORNI_CONSERVAZIONE_PRENOTAZIONI)
    for persona in PersonaCorso.query.filter(
        PersonaCorso.dati_anonimizzati_il.is_(None),
        PersonaCorso.aggiornato_il <= limite_persone,
    ):
        if _persona_ha_pratiche_identificabili(persona):
            continue
        persona.nome = ANONYMIZED_PERSON_PLACEHOLDER
        persona.telefono = None
        persona.email = None
        persona.codice_fiscale = None
        persona.nome_bambino = None
        persona.eta_bambino = None
        persona.note = None
        persona.dati_anonimizzati_il = riferimento
        conteggi['persone'] += 1

    for persona in Persona.query.filter(
        Persona.dati_anonimizzati_il.is_(None),
        Persona.aggiornato_il <= limite_persone,
    ):
        if _persona_v2_ha_pratiche_identificabili(persona):
            continue
        PatientContactReview.query.filter_by(patient_id=persona.id).delete(synchronize_session=False)
        RecapitoPersona.query.filter_by(persona_id=persona.id).delete(
            synchronize_session=False
        )
        RelazionePersona.query.filter(db.or_(
            RelazionePersona.persona_assistita_id == persona.id,
            RelazionePersona.persona_referente_id == persona.id,
        )).delete(synchronize_session=False)
        CalendarPatientDecision.query.filter_by(persona_id=persona.id).delete(
            synchronize_session=False
        )
        persona.nome = None
        persona.cognome = None
        persona.data_nascita = None
        persona.sesso_anagrafico = None
        persona.codice_fiscale = None
        persona.comune_nascita = None
        persona.provincia_nascita = None
        persona.stato_nascita = None
        persona.indirizzo_residenza = None
        persona.cap_residenza = None
        persona.comune_residenza = None
        persona.provincia_residenza = None
        persona.stato_residenza = None
        persona.legacy_nome_completo = None
        persona.stato = 'archiviata'
        persona.archiviato_il = riferimento
        persona.dati_anonimizzati_il = riferimento
        persona.anagrafica_da_verificare = False
        conteggi['persone_v2'] += 1

    db.session.commit()
    if any(conteggi.values()):
        registra_evento(
            'privacy',
            'successo',
            'Conservazione privacy applicata ai dati scaduti.',
            dettagli=dict(conteggi),
        )
    return dict(conteggi)


def genera_promemoria_richieste(adesso=None):
    """Trasforma le scadenze superate in attività visibili, senza sbloccare lo slot."""
    limite = adesso or local_now_naive()
    create = 0
    gruppi = [
        ('Appuntamento', Appuntamento.query.filter(Appuntamento.stato == 'In attesa', Appuntamento.scadenza_gestione <= limite, Appuntamento.archiviato_il.is_(None)).all()),
        ('CallSonno', CallSonno.query.filter(CallSonno.stato == 'In attesa', CallSonno.scadenza_gestione <= limite, CallSonno.archiviata_il.is_(None)).all()),
        ('IscrizioneCorso', IscrizioneCorso.query.filter(IscrizioneCorso.stato.in_(['Nuova', 'Contattato']), IscrizioneCorso.scadenza_gestione <= limite, IscrizioneCorso.archiviata_il.is_(None)).all()),
        ('RichiestaAzienda', RichiestaAzienda.query.filter(RichiestaAzienda.stato.notin_(['Confermata', 'Chiusa']), RichiestaAzienda.scadenza_gestione <= limite, RichiestaAzienda.archiviata_il.is_(None)).all()),
    ]
    for tipo, elementi in gruppi:
        for entita in elementi:
            esistente = AttivitaAdmin.query.filter_by(
                stato='Aperta',
                entita_tipo=tipo,
                entita_id=entita.id,
            ).first()
            if esistente:
                continue
            db.session.add(AttivitaAdmin(
                titolo=f'Richiesta scaduta · {_nome_entita_admin(tipo, entita)}',
                scadenza=limite,
                entita_tipo=tipo,
                entita_id=entita.id,
                note='Promemoria automatico: la pratica resta bloccante finché non viene gestita.',
            ))
            create += 1
    if create:
        db.session.commit()
    return create


def _entita_admin(tipo, entita_id):
    modelli = {
        'Appuntamento': Appuntamento,
        'CallSonno': CallSonno,
        'IscrizioneCorso': IscrizioneCorso,
        'Corso': Corso,
        'IncontroAccompagnamento': IncontroAccompagnamento,
        'BloccoAgenda': BloccoAgenda,
        'RichiestaAzienda': RichiestaAzienda,
    }
    modello = modelli.get(tipo)
    return db.session.get(modello, entita_id) if modello else None


def _nome_entita_admin(tipo, entita):
    if tipo in {'Appuntamento', 'CallSonno', 'IscrizioneCorso'}:
        return entita.nome
    if tipo == 'RichiestaAzienda':
        return f'{entita.organizzazione} · {entita.referente}'
    if tipo in {'Corso', 'BloccoAgenda'}:
        return entita.titolo
    if tipo == 'IncontroAccompagnamento':
        return f'Incontro {entita.numero}: {entita.tema}'
    return tipo


def _riferimento_registro_evento(evento):
    if not evento.entita_tipo or not evento.entita_id:
        return None
    entita = _entita_admin(evento.entita_tipo, evento.entita_id)
    if entita is None:
        return None
    nome = _nome_entita_admin(evento.entita_tipo, entita)
    if evento.entita_tipo == 'IscrizioneCorso' and entita.corso_titolo:
        return f'{nome} · {entita.corso_titolo}'
    return nome


def _modelli_sincronizzabili():
    return [
        ('Appuntamento', Appuntamento, lambda elemento: elemento.stato == 'Confermato' and elemento.archiviato_il is None, _corpo_evento_da_appuntamento),
        ('CallSonno', CallSonno, lambda elemento: elemento.stato in {'In attesa', 'Confermata'} and elemento.archiviata_il is None, _corpo_evento_da_call_sonno),
        ('Corso', Corso, lambda elemento: elemento.stato != 'Annullato' and elemento.archiviato_il is None, _corpo_evento_da_corso),
        ('IncontroAccompagnamento', IncontroAccompagnamento, lambda elemento: elemento.archiviato_il is None, _corpo_evento_da_incontro),
        ('BloccoAgenda', BloccoAgenda, lambda elemento: elemento.archiviato_il is None, _corpo_evento_da_blocco),
    ]


def _sincronizza_entita_calendar(tipo, entita):
    sincronizzatori = {
        'Appuntamento': crea_o_aggiorna_evento_calendario,
        'CallSonno': crea_o_aggiorna_evento_calendario_call_sonno,
        'Corso': crea_o_aggiorna_evento_calendario_corso,
        'IncontroAccompagnamento': crea_o_aggiorna_evento_calendario_incontro,
        'BloccoAgenda': crea_o_aggiorna_evento_calendario_blocco,
    }
    sincronizzatore = sincronizzatori.get(tipo)
    return sincronizzatore(entita) if sincronizzatore else False


def _chiudi_errori_calendar_risolti(tipo, entita_id):
    RegistroEvento.query.filter(
        RegistroEvento.categoria.in_(['google_calendar', 'riconciliazione_calendar']),
        RegistroEvento.esito.in_(['errore', 'avviso']),
        RegistroEvento.entita_tipo == tipo,
        RegistroEvento.entita_id == entita_id,
        RegistroEvento.risolto_il.is_(None),
    ).update({
        'risolto_il': utc_now(),
        'nota_risoluzione': 'Riallineamento automatico completato.',
    }, synchronize_session=False)
    db.session.commit()


def _recupera_evento_calendar_esistente(tipo, entita_id):
    """Ricollega un evento già creato se la risposta dell'insert era andata persa."""
    calendar_id = app.config.get('GOOGLE_CALENDAR_ID')
    servizio = _ottieni_servizio_calendario()
    if not calendar_id or servizio is None:
        raise RuntimeError('Google Calendar non disponibile durante il recupero evento.')
    risposta = _esegui_richiesta_calendario(
        servizio.events().list(
            calendarId=calendar_id,
            privateExtendedProperty=f'studioEntityId={entita_id}',
            showDeleted=False,
            maxResults=10,
        )
    )
    corrispondenze = []
    for evento in risposta.get('items', []):
        proprieta = ((evento.get('extendedProperties') or {}).get('private') or {})
        if (
            proprieta.get('studioEntity') == tipo
            and proprieta.get('studioEntityId') == str(entita_id)
            and evento.get('id')
        ):
            corrispondenze.append(evento['id'])
    if len(corrispondenze) > 1:
        raise RuntimeError('Più eventi Calendar risultano collegati alla stessa pratica.')
    return corrispondenze[0] if corrispondenze else None


def riallinea_calendar_automaticamente():
    """Riprova le sincronizzazioni fallite senza sovrascrivere anomalie esterne."""
    stati_da_riprovare = ('da_sincronizzare', 'errore', 'mancante')
    risultato = {'tentati': 0, 'riusciti': 0, 'falliti': 0, 'dettagli': []}

    for tipo, modello, deve_esistere, _ in _modelli_sincronizzabili():
        candidati = modello.query.filter(
            modello.sincronizzazione.in_(stati_da_riprovare)
        ).all()
        for entita in candidati:
            if not deve_esistere(entita):
                continue
            risultato['tentati'] += 1
            riuscito = False
            try:
                if not entita.google_event_id:
                    evento_esistente_id = _recupera_evento_calendar_esistente(
                        tipo,
                        entita.id,
                    )
                    if evento_esistente_id:
                        entita.google_event_id = evento_esistente_id
                        db.session.commit()
                riuscito = _sincronizza_entita_calendar(tipo, entita)
            except Exception as errore:
                db.session.rollback()
                registra_evento(
                    'google_calendar',
                    'errore',
                    'Errore imprevisto durante il riallineamento automatico Calendar.',
                    tipo,
                    entita.id,
                    {'errore': str(errore)},
                )
            if riuscito:
                risultato['riusciti'] += 1
                _chiudi_errori_calendar_risolti(tipo, entita.id)
            else:
                risultato['falliti'] += 1
            risultato['dettagli'].append({
                'tipo': tipo,
                'id': entita.id,
                'esito': 'riuscito' if riuscito else 'fallito',
            })

    if risultato['tentati']:
        invia_email_esito_riallineamento_calendar(risultato)
    return risultato


def _valore_evento_google(corpo, campo):
    valore = (corpo.get(campo) or {}).get('dateTime') or (corpo.get(campo) or {}).get('date')
    if not valore:
        return None
    if 'T' not in valore:
        return valore
    istante = _datetime_evento_google(valore, (corpo.get(campo) or {}).get('timeZone'))
    return istante.isoformat(timespec='minutes') if istante else None


def _differenze_evento(desiderato, remoto):
    differenze = {}
    confronti = {
        'titolo': (desiderato.get('summary') or '', remoto.get('summary') or ''),
        'inizio': (_valore_evento_google(desiderato, 'start'), _valore_evento_google(remoto, 'start')),
        'fine': (_valore_evento_google(desiderato, 'end'), _valore_evento_google(remoto, 'end')),
    }
    for campo, (locale, calendar) in confronti.items():
        if locale != calendar:
            differenze[campo] = {'sito': locale, 'calendar': calendar}
    return differenze


def _registra_anomalia_sync(tipo, entita_id, messaggio, dettagli=None):
    esistente = RegistroEvento.query.filter_by(
        categoria='riconciliazione_calendar',
        entita_tipo=tipo,
        entita_id=entita_id,
        risolto_il=None,
    ).first()
    if esistente:
        esistente.messaggio = messaggio
        esistente.dettagli = json.dumps(dettagli, ensure_ascii=False) if dettagli else None
        db.session.commit()
        return esistente
    evento = registra_evento(
        'riconciliazione_calendar',
        'errore',
        messaggio,
        tipo,
        entita_id,
        dettagli,
    )
    destinatario = app.config.get('MAIL_ADMIN_RECIPIENT')
    if evento and destinatario:
        msg = Message(
            subject=f'Errore critico Calendar · {tipo} #{entita_id}',
            recipients=[destinatario],
            body=(f'{messaggio}\n\nPratica: {tipo} #{entita_id}\n'
                  'Apri l’area admin, verifica il confronto e scegli se riscrivere Calendar.'),
        )
        try:
            _invia_email_tracciata(msg, tipo, entita_id)
        except Exception as errore:
            logger.error('>>> Notifica email errore critico non inviata (%s).', type(errore).__name__)
    return evento


def _chiudi_anomalie_sync(tipo, entita_id, nota='Riconciliazione successiva senza differenze.'):
    RegistroEvento.query.filter_by(
        categoria='riconciliazione_calendar',
        entita_tipo=tipo,
        entita_id=entita_id,
        risolto_il=None,
    ).update({
        'risolto_il': utc_now(),
        'nota_risoluzione': nota,
    })


def _segna_evento_eliminato_esternamente(tipo, entita):
    differenza = {'evento': {'sito': 'presente', 'calendar': 'eliminato'}}
    entita.sincronizzazione = 'eliminato_esternamente'
    if hasattr(entita, 'difformita_calendario'):
        entita.difformita_calendario = json.dumps(differenza, ensure_ascii=False)
    db.session.commit()
    _registra_anomalia_sync(
        tipo,
        entita.id,
        'Evento collegato eliminato da Google Calendar.',
        differenza,
    )


def riconcilia_calendario():
    """Confronta DB e Calendar senza applicare modifiche esterne al DB."""
    calendar_id = app.config.get('GOOGLE_CALENDAR_ID')
    servizio = _ottieni_servizio_calendario()
    risultato = {'controllati': 0, 'difformi': 0, 'mancanti': 0, 'errore': None}
    if not calendar_id or servizio is None:
        risultato['errore'] = 'Google Calendar non disponibile.'
        return risultato

    for tipo, modello, deve_esistere, corpo_builder in _modelli_sincronizzabili():
        for entita in modello.query.all():
            if not deve_esistere(entita):
                continue
            if not entita.google_event_id:
                entita.sincronizzazione = 'mancante'
                if hasattr(entita, 'difformita_calendario'):
                    entita.difformita_calendario = json.dumps({'evento': {'sito': 'richiesto', 'calendar': 'mancante'}}, ensure_ascii=False)
                db.session.commit()
                _registra_anomalia_sync(tipo, entita.id, 'Pratica attiva senza evento collegato su Google Calendar.')
                risultato['mancanti'] += 1
                continue
            risultato['controllati'] += 1
            try:
                remoto = _esegui_richiesta_calendario(
                    servizio.events().get(
                        calendarId=calendar_id,
                        eventId=entita.google_event_id,
                    ),
                    ignora_assenza_evento=True,
                )
            except HttpError as errore:
                status = getattr(getattr(errore, 'resp', None), 'status', None) or getattr(errore, 'status_code', None)
                if status in (404, 410):
                    _segna_evento_eliminato_esternamente(tipo, entita)
                    risultato['mancanti'] += 1
                    continue
                risultato['errore'] = f'Errore Calendar: {type(errore).__name__}'
                registra_evento('google_calendar', 'errore', 'Riconciliazione Calendar interrotta da un errore API.', tipo, entita.id, {'errore': str(errore)})
                return risultato
            except Exception as errore:
                risultato['errore'] = f'Errore Calendar: {type(errore).__name__}'
                registra_evento('google_calendar', 'errore', 'Riconciliazione Calendar interrotta.', tipo, entita.id, {'errore': str(errore)})
                return risultato

            if not isinstance(remoto, dict):
                risultato['errore'] = 'Errore Calendar: risposta non valida'
                registra_evento(
                    'google_calendar',
                    'errore',
                    'Riconciliazione Calendar interrotta da una risposta non valida.',
                    tipo,
                    entita.id,
                )
                return risultato
            if remoto.get('status') == 'cancelled':
                _segna_evento_eliminato_esternamente(tipo, entita)
                risultato['mancanti'] += 1
                continue

            differenze = _differenze_evento(corpo_builder(entita), remoto)
            if differenze:
                entita.sincronizzazione = 'difforme'
                if hasattr(entita, 'difformita_calendario'):
                    entita.difformita_calendario = json.dumps(differenze, ensure_ascii=False)
                db.session.commit()
                _registra_anomalia_sync(tipo, entita.id, 'Evento Calendar modificato esternamente: serve conferma.', differenze)
                risultato['difformi'] += 1
            else:
                entita.sincronizzazione = 'sincronizzato'
                if hasattr(entita, 'difformita_calendario'):
                    entita.difformita_calendario = None
                _chiudi_anomalie_sync(tipo, entita.id)
                db.session.commit()
    return risultato


def _riconciliazione_admin_se_necessaria(adesso_monotonic=None):
    """Esegue al massimo un controllo rapido per finestra di freschezza."""
    global _ultima_riconciliazione_admin
    if not _integrazione_calendar_abilitata():
        return None
    if not (
        app.config.get('GOOGLE_CALENDAR_ID')
        and app.config.get('GOOGLE_SERVICE_ACCOUNT_FILE')
    ):
        return None

    adesso = time.monotonic() if adesso_monotonic is None else adesso_monotonic
    freschezza = max(
        0,
        app.config.get('CALENDARIO_RICONCILIAZIONE_ADMIN_SECONDI', 180),
    )
    with _lock_riconciliazione_admin:
        if (
            _ultima_riconciliazione_admin
            and adesso < _ultima_riconciliazione_admin + freschezza
        ):
            return None
        try:
            return riconcilia_calendario()
        finally:
            _ultima_riconciliazione_admin = adesso


def _segna_riconciliazione_admin_fresca():
    global _ultima_riconciliazione_admin
    with _lock_riconciliazione_admin:
        _ultima_riconciliazione_admin = time.monotonic()


def _dettagli_anomalia_calendar(tipo, entita):
    if getattr(entita, 'difformita_calendario', None):
        try:
            return json.loads(entita.difformita_calendario)
        except json.JSONDecodeError:
            pass
    anomalia = RegistroEvento.query.filter_by(
        categoria='riconciliazione_calendar',
        entita_tipo=tipo,
        entita_id=entita.id,
        risolto_il=None,
    ).order_by(RegistroEvento.creato_il.desc()).first()
    return anomalia.dettagli_dict() if anomalia else {}


def _valore_conflitto_leggibile(valore):
    if not valore:
        return '—'
    if valore == 'eliminato':
        return 'EVENTO ELIMINATO'
    if isinstance(valore, str) and 'T' in valore:
        try:
            istante = datetime.fromisoformat(valore.replace('Z', '+00:00'))
            if istante.tzinfo:
                istante = istante.astimezone(FUSO_ORARIO)
            return istante.strftime('%d/%m/%Y %H:%M')
        except ValueError:
            pass
    return str(valore)


def _conflitti_calendar_prioritari():
    conflitti = []
    for tipo, modello, _, _ in _modelli_sincronizzabili():
        entita_conflitto = modello.query.filter(
            modello.sincronizzazione.in_(('difforme', 'eliminato_esternamente'))
        ).all()
        for entita in entita_conflitto:
            dettagli = _dettagli_anomalia_calendar(tipo, entita)
            righe = [
                {
                    'campo': campo,
                    'sito': _valore_conflitto_leggibile(valori.get('sito')),
                    'calendar': _valore_conflitto_leggibile(valori.get('calendar')),
                }
                for campo, valori in dettagli.items()
                if isinstance(valori, dict)
            ]
            campi = set(dettagli)
            conflitti.append({
                'tipo': tipo,
                'id': entita.id,
                'nome': _nome_entita_admin(tipo, entita),
                'prestazione': (
                    getattr(entita, 'servizio', None)
                    or ('Call gratuita sul sonno' if tipo == 'CallSonno' else tipo)
                ),
                'data': getattr(entita, 'data', ''),
                'stato': entita.sincronizzazione,
                'righe': righe,
                'puo_accettare_calendar': (
                    tipo in {'Appuntamento', 'CallSonno'}
                    and entita.sincronizzazione == 'difforme'
                    and bool(campi.intersection({'inizio', 'fine'}))
                ),
                'puo_annullare': (
                    tipo in {'Appuntamento', 'CallSonno'}
                    and entita.sincronizzazione == 'eliminato_esternamente'
                ),
            })
    return sorted(conflitti, key=lambda voce: (voce['data'], voce['tipo'], voce['id']))


def _eventi_calendar_esterni(data_inizio, data_fine):
    """Mostra titolo e orario degli eventi non creati dal sito, senza importarli."""
    calendar_id = app.config.get('GOOGLE_CALENDAR_ID')
    servizio = _ottieni_servizio_calendario()
    if not calendar_id or servizio is None:
        return []
    collegati = _site_calendar_event_ids()
    inizio = datetime.combine(data_inizio, datetime.min.time(), tzinfo=FUSO_ORARIO)
    fine = datetime.combine(data_fine + timedelta(days=1), datetime.min.time(), tzinfo=FUSO_ORARIO)
    try:
        risposta = _esegui_richiesta_calendario(
            servizio.events().list(
                calendarId=calendar_id,
                timeMin=inizio.isoformat(),
                timeMax=fine.isoformat(),
                singleEvents=True,
                showDeleted=False,
                orderBy='startTime',
                maxResults=2500,
            )
        )
    except Exception:
        logger.warning('>>> Agenda esterna non disponibile.', exc_info=True)
        return []
    eventi = []
    for evento in risposta.get('items', []):
        if evento.get('id') in collegati or evento.get('status') == 'cancelled':
            continue
        intervallo = _intervallo_da_evento_google(evento)
        if not intervallo:
            continue
        eventi.append({
            'tipo': 'Esterno',
            'id': evento.get('id'),
            'titolo': evento.get('summary') or 'Impegno esterno',
            'inizio': intervallo[0],
            'fine': intervallo[1],
            'stato': 'Calendar / Arzamed',
            'sincronizzazione': 'esterno',
            'url': None,
            'dettagli': [],
            'note': evento.get('description'),
            'ha_email': False,
            'spostabile_calendar': bool(
                (evento.get('start') or {}).get('dateTime')
                and (evento.get('end') or {}).get('dateTime')
            ),
        })
    return eventi


class CalendarReadUnavailable(RuntimeError):
    """Raised when an admin Calendar read cannot return a reliable result."""


CALENDAR_ADMIN_PAGE_SIZE = 20


def _site_calendar_event_ids():
    return {
        entity.google_event_id
        for _, model, _, _ in _modelli_sincronizzabili()
        for entity in model.query.filter(model.google_event_id.isnot(None)).all()
        if entity.google_event_id
    }


def _calendar_event_is_site_owned(event_data, linked_event_ids=None):
    event_id = event_data.get('id')
    if event_id and event_id in (linked_event_ids or set()):
        return True
    private_properties = (
        (event_data.get('extendedProperties') or {}).get('private') or {}
    )
    return bool(
        private_properties.get('studioSource') == 'sito-admin'
        or (
            private_properties.get('studioEntity')
            and private_properties.get('studioEntityId')
        )
    )


def _calendar_read_service():
    calendar_id = app.config.get('GOOGLE_CALENDAR_ID')
    if not calendar_id:
        raise CalendarReadUnavailable('calendar_not_configured')
    service = _ottieni_servizio_calendario()
    if service is None:
        raise CalendarReadUnavailable('calendar_service_unavailable')
    return calendar_id, service


def _calendar_list_all_events(query, *, time_max=None):
    """Read every matching Calendar page and report an interrupted partial read."""
    calendar_id, service = _calendar_read_service()
    params = {
        'calendarId': calendar_id,
        'q': query,
        'singleEvents': True,
        'showDeleted': False,
        'orderBy': 'startTime',
        'maxResults': 2500,
    }
    if time_max is not None:
        params['timeMax'] = time_max.isoformat()

    events = []
    page_token = None
    partial = False
    while True:
        request_params = dict(params)
        if page_token:
            request_params['pageToken'] = page_token
        try:
            response = _esegui_richiesta_calendario(
                service.events().list(**request_params)
            )
        except Exception:
            if events:
                partial = True
                break
            raise CalendarReadUnavailable('calendar_request_failed')
        if not isinstance(response, dict):
            if events:
                partial = True
                break
            raise CalendarReadUnavailable('calendar_invalid_response')
        events.extend(
            event_data
            for event_data in response.get('items', [])
            if isinstance(event_data, dict)
            and event_data.get('status') != 'cancelled'
        )
        page_token = response.get('nextPageToken')
        if not page_token:
            break
    return events, partial


def _calendar_get_event(event_id, *, service=None, calendar_id=None):
    if not event_id or len(event_id) > 255:
        raise CalendarReadUnavailable('calendar_invalid_event_id')
    if service is None or calendar_id is None:
        calendar_id, service = _calendar_read_service()
    try:
        event_data = _esegui_richiesta_calendario(
            service.events().get(calendarId=calendar_id, eventId=event_id)
        )
    except Exception:
        raise CalendarReadUnavailable('calendar_event_unavailable')
    if not isinstance(event_data, dict) or event_data.get('status') == 'cancelled':
        raise CalendarReadUnavailable('calendar_event_unavailable')
    return event_data


def _normalize_calendar_match_text(value):
    return re.sub(
        r'\s+',
        ' ',
        re.sub(r'[_\W]+', ' ', (value or '').casefold(), flags=re.UNICODE),
    ).strip()


def _calendar_event_matches_patient(event_data, patient):
    first_name = _normalize_calendar_match_text(patient.nome)
    last_name = _normalize_calendar_match_text(patient.cognome)
    summary = _normalize_calendar_match_text(event_data.get('summary'))
    if not first_name or not last_name or not summary:
        return False
    padded_summary = f' {summary} '
    return any(
        f' {phrase} ' in padded_summary
        for phrase in (
            f'{first_name} {last_name}',
            f'{last_name} {first_name}',
        )
    )


def _calendar_event_admin_view(event_data):
    interval = _intervallo_da_evento_google(event_data)
    if not interval:
        return None
    starts_at, ends_at, _ = interval
    is_timed = bool((event_data.get('start') or {}).get('dateTime'))
    return {
        'id': event_data.get('id') or '',
        'title': event_data.get('summary') or 'Impegno esterno',
        'date': starts_at.date().isoformat(),
        'date_label': starts_at.strftime('%d/%m/%Y'),
        'time_label': starts_at.strftime('%H:%M') if is_timed else 'Giornata intera',
        'end_time_label': ends_at.strftime('%H:%M') if is_timed else '',
        'sort_key': starts_at,
        'agenda_url': (
            url_for(
                'admin',
                data=starts_at.date().isoformat(),
                vista='settimana',
            )
            + '#admin-agenda'
        ),
    }


def _paginate_admin_items(items, requested_page):
    total = len(items)
    pages = max(1, (total + CALENDAR_ADMIN_PAGE_SIZE - 1) // CALENDAR_ADMIN_PAGE_SIZE)
    page = min(max(1, requested_page), pages)
    start = (page - 1) * CALENDAR_ADMIN_PAGE_SIZE
    return items[start:start + CALENDAR_ADMIN_PAGE_SIZE], page, pages, total


def _queue_orphan_site_calendar_events(events, linked_event_ids):
    """Create one generic operational task for each unlinked site-owned event."""
    created = 0
    for event_data in events:
        event_id = event_data.get('id')
        if (
            not event_id
            or event_id in linked_event_ids
            or not _calendar_event_is_site_owned(event_data)
        ):
            continue
        note = f'ID evento Calendar: {event_id}'
        existing = AttivitaAdmin.query.filter_by(
            titolo='Verificare evento Calendar creato dal sito',
            stato='Aperta',
            note=note,
        ).first()
        if existing:
            continue
        db.session.add(AttivitaAdmin(
            titolo='Verificare evento Calendar creato dal sito',
            stato='Aperta',
            scadenza=local_now_naive(),
            note=note,
        ))
        db.session.add(RegistroEvento(
            categoria='google_calendar',
            esito='avviso',
            messaggio='Evento creato dal sito privo di un collegamento locale.',
            dettagli=json.dumps({'google_event_id': event_id}),
        ))
        created += 1
    if created:
        db.session.commit()
    return created


def _record_calendar_read_status(context, issue=None, patient_id=None):
    messages = {
        'global_search': 'Ricerca amministrativa Calendar non disponibile.',
        'patient_history': 'Storico Calendar paziente non disponibile.',
    }
    message = messages[context]
    entity_type = 'Persona' if patient_id is not None else None
    open_events = RegistroEvento.query.filter_by(
        categoria='google_calendar',
        messaggio=message,
        entita_tipo=entity_type,
        entita_id=patient_id,
        risolto_il=None,
    )
    if issue:
        if open_events.first() is None:
            db.session.add(RegistroEvento(
                categoria='google_calendar',
                esito='avviso',
                messaggio=message,
                entita_tipo=entity_type,
                entita_id=patient_id,
                dettagli=json.dumps({'issue': issue}),
            ))
            db.session.commit()
        return
    resolved = open_events.update(
        {
            'risolto_il': utc_now(),
            'nota_risoluzione': 'Lettura Calendar completata al tentativo successivo.',
        },
        synchronize_session=False,
    )
    if resolved:
        db.session.commit()


def _calendar_global_search(query, requested_page):
    state = {
        'items': [],
        'page': 1,
        'pages': 1,
        'total': 0,
        'unavailable': False,
        'partial': False,
    }
    if not query:
        return state
    try:
        events, partial = _calendar_list_all_events(query)
    except CalendarReadUnavailable:
        logger.warning('>>> Ricerca amministrativa Calendar non disponibile.', exc_info=True)
        _record_calendar_read_status('global_search', issue='unavailable')
        state['unavailable'] = True
        return state

    site_event_ids = _site_calendar_event_ids()
    _queue_orphan_site_calendar_events(events, site_event_ids)
    decisions = {
        decision.google_event_id: decision
        for decision in CalendarPatientDecision.query.filter_by(decision='linked').all()
    }
    items = []
    for event_data in events:
        if _calendar_event_is_site_owned(event_data, site_event_ids):
            continue
        item = _calendar_event_admin_view(event_data)
        if not item:
            continue
        decision = decisions.get(item['id'])
        if decision:
            item['patient_url'] = (
                url_for('dettaglio_paziente_admin', id=decision.persona_id)
                + '?calendar=1#patient-activity'
            )
        else:
            item['patient_url'] = None
        items.append(item)
    items.sort(key=lambda item: item['sort_key'], reverse=True)
    page_items, page, pages, total = _paginate_admin_items(items, requested_page)
    state.update({
        'items': page_items,
        'page': page,
        'pages': pages,
        'total': total,
        'partial': partial,
    })
    _record_calendar_read_status(
        'global_search',
        issue='partial' if partial else None,
    )
    return state


def _calendar_patient_history(patient, requested_page):
    state = {
        'linked': [],
        'candidates': [],
        'page': 1,
        'pages': 1,
        'candidate_total': 0,
        'unavailable': False,
        'partial': False,
    }
    decisions = CalendarPatientDecision.query.filter_by(persona_id=patient.id).all()
    linked_decisions = {
        decision.google_event_id: decision
        for decision in decisions
        if decision.decision == 'linked'
    }
    rejected_event_ids = {
        decision.google_event_id
        for decision in decisions
        if decision.decision == 'rejected'
    }
    try:
        events, partial = _calendar_list_all_events(
            patient.cognome or patient.nome_completo,
            time_max=local_now(),
        )
        calendar_id, service = _calendar_read_service()
    except CalendarReadUnavailable:
        logger.warning('>>> Storico Calendar del paziente non disponibile.', exc_info=True)
        _record_calendar_read_status(
            'patient_history',
            issue='unavailable',
            patient_id=patient.id,
        )
        state['unavailable'] = True
        return state

    event_by_id = {
        event_data.get('id'): event_data
        for event_data in events
        if event_data.get('id')
    }
    for event_id in linked_decisions:
        if event_id in event_by_id:
            continue
        try:
            event_by_id[event_id] = _calendar_get_event(
                event_id,
                service=service,
                calendar_id=calendar_id,
            )
        except CalendarReadUnavailable:
            partial = True

    site_event_ids = _site_calendar_event_ids()
    _queue_orphan_site_calendar_events(events, site_event_ids)
    linked_globally = {
        decision.google_event_id: decision.persona_id
        for decision in CalendarPatientDecision.query.filter_by(decision='linked').all()
    }

    linked_items = []
    for event_id, decision in linked_decisions.items():
        item = _calendar_event_admin_view(event_by_id[event_id]) if event_id in event_by_id else None
        if item is None:
            item = {
                'id': event_id,
                'title': 'Evento non più disponibile su Calendar',
                'date': '',
                'date_label': 'Data non disponibile',
                'time_label': '',
                'end_time_label': '',
                'sort_key': datetime.min.replace(tzinfo=timezone.utc),
                'agenda_url': None,
            }
        item['decided_at'] = decision.decided_at
        linked_items.append(item)
    linked_items.sort(key=lambda item: item['sort_key'], reverse=True)

    candidate_items = []
    for event_data in events:
        event_id = event_data.get('id')
        if (
            not event_id
            or event_id in rejected_event_ids
            or event_id in linked_globally
            or _calendar_event_is_site_owned(event_data, site_event_ids)
            or not _calendar_event_matches_patient(event_data, patient)
        ):
            continue
        item = _calendar_event_admin_view(event_data)
        if item:
            candidate_items.append(item)
    candidate_items.sort(key=lambda item: item['sort_key'], reverse=True)
    page_items, page, pages, total = _paginate_admin_items(
        candidate_items,
        requested_page,
    )
    state.update({
        'linked': linked_items,
        'candidates': page_items,
        'page': page,
        'pages': pages,
        'candidate_total': total,
        'partial': partial,
    })
    _record_calendar_read_status(
        'patient_history',
        issue='partial' if partial else None,
        patient_id=patient.id,
    )
    return state


def _agenda_operativa(data_inizio, data_fine):
    limite_inizio = data_inizio.isoformat()
    limite_fine = data_fine.isoformat()
    eventi = []

    def aggiungi(
        tipo,
        entita,
        titolo,
        data_str,
        ora,
        durata,
        stato,
        sync,
        endpoint=None,
        dettagli=None,
        note=None,
        anchor=None,
    ):
        if not ora:
            ora = '09:00'
        inizio, fine = _intervallo_locale(data_str, ora, durata)
        eventi.append({
            'tipo': tipo,
            'id': entita.id,
            'titolo': titolo,
            'inizio': inizio,
            'fine': fine,
            'stato': stato,
            'sincronizzazione': sync,
            'url': (
                url_for(endpoint, tipo=tipo, entita_id=entita.id, _anchor=anchor)
                if endpoint
                else None
            ),
            'dettagli': [
                (etichetta, valore)
                for etichetta, valore in (dettagli or [])
                if valore not in (None, '')
            ],
            'note': note,
            'ha_email': bool(getattr(entita, 'email', None)),
            'edit_nome': getattr(entita, 'nome', None),
            'edit_servizio': getattr(entita, 'servizio', None),
        })

    for elemento in Appuntamento.query.filter(Appuntamento.data.between(limite_inizio, limite_fine), Appuntamento.stato != 'Annullato', Appuntamento.archiviato_il.is_(None)).all():
        aggiungi(
            'Appuntamento', elemento, f'{elemento.nome} · {elemento.servizio}',
            elemento.data, elemento.ora, elemento.duration_minutes or 30,
            elemento.stato, elemento.sincronizzazione, 'dettaglio_admin',
            dettagli=[
                ('Prestazione', elemento.servizio),
                ('Persona', elemento.nome),
                ('Telefono', elemento.telefono),
                ('Email', elemento.email),
            ],
            note=elemento.note,
        )
    for elemento in CallSonno.query.filter(CallSonno.data.between(limite_inizio, limite_fine), CallSonno.stato != 'Annullata', CallSonno.archiviata_il.is_(None)).all():
        aggiungi(
            'CallSonno', elemento, f'{elemento.nome} · call sonno',
            elemento.data, elemento.ora, BLOCCO_CALL_SONNO_MINUTI,
            elemento.stato, elemento.sincronizzazione, 'dettaglio_admin',
            dettagli=[
                ('Prestazione', 'Call sonno'),
                ('Persona', elemento.nome),
                ('Età bambino', f'{elemento.eta_bambino_mesi} mesi'),
                ('Difficoltà', elemento.difficolta_principale),
                ('Da quanto', elemento.durata_difficolta),
                ('Obiettivo', elemento.obiettivo_call),
                ('Formula', elemento.formula_scelta),
                ('Ruolo', elemento.ruolo_richiedente),
                ('Telefono', elemento.telefono),
                ('Email', elemento.email),
            ],
            note=elemento.difficolta_altro,
        )
    for elemento in Corso.query.filter(Corso.data.between(limite_inizio, limite_fine), Corso.stato != 'Annullato', Corso.archiviato_il.is_(None)).all():
        aggiungi(
            'Corso', elemento, elemento.titolo, elemento.data, elemento.ora,
            int((elemento.durata_ore or 2) * 60), elemento.stato,
            elemento.sincronizzazione, 'dettaglio_admin',
            dettagli=[
                ('Tipologia', CORSI_ADMIN_TIPI.get(elemento.tipo, {}).get('label', elemento.tipo)),
                ('Luogo', elemento.luogo),
                ('Capienza', f'{elemento.capienza_massima} persone' if elemento.capienza_massima else None),
            ],
            note=elemento.descrizione,
            anchor='partecipanti-corso',
        )
    for elemento in IncontroAccompagnamento.query.filter(IncontroAccompagnamento.data.between(limite_inizio, limite_fine), IncontroAccompagnamento.archiviato_il.is_(None)).all():
        aggiungi(
            'IncontroAccompagnamento', elemento,
            f'{elemento.percorso.titolo} · {elemento.tema}', elemento.data,
            elemento.ora, elemento.duration_minutes, 'Programmato', elemento.sincronizzazione,
            'dettaglio_admin',
            dettagli=[
                ('Percorso', elemento.percorso.titolo),
                ('Tema', elemento.tema),
                ('Professionista', elemento.professionista),
                ('Luogo', elemento.luogo),
            ],
            note=elemento.note,
        )
    for elemento in BloccoAgenda.query.filter(BloccoAgenda.data.between(limite_inizio, limite_fine), BloccoAgenda.archiviato_il.is_(None)).all():
        aggiungi(
            'BloccoAgenda', elemento, elemento.titolo, elemento.data,
            elemento.ora, elemento.durata_minuti, 'Blocco',
            elemento.sincronizzazione, 'dettaglio_admin',
            note=elemento.note,
        )
    eventi.extend(_eventi_calendar_esterni(data_inizio, data_fine))
    return sorted(eventi, key=lambda elemento: elemento['inizio'])


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(Admin, int(user_id))


def _intervallo_locale(data_str, ora, durata_minuti):
    giorno = datetime.strptime(data_str, '%Y-%m-%d').date()
    ore, minuti = map(int, ora.split(':'))
    inizio = datetime.combine(giorno, datetime.min.time(), tzinfo=FUSO_ORARIO).replace(
        hour=ore,
        minute=minuti,
    )
    return inizio, inizio + timedelta(minutes=durata_minuti)


def _intervalli_si_sovrappongono(primo, secondo):
    return primo[0] < secondo[1] and secondo[0] < primo[1]


def _giorno_lavorativo_call(giorno):
    return giorno.weekday() < 6 and not is_festivo(giorno)


def prima_data_call_disponibile(da_giorno=None):
    candidato = (da_giorno or local_today()) + timedelta(days=1)
    while not _giorno_lavorativo_call(candidato):
        candidato += timedelta(days=1)
    return candidato


def orario_call_prenotabile(data_str, ora):
    try:
        giorno = datetime.strptime(data_str, '%Y-%m-%d').date()
    except ValueError:
        return False
    return (
        ora in ORARI_CALL_SONNO
        and _giorno_lavorativo_call(giorno)
        and giorno >= prima_data_call_disponibile()
    )


BOOKING_LOCK_NAMESPACE = 1_938_202_612
BOOKING_LOCK_BUCKET_SECONDS = 1_800


def lock_booking_interval(data_str, ora, durata_minuti):
    """Serializes overlapping booking writes for PostgreSQL transactions."""
    if db.session.get_bind().dialect.name != 'postgresql':
        return

    start, end = _intervallo_locale(data_str, ora, durata_minuti)
    start_bucket = int(start.astimezone(timezone.utc).timestamp() // BOOKING_LOCK_BUCKET_SECONDS)
    last_bucket = int((end.astimezone(timezone.utc).timestamp() - 1) // BOOKING_LOCK_BUCKET_SECONDS)

    for bucket in range(start_bucket, last_bucket + 1):
        db.session.execute(
            sql_text('SELECT pg_advisory_xact_lock(:namespace, :bucket)'),
            {'namespace': BOOKING_LOCK_NAMESPACE, 'bucket': bucket},
        )


def slot_occupato_db(
    data_str,
    ora,
    durata_minuti,
    ignore_call_id=None,
    ignore_appuntamento_id=None,
    lock=False,
):
    """Controlla sovrapposizioni con prestazioni, call e corsi salvati."""
    try:
        intervallo_richiesto = _intervallo_locale(data_str, ora, durata_minuti)
    except (ValueError, TypeError):
        return True

    if lock:
        lock_booking_interval(data_str, ora, durata_minuti)

    appuntamenti_query = Appuntamento.query.filter(
        Appuntamento.data == data_str,
        Appuntamento.stato != 'Annullato',
        Appuntamento.archiviato_il.is_(None),
    )
    if ignore_appuntamento_id is not None:
        appuntamenti_query = appuntamenti_query.filter(Appuntamento.id != ignore_appuntamento_id)
    for appuntamento in appuntamenti_query.all():
        if _intervalli_si_sovrappongono(
            intervallo_richiesto,
            _intervallo_locale(
                appuntamento.data,
                appuntamento.ora,
                appuntamento.duration_minutes or DURATA_SLOT_MINUTI,
            ),
        ):
            return True

    call_query = CallSonno.query.filter(
        CallSonno.data == data_str,
        CallSonno.stato != 'Annullata',
        CallSonno.archiviata_il.is_(None),
    )
    if ignore_call_id is not None:
        call_query = call_query.filter(CallSonno.id != ignore_call_id)
    for call in call_query.all():
        if _intervalli_si_sovrappongono(
            intervallo_richiesto,
            _intervallo_locale(call.data, call.ora, BLOCCO_CALL_SONNO_MINUTI),
        ):
            return True

    corsi = Corso.query.filter(Corso.data == data_str, Corso.stato != 'Annullato').all()
    for corso in corsi:
        if not corso.ora:
            return True
        durata = int((corso.durata_ore or DURATA_CORSO_DEFAULT_ORE) * 60)
        if _intervalli_si_sovrappongono(
            intervallo_richiesto,
            _intervallo_locale(corso.data, corso.ora, durata),
        ):
            return True

    meetings = IncontroAccompagnamento.query.filter_by(data=data_str, archiviato_il=None).all()
    for meeting in meetings:
        interval = _intervallo_locale(meeting.data, meeting.ora or '09:00', meeting.duration_minutes)
        if _intervalli_si_sovrappongono(intervallo_richiesto, interval):
            return True

    blocchi = BloccoAgenda.query.filter(
        BloccoAgenda.data == data_str,
        BloccoAgenda.archiviato_il.is_(None),
    ).all()
    for blocco in blocchi:
        if _intervalli_si_sovrappongono(
            intervallo_richiesto,
            _intervallo_locale(blocco.data, blocco.ora, blocco.durata_minuti),
        ):
            return True
    return False


# ─── INIZIALIZZAZIONE DATABASE ───
# Questo blocco viene eseguito sia con flask run che con python3 app.py

def crea_amministratore_iniziale(username, password):
    """Crea il primo amministratore senza incorporare credenziali nel codice."""
    username = (username or '').strip()
    password = password or ''

    if Admin.query.first():
        raise ValueError('Esiste già un amministratore.')
    if not 3 <= len(username) <= 100:
        raise ValueError('Il nome utente deve contenere da 3 a 100 caratteri.')
    if len(password) < 16:
        raise ValueError('La password deve contenere almeno 16 caratteri.')

    admin_utente = Admin(
        username=username,
        password=generate_password_hash(password),
    )
    db.session.add(admin_utente)
    db.session.commit()
    logger.info('>>> Amministratore iniziale creato in modo sicuro.')
    return admin_utente


def valida_configurazione_staging():
    """Blocca uno staging privo della protezione HTTP obbligatoria."""
    if app.config.get('APP_ENV') == 'staging':
        staging_username = app.config.get('STAGING_AUTH_USERNAME')
        staging_password = app.config.get('STAGING_AUTH_PASSWORD')
        if not staging_username or not staging_password:
            raise RuntimeError(
                'Lo staging richiede STAGING_AUTH_USERNAME e STAGING_AUTH_PASSWORD.'
            )
        if len(staging_password) < 16:
            raise RuntimeError('La password dello staging deve contenere almeno 16 caratteri.')


def public_url(path=None):
    """Costruisce un URL assoluto senza ereditare per forza l'host richiesto."""
    base_url = (app.config.get('PUBLIC_BASE_URL') or request.url_root).rstrip('/')
    if path is None:
        path = request.path
    if not path.startswith('/'):
        path = f'/{path}'
    return f'{base_url}{path}'


def _campi_email_mancanti():
    campi_obbligatori = {
        'MAIL_SERVER': app.config.get('MAIL_SERVER'),
        'MAIL_USERNAME': app.config.get('MAIL_USERNAME'),
        'MAIL_PASSWORD': app.config.get('MAIL_PASSWORD'),
        'MAIL_DEFAULT_SENDER': app.config.get('MAIL_DEFAULT_SENDER'),
        'MAIL_ADMIN_RECIPIENT': app.config.get('MAIL_ADMIN_RECIPIENT'),
    }
    return [nome for nome, valore in campi_obbligatori.items() if not valore]


def _campi_calendar_mancanti():
    campi_obbligatori = {
        'GOOGLE_SERVICE_ACCOUNT_FILE': app.config.get('GOOGLE_SERVICE_ACCOUNT_FILE'),
        'GOOGLE_CALENDAR_ID': app.config.get('GOOGLE_CALENDAR_ID'),
    }
    return [nome for nome, valore in campi_obbligatori.items() if not valore]


def _valida_email_reale():
    if app.config.get('APP_ENV') == 'staging':
        recipient_override = app.config.get('MAIL_RECIPIENT_OVERRIDE')
        if (not isinstance(recipient_override, str)
                or recipient_override.strip().casefold() != 'conti_gabriele_94@hotmail.it'):
            raise RuntimeError(
                'MAIL_RECIPIENT_OVERRIDE deve essere la casella di prova autorizzata.'
            )
    mancanti = _campi_email_mancanti()
    if mancanti:
        raise RuntimeError(f'Configurazione integrazioni incompleta: {", ".join(mancanti)}.')
    if app.config.get('MAIL_SERVER') != 'smtp.mail.ovh.net':
        raise RuntimeError('MAIL_SERVER deve essere smtp.mail.ovh.net.')
    if app.config.get('MAIL_PORT') != 587:
        raise RuntimeError('MAIL_PORT deve essere 587.')
    if not app.config.get('MAIL_USE_TLS') or app.config.get('MAIL_USE_SSL'):
        raise RuntimeError('SMTP Zimbra richiede MAIL_USE_TLS=true e MAIL_USE_SSL=false.')
    if app.config.get('MAIL_USERNAME') != 'info@scstudioinfermieristico.it':
        raise RuntimeError('MAIL_USERNAME deve usare la casella Zimbra approvata.')
    mittente = app.config.get('MAIL_DEFAULT_SENDER')
    indirizzo_mittente = (
        mittente[1]
        if isinstance(mittente, (tuple, list)) and len(mittente) == 2
        else str(mittente)
    )
    if 'info@scstudioinfermieristico.it' not in indirizzo_mittente:
        raise RuntimeError('MAIL_DEFAULT_SENDER deve usare la casella Zimbra approvata.')


def _valida_calendar_reale():
    mancanti = _campi_calendar_mancanti()
    if mancanti:
        raise RuntimeError(f'Configurazione integrazioni incompleta: {", ".join(mancanti)}.')
    if not os.path.isfile(app.config['GOOGLE_SERVICE_ACCOUNT_FILE']):
        raise RuntimeError('File segreto Google Calendar non disponibile.')


def _valida_integrazioni_reali():
    _valida_email_reale()
    _valida_calendar_reale()


def valida_configurazione_runtime():
    """Rifiuta configurazioni insicure prima di staging o produzione."""
    if app.config.get('PUBLIC_SITE_MODE') not in {'full', 'showcase'}:
        raise RuntimeError('PUBLIC_SITE_MODE deve essere full o showcase.')
    ambiente = app.config.get('APP_ENV')
    if ambiente not in {'staging', 'production'}:
        return

    valida_configurazione_staging()
    if config_name != 'production':
        raise RuntimeError('Staging e produzione richiedono FLASK_ENV=production.')
    if app.config.get('SECRET_KEY_IS_EPHEMERAL') or len(app.config.get('SECRET_KEY', '')) < 32:
        raise RuntimeError('Configurare una SECRET_KEY stabile di almeno 32 caratteri.')
    database_url = app.config.get('SQLALCHEMY_DATABASE_URI', '')
    if not app.config.get('DATABASE_URL_IS_EXPLICIT') or not database_url.startswith('postgresql+psycopg://'):
        raise RuntimeError('Staging e produzione richiedono DATABASE_URL PostgreSQL esplicita.')
    if app.config.get('MAIL_USE_TLS') and app.config.get('MAIL_USE_SSL'):
        raise RuntimeError('MAIL_USE_TLS e MAIL_USE_SSL non possono essere entrambe attive.')

    valori_segreti = [
        app.config.get('SECRET_KEY'),
        app.config.get('ADMIN_BOOTSTRAP_PASSWORD'),
        app.config.get('STAGING_AUTH_PASSWORD'),
    ]
    valori_presenti = [valore for valore in valori_segreti if valore]
    if len(valori_presenti) != len(set(valori_presenti)):
        raise RuntimeError('Usare segreti distinti per sessione, amministratore e staging.')

    if ambiente == 'staging':
        integrazioni_reali = app.config.get('STAGING_LIVE_INTEGRATIONS')
        email_reali = integrazioni_reali or app.config.get('STAGING_LIVE_EMAILS')
        if not email_reali and not app.config.get('MAIL_SUPPRESS_SEND'):
            raise RuntimeError(
                'Lo staging gratuito richiede MAIL_SUPPRESS_SEND=true; '
                'per inviare email di prova impostare STAGING_LIVE_EMAILS=true.'
            )
        if email_reali:
            if app.config.get('MAIL_SUPPRESS_SEND'):
                raise RuntimeError(
                    'Lo staging con email reali richiede MAIL_SUPPRESS_SEND=false.'
                )
            if integrazioni_reali:
                _valida_integrazioni_reali()
            else:
                _valida_email_reale()
        return

    if app.config.get('MAIL_SUPPRESS_SEND'):
        raise RuntimeError('La produzione richiede MAIL_SUPPRESS_SEND=false.')
    _valida_integrazioni_reali()
    public_base_url = app.config.get('PUBLIC_BASE_URL')
    if not public_base_url:
        raise RuntimeError('La produzione richiede PUBLIC_BASE_URL esplicita.')
    parsed_public_url = urlsplit(public_base_url)
    if (
        parsed_public_url.scheme != 'https'
        or not parsed_public_url.netloc
        or parsed_public_url.path not in {'', '/'}
        or parsed_public_url.query
        or parsed_public_url.fragment
    ):
        raise RuntimeError('PUBLIC_BASE_URL deve essere un’origine HTTPS senza percorso.')


def inizializza_amministratore():
    """Verifica o crea il primo admin dopo l'applicazione delle migrazioni."""
    admin_esistente = Admin.query.first()
    ambiente_produzione = app.config.get('ENV') == 'production' or config_name == 'production'
    if admin_esistente:
        credenziale_legacy = (
            admin_esistente.username == 'admin'
            and check_password_hash(admin_esistente.password, 'cambiami123')
        )
        if credenziale_legacy and ambiente_produzione:
            raise RuntimeError(
                'Credenziale amministratore legacy rilevata: cambiarla prima della produzione.'
            )
        if credenziale_legacy:
            logger.warning(
                '>>> Credenziale amministratore legacy rilevata. Sostituirla prima del deploy.'
            )
        logger.info('>>> Database OK — Admin esistente')
        return

    username = app.config.get('ADMIN_BOOTSTRAP_USERNAME')
    password = app.config.get('ADMIN_BOOTSTRAP_PASSWORD')
    if bool(username) != bool(password):
        raise RuntimeError(
            'Configurare insieme ADMIN_BOOTSTRAP_USERNAME e ADMIN_BOOTSTRAP_PASSWORD.'
        )
    if username and password:
        crea_amministratore_iniziale(username, password)
        return
    if ambiente_produzione:
        raise RuntimeError(
            'Database senza amministratore: configurare le credenziali di bootstrap sicure.'
        )

    logger.warning(
        '>>> Database senza amministratore. Eseguire `flask --app app create-admin` '
        'oppure configurare credenziali di bootstrap esplicite.'
    )


def inizializza_database():
    """Helper per test e database locali nuovi; la produzione usa Alembic."""
    db.create_all()
    valida_configurazione_runtime()
    inizializza_amministratore()


@app.cli.command('create-admin')
@click.option('--username', prompt='Nome utente amministratore')
@click.password_option(
    '--password',
    prompt='Password amministratore',
    confirmation_prompt=True,
)
def create_admin_command(username, password):
    """Crea in modo interattivo il primo amministratore locale."""
    try:
        crea_amministratore_iniziale(username, password)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc
    click.echo('Amministratore creato.')


@app.cli.command('bootstrap-admin')
def bootstrap_admin_command():
    """Verifica o crea il primo amministratore da segreti d'ambiente."""
    try:
        valida_configurazione_runtime()
        inizializza_amministratore()
    except (RuntimeError, ValueError) as exc:
        raise click.ClickException(str(exc)) from exc
    click.echo('Bootstrap amministratore verificato.')


@app.cli.command('validate-config')
def validate_config_command():
    """Verifica la configurazione senza mostrare i valori sensibili."""
    try:
        valida_configurazione_runtime()
    except RuntimeError as exc:
        raise click.ClickException(str(exc)) from exc
    click.echo(f'Configurazione {app.config.get("APP_ENV")} valida.')


def _patient_backfill_models():
    return BackfillModels(
        PersonaCorso=PersonaCorso,
        Persona=Persona,
        RecapitoPersona=RecapitoPersona,
        RelazionePersona=RelazionePersona,
        SegnalazioneDuplicato=SegnalazioneDuplicato,
        FusionePersona=FusionePersona,
        Appuntamento=Appuntamento,
        CallSonno=CallSonno,
        IscrizioneCorso=IscrizioneCorso,
        RegistroEvento=RegistroEvento,
    )


@app.cli.group('patients')
def patients_cli():
    """Comandi operativi per l'evoluzione controllata dell'area Pazienti."""


@patients_cli.command('preflight-cutover')
def preflight_patient_cutover_command():
    """Run the read-only gate in strict diagnostic mode after app import."""
    payload = build_patient_cutover_preflight(db.engine)
    click.echo(json.dumps(payload, sort_keys=True))
    if payload['status'] != 'pronto':
        raise click.ClickException(
            payload.get('error_code', 'PAZ_A3_PREFLIGHT_NON_ESEGUIBILE')
        )


@patients_cli.command('backfill-identities')
@click.option('--dry-run', 'dry_run_requested', is_flag=True, help='Genera soltanto il piano (default).')
@click.option('--apply', 'apply_requested', is_flag=True, help='Applica un piano A2 già generato.')
@click.option('--plan-file', required=True, type=click.Path(dir_okay=False), help='Percorso del piano JSON riservato.')
@click.option('--overwrite-plan', is_flag=True, help='Sostituisce atomicamente un piano esistente durante il dry-run.')
@click.option('--report-file', type=click.Path(dir_okay=False), help='Salva un report minimizzato opzionale.')
@click.option('--overwrite-report', is_flag=True, help='Sostituisce atomicamente un report esistente.')
def backfill_patient_identities_command(
    dry_run_requested,
    apply_requested,
    plan_file,
    overwrite_plan,
    report_file,
    overwrite_report,
):
    """Genera o applica il backfill identità PAZ-A2 senza usare dati reali nei log."""
    if dry_run_requested and apply_requested:
        raise click.ClickException('Usare --dry-run oppure --apply, non entrambi.')
    if apply_requested and overwrite_plan:
        raise click.ClickException('--overwrite-plan è disponibile soltanto in dry-run.')
    if report_file and paths_equivalent(plan_file, report_file):
        raise click.ClickException('--plan-file e --report-file devono indicare file distinti.')

    models = _patient_backfill_models()
    report = None
    cli_error_message = None

    try:
        if apply_requested:
            # Read/validate first: once a valid plan exists, service-level
            # preflight failures can carry its safe run_id into the failure report.
            plan = read_plan_file_secure(plan_file)
            result = apply_backfill_plan(
                db.engine,
                models,
                plan,
                config=app.config,
            )
            report = result.report()
            post_commit_errors = []
            if report_file:
                try:
                    write_report_file(report_file, report, overwrite=overwrite_report)
                except (PatientBackfillError, OSError):
                    post_commit_errors.append('report non salvato')
            try:
                delete_plan_file(plan_file)
            except (PatientBackfillError, OSError):
                post_commit_errors.append('piano non eliminato')
            click.echo(json.dumps(report, ensure_ascii=False, sort_keys=True))
            if post_commit_errors:
                cli_error_message = (
                    'Backfill A2 completato, ma: ' + ', '.join(post_commit_errors) +
                    '. Non rieseguire il piano già applicato.'
                )
        else:
            with SASession(db.engine) as planner_session:
                plan = build_backfill_plan(
                    planner_session,
                    models,
                    engine=db.engine,
                    config=app.config,
                )
            write_plan_file(plan_file, plan, overwrite=overwrite_plan)
            result = dry_run_result(plan)
            report = result.report()
            if report_file:
                write_report_file(report_file, report, overwrite=overwrite_report)
    except PatientBackfillError as caught:
        # Copy only safe primitives while the service exception is active.
        failure_result = getattr(caught, 'failure_result', None)
        safe_message = str(caught)
        report_failed = False
        if failure_result is not None and report_file:
            try:
                write_report_file(report_file, failure_result.report(), overwrite=overwrite_report)
            except (PatientBackfillError, OSError):
                report_failed = True
        cli_error_message = safe_message + ('; report di errore non salvato' if report_failed else '')
    except OSError:
        cli_error_message = 'Errore filesystem durante la gestione del piano A2.'

    # Deliberately outside exception handlers: ClickException must not retain
    # the service/DB exception in __context__ or __cause__.
    if cli_error_message is not None:
        raise click.ClickException(cli_error_message)

    if report is not None and not apply_requested:
        click.echo(json.dumps(report, ensure_ascii=False, sort_keys=True))


valida_configurazione_runtime()


@app.before_request
def proteggi_staging():
    """Limita l'accesso allo staging e impedisce l'indicizzazione accidentale."""
    if app.config.get('APP_ENV') != 'staging':
        return None
    if request.path == '/healthz':
        return None
    if (request.endpoint == 'nexi_course_sandbox.notification'
            and request.method == 'POST' and staging_course_sandbox_enabled()):
        # Nexi cannot provide browser Basic Auth. This endpoint authenticates
        # its order-specific security token and independently verifies the order.
        return None
    if request.endpoint == 'nexi_checkout.notification' and request.method == 'POST' and checkout_ready():
        return None
    if request.path == '/robots.txt':
        return Response(
            'User-agent: *\nDisallow: /\n',
            mimetype='text/plain',
            headers={'X-Robots-Tag': 'noindex, nofollow, noarchive'},
        )

    auth = request.authorization
    username = app.config['STAGING_AUTH_USERNAME']
    password = app.config['STAGING_AUTH_PASSWORD']
    credenziali_valide = (
        auth is not None
        and secrets.compare_digest(auth.username or '', username)
        and secrets.compare_digest(auth.password or '', password)
    )
    if credenziali_valide:
        return None
    return Response(
        'Staging riservato.',
        401,
        {'WWW-Authenticate': 'Basic realm="Staging S.C. Studio Infermieristico"'},
    )


@app.after_request
def applica_header_sicurezza_risposta(response):
    # Le URL con token privati non devono finire in cache, indici o Referer.
    private_token_prefixes = (
        '/offerta-sonno/',
        '/questionario-sonno/',
        '/proposta-slot/',
        '/lista-attesa/',
    )
    if request.path.startswith(private_token_prefixes):
        response.headers['Cache-Control'] = 'no-store, private, max-age=0'
        response.headers['Pragma'] = 'no-cache'
        response.headers['Expires'] = '0'
        response.headers['X-Robots-Tag'] = 'noindex, nofollow, noarchive'
        response.headers['Referrer-Policy'] = 'no-referrer'

    # Lo staging non deve mai essere indicizzato.
    if app.config.get('APP_ENV') in {'staging', 'payment_sandbox', 'paypal_sandbox'}:
        response.headers['X-Robots-Tag'] = 'noindex, nofollow, noarchive'

    # L'area amministrativa può contenere dati personali e sanitari. Impedire
    # che browser e cache condivise conservino le relative risposte riduce il
    # rischio di ripristinare dati dopo il logout e copre automaticamente le
    # nuove route aggiunte sotto /admin. L'autenticazione server-side resta il
    # controllo autorevole a ogni nuova richiesta.
    if request.path == '/admin' or request.path.startswith('/admin/'):
        response.headers['Cache-Control'] = 'no-store, private, max-age=0'
        response.headers['Pragma'] = 'no-cache'
        response.headers['Expires'] = '0'
        response.headers['X-Robots-Tag'] = 'noindex, nofollow, noarchive'

    return response


@app.get('/robots.txt')
def robots_txt():
    if app.config['APP_ENV'] != 'production':
        return Response('User-agent: *\nDisallow: /\n', mimetype='text/plain')
    return Response(f"User-agent: *\nAllow: /\nSitemap: {public_url(url_for('sitemap_xml'))}\n",
                    mimetype='text/plain')


@app.get('/sitemap.xml')
def sitemap_xml():
    endpoints = ('homepage', 'iscrizione_corsi', 'prima_della_nascita', 'consulenze_online',
                 'prestazioni', 'chi_siamo', 'faq', 'da_dove_parto', 'richiesta_azienda')
    paths = [url_for(endpoint) for endpoint in endpoints]
    for kind in CORSI_ISCRIVIBILI:
        if showcase_enabled() and kind in ('baby-first-aid', 'incontro-sonno'):
            continue
        paths.append(url_for('iscrizione_corso', corso_tipo=_slug_pubblico_corso(kind)))
    if not showcase_enabled():
        paths.append(url_for('iscrizione_corso', corso_tipo='svezzamento'))
    root = ElementTree.Element('urlset', xmlns='http://www.sitemaps.org/schemas/sitemap/0.9')
    for path in paths:
        entry = ElementTree.SubElement(root, 'url')
        ElementTree.SubElement(entry, 'loc').text = public_url(path)
    return Response(ElementTree.tostring(root, encoding='utf-8', xml_declaration=True),
                    mimetype='application/xml')


@app.route('/healthz')
@limiter.exempt
def healthz():
    try:
        db.session.execute(sql_text('SELECT 1'))
    except Exception:
        logger.exception('>>> Health check database fallito.')
        return jsonify({'status': 'unhealthy'}), 503
    return jsonify({'status': 'ok'})


@app.errorhandler(404)
def not_found(_errore):
    return render_template(
        'errore.html',
        titolo='Pagina non trovata',
        messaggio=(
            'Il collegamento potrebbe essere cambiato oppure la pagina non è disponibile.'
        ),
    ), 404


@app.errorhandler(429)
def troppe_richieste(errore):
    limite = getattr(errore, 'description', 'limite configurato')
    logger.warning(
        '>>> Limite richieste superato: endpoint=%s metodo=%s limite=%s',
        request.endpoint or 'sconosciuto',
        request.method,
        limite,
    )
    messaggio = (
        'Hai effettuato troppe richieste in poco tempo. '
        'Attendi e riprova più tardi.'
    )
    if request.endpoint == 'api_orari_call_sonno':
        return jsonify({'errore': messaggio}), 429
    return render_template(
        'errore.html',
        titolo='Troppe richieste',
        messaggio=messaggio,
    ), 429


@app.errorhandler(500)
def server_error(_errore):
    db.session.rollback()
    return render_template(
        'errore.html',
        titolo='Non è stato possibile completare la richiesta',
        messaggio=(
            'Riprova tra poco. Se il problema continua, contatta direttamente lo studio.'
        ),
    ), 500


# ─── EMAIL ───

def invia_email_ricezione_call_sonno(call):
    try:
        msg = Message(
            subject='Richiesta call sonno ricevuta: attendi la conferma',
            recipients=[call.email],
            body=(
                f'Gentile {call.nome},\n\n'
                f'ho ricevuto la tua richiesta per la call gratuita sul sonno.\n\n'
                f'Data richiesta: {call.data}\n'
                f'Orario richiesto: {call.ora}\n'
                f'Durata indicativa: circa {DURATA_CALL_SONNO_MINUTI} minuti\n\n'
                f'Lo slot è riservato provvisoriamente. Considera fissato l’appuntamento solo dopo la mia email di conferma. '
                f'Ti confermerò l’orario oppure ti contatterò per concordarne uno diverso '
                f'entro il giorno lavorativo successivo.\n\n'
                f'S.C. Studio Infermieristico'
            ),
        )
        _invia_email_tracciata(msg, 'CallSonno', call.id)
        return True
    except Exception as errore:
        registra_evento('email', 'errore', 'Email ricezione call sonno non inviata.', 'CallSonno', call.id, {'errore': str(errore)})
        return False


def invia_email_alert_call_sonno(call):
    try:
        msg = Message(
            subject=f'Nuova call sonno da confermare - {call.nome}',
            recipients=[app.config['MAIL_ADMIN_RECIPIENT']],
            body=(
                f'Nuova richiesta di call sonno.\n\n'
                f'Nome: {call.nome}\nTelefono: {call.telefono}\nEmail: {call.email}\n'
                f'Ruolo: {call.ruolo_richiedente}\n'
                f'Età bambino: {call.eta_bambino_mesi} mesi\n'
                f'Difficoltà: {call.difficolta_altro or call.difficolta_principale}\n'
                f'Durata: {call.durata_difficolta}\n'
                f'Obiettivo della call: {call.obiettivo_call or "Non indicato"}\n'
                f'Quando: {call.data} alle {call.ora}\n\n'
                f'Lo slot è stato bloccato provvisoriamente. Gestiscilo dall’area admin.'
            ),
        )
        _invia_email_tracciata(msg, 'CallSonno', call.id)
        return True
    except Exception as errore:
        registra_evento('email', 'errore', 'Email alert call sonno non inviata allo studio.', 'CallSonno', call.id, {'errore': str(errore)})
        return False


def invia_email_conferma_call_sonno(call, modificata=False):
    try:
        call_url = app.config.get('SONNO_CALL_URL')
        istruzioni = (
            f'Collegamento per la call: {call_url}\n'
            if call_url
            else 'Ti comunicherò la modalità di collegamento prima della call.\n'
        )
        msg = Message(
            subject='Call sonno confermata - S.C. Studio Infermieristico',
            recipients=[call.email],
            body=(
                f'Gentile {call.nome},\n\n'
                f'la tua call gratuita è {"stata riprogrammata e " if modificata else ""}confermata.\n\n'
                f'Data: {call.data}\nOra: {call.ora}\nDurata indicativa: circa {DURATA_CALL_SONNO_MINUTI} minuti\n'
                f'{istruzioni}\n'
                f'Prima della call non devi compilare altri moduli.\n\n'
                f'Se hai bisogno di contattarmi, chiama il 3806317175.\n\n'
                f'S.C. Studio Infermieristico'
            ),
        )
        calendario = icalendar.Calendar()
        calendario.add('prodid', '-//S.C. Studio Infermieristico//Call sonno//IT')
        calendario.add('version', '2.0')
        evento = icalendar.Event()
        inizio, _ = _intervallo_locale(call.data, call.ora, DURATA_CALL_SONNO_MINUTI)
        evento.add('summary', 'Appuntamento con S.C. Studio Infermieristico')
        evento.add('dtstart', inizio)
        evento.add('dtend', inizio + timedelta(minutes=DURATA_CALL_SONNO_MINUTI))
        evento.add('description', istruzioni.strip())
        calendario.add_component(evento)
        msg.attach(
            'appuntamento-sc-studio.ics',
            'text/calendar',
            calendario.to_ical(),
            disposition='attachment',
        )
        _invia_email_tracciata(msg, 'CallSonno', call.id)
        return True
    except Exception as errore:
        registra_evento('email', 'errore', 'Email conferma call sonno non inviata.', 'CallSonno', call.id, {'errore': str(errore)})
        return False


def invia_email_annullamento_call_sonno(call):
    try:
        msg = Message(
            subject='Call sonno annullata - S.C. Studio Infermieristico',
            recipients=[call.email],
            body=(
                f'Gentile {call.nome},\n\nla call richiesta per il {call.data} alle {call.ora} '
                f'è stata annullata. Per fissare un nuovo momento puoi contattarmi al 3806317175.\n\n'
                f'S.C. Studio Infermieristico'
            ),
        )
        _invia_email_tracciata(msg, 'CallSonno', call.id)
        return True
    except Exception as errore:
        registra_evento('email', 'errore', 'Email annullamento call sonno non inviata.', 'CallSonno', call.id, {'errore': str(errore)})
        return False


def invia_email_offerta_sonno(call):
    try:
        link = public_url(url_for('offerta_sonno', token=call.proposta_token))
        proposta = TIPI_PROPOSTA_SONNO.get(call.proposta_tipo, 'consulenza sonno')
        scadenza = as_local_time(call.proposta_scade_il).strftime('%d/%m/%Y alle %H:%M')
        msg = Message(
            subject='La proposta per la consulenza sonno',
            recipients=[call.email],
            body=(
                f'Gentile {call.nome},\n\n'
                f'come concordato dopo la call, puoi consultare la proposta per {proposta}, '
                f'scegliere la formula disponibile e indicare il metodo di pagamento.\n\n'
                f'Apri la proposta privata: {link}\n'
                f'Il collegamento è personale e resta valido fino al {scadenza}.\n\n'
                f'Prima del pagamento troverai prezzi, condizioni contrattuali e la scelta facoltativa '
                f'sull’avvio del lavoro prima dei 14 giorni.\n\n'
                f'S.C. Studio Infermieristico'
            ),
        )
        _invia_email_tracciata(msg, 'CallSonno', call.id)
        return True
    except Exception as errore:
        registra_evento(
            'email',
            'errore',
            'Email proposta consulenza sonno non inviata.',
            'CallSonno',
            call.id,
            {'errore': str(errore)},
        )
        return False


def _testo_legale_semplice(value):
    plain = re.sub(r'<[^>]+>', '', value or '')
    return unescape(plain).replace('€', 'EUR').replace('–', '-').replace('—', '-')


def crea_pdf_condizioni_sonno(call):
    righe = [
        f'Versione: {call.condizioni_versione or SLEEP_TERMS_VERSION}',
        f'Formula: {FORMULE_SONNO.get(call.formula_scelta, call.formula_scelta)}',
        f'Prezzo: {format_euro(call.prezzo_centesimi).replace("€", "EUR")}',
        f'Metodo di pagamento: {call.metodo_pagamento or "Non indicato"}',
        (
            'Avvio prima dei 14 giorni: richiesto'
            if call.avvio_anticipato
            else 'Avvio prima dei 14 giorni: non richiesto'
        ),
        '',
        'Le presenti condizioni disciplinano la prenotazione, il pagamento e lo svolgimento dei servizi di consulenza sul sonno proposti da S.C. Studio Infermieristico.',
        '',
    ]
    for section in sections_for_version(call.condizioni_versione):
        righe.append(section['title'])
        righe.extend(_testo_legale_semplice(item) for item in section.get('paragraphs', []))
        righe.extend(f'- {_testo_legale_semplice(item)}' for item in section.get('items', []))
        righe.extend(_testo_legale_semplice(item) for item in section.get('paragraphs_after', []))
        righe.append('')
    return _crea_pdf_testuale('Condizioni della consulenza sonno', righe)


def invia_email_questionario_sonno(call):
    try:
        link = public_url(url_for('questionario_sonno', token=call.token_questionario))
        formula = FORMULE_SONNO.get(call.formula_scelta, 'percorso scelto')
        if call.avvio_anticipato:
            avvio = (
                'Hai richiesto l’avvio prima dei 14 giorni: il lavoro professionale potrà iniziare '
                'quando riceverò il questionario compilato.'
            )
        else:
            data_avvio = as_local_time(call.pagamento_confermato_il + timedelta(days=14)).strftime('%d/%m/%Y')
            avvio = (
                f'Non hai richiesto l’avvio anticipato: l’analisi e il lavoro professionale non '
                f'inizieranno prima del {data_avvio}, anche se compili subito il questionario.'
            )
        msg = Message(
            subject='Pagamento confermato e questionario per la consulenza sonno',
            recipients=[call.email],
            body=(
                f'Gentile {call.nome},\n\nil pagamento è stato confermato.\n\n'
                f'Formula: {formula}\n'
                f'Prezzo: {format_euro(call.prezzo_centesimi)}\n'
                f'Metodo: {call.metodo_pagamento}\n'
                f'Condizioni accettate: versione {call.condizioni_versione}\n\n'
                f'{avvio}\n\n'
                f'Puoi compilare subito il questionario riservato. I 75 giorni entro cui completare '
                f'il percorso decorrono dal suo invio.\n\n'
                f'Compila il questionario: {link}\n\n'
                f'Il collegamento è personale: non inoltrarlo. In allegato trovi la copia delle '
                f'condizioni applicabili all’acquisto.\n\n'
                f'S.C. Studio Infermieristico'
            ),
        )
        msg.attach(
            f'condizioni-consulenza-sonno-{call.condizioni_versione or SLEEP_TERMS_VERSION}.pdf',
            'application/pdf',
            crea_pdf_condizioni_sonno(call),
            disposition='attachment',
        )
        _invia_email_tracciata(msg, 'CallSonno', call.id)
        return True
    except Exception as errore:
        registra_evento('email', 'errore', 'Email questionario sonno non inviata.', 'CallSonno', call.id, {'errore': str(errore)})
        return False


def invia_email_alert_questionario_sonno_compilato(call):
    try:
        dettaglio = public_url(_url_dettaglio_admin('CallSonno', call.id))
        msg = Message(
            subject=f'Questionario sonno compilato - {call.nome}',
            recipients=[app.config['MAIL_ADMIN_RECIPIENT']],
            body=(
                f'{call.nome} ha compilato il questionario riservato.\n\n'
                f'Formula: {FORMULE_SONNO.get(call.formula_scelta, call.formula_scelta)}\n'
                f'Avvio prima dei 14 giorni: {"richiesto" if call.avvio_anticipato else "non richiesto"}\n\n'
                f'Apri la pratica e usa “Leggi questionario”: {dettaglio}'
            ),
        )
        _invia_email_tracciata(msg, 'CallSonno', call.id)
        return True
    except Exception as errore:
        registra_evento(
            'email',
            'errore',
            'Email di notifica del questionario compilato non inviata allo Studio.',
            'CallSonno',
            call.id,
            {'errore': str(errore)},
        )
        return False


def invia_email_promemoria_call_sonno(call, ore_prima):
    """Invia un promemoria neutro per una call sonno già confermata."""
    try:
        call_url = app.config.get('SONNO_CALL_URL')
        collegamento = (
            f'Collegamento: {call_url}\n\n'
            if call_url
            else 'Trovi le modalità di collegamento nell’email di conferma.\n\n'
        )
        msg = Message(
            subject='Promemoria appuntamento - S.C. Studio Infermieristico',
            recipients=[call.email],
            body=(
                f'Gentile {call.nome},\n\n'
                f'ti ricordiamo l’appuntamento del {call.data} alle {call.ora}.\n'
                f'Durata indicativa: circa {DURATA_CALL_SONNO_MINUTI} minuti.\n\n'
                f'{collegamento}'
                f'Se non puoi partecipare, avvisaci appena possibile.\n\n'
                f'S.C. Studio Infermieristico'
            ),
        )
        _invia_email_tracciata(msg, 'CallSonno', call.id)
        return True
    except Exception as errore:
        registra_evento(
            'email',
            'errore',
            f'Email promemoria call sonno {ore_prima}h non inviata.',
            'CallSonno',
            call.id,
            {'errore': str(errore)},
        )
        return False


def invia_email_conferma(appuntamento):
    """Invia email di conferma al paziente dopo la conferma dell'appuntamento."""
    try:
        logger.info('>>> Invio email conferma appuntamento %s...', appuntamento.id)
        msg = Message(
            subject='Appuntamento confermato - S.C. Studio Infermieristico',
            recipients=[appuntamento.email],
            body=(
                f'Gentile {appuntamento.nome},\n\n'
                f'il tuo appuntamento è stato confermato.\n\n'
                f'Servizio: {appuntamento.servizio}\n'
                f'Data:     {appuntamento.data}\n'
                f'Ora:      {appuntamento.ora}\n'
                f'Durata:   {appuntamento.duration_minutes} minuti\n\n'
                f'Per qualsiasi necessità puoi contattarmi al numero 3806317175.\n\n'
                f'A presto,\n'
                f'S.C. Studio Infermieristico\n'
                f"Via C. D'Agnese 43\n"
                f'65015 Montesilvano (PE)'
            )
        )
        _invia_email_tracciata(msg, 'Appuntamento', appuntamento.id)
        logger.info('>>> Email conferma inviata con successo!')
        return True
    except Exception as e:
        logger.error('>>> Errore invio email conferma (%s).', type(e).__name__)
        registra_evento('email', 'errore', 'Email di conferma appuntamento non inviata.', 'Appuntamento', appuntamento.id, {'errore': str(e)})
        return False


def invia_email_spostamento(appuntamento):
    """Invia email di notifica quando un appuntamento viene riprogrammato."""
    try:
        logger.info('>>> Invio email spostamento appuntamento %s...', appuntamento.id)
        msg = Message(
            subject='Appuntamento spostato - S.C. Studio Infermieristico',
            recipients=[appuntamento.email],
            body=(
                f'Gentile {appuntamento.nome},\n\n'
                f'il tuo appuntamento è stato spostato. Qui trovi i nuovi dettagli:\n\n'
                f'Servizio:     {appuntamento.servizio}\n'
                f'Nuova data:   {appuntamento.data}\n'
                f'Nuovo orario: {appuntamento.ora}\n'
                f'Durata:       {appuntamento.duration_minutes} minuti\n\n'
                f'Se hai domande o devi chiedere un’altra modifica, '
                f'puoi contattarmi al 3806317175.\n\n'
                f'A presto,\n'
                f'S.C. Studio Infermieristico'
            )
        )
        _invia_email_tracciata(msg, 'Appuntamento', appuntamento.id)
        logger.info('>>> Email spostamento inviata con successo!')
        return True
    except Exception as e:
        logger.error('>>> Errore invio email spostamento (%s).', type(e).__name__)
        registra_evento('email', 'errore', 'Email di spostamento appuntamento non inviata.', 'Appuntamento', appuntamento.id, {'errore': str(e)})
        return False


def invia_email_annullamento(appuntamento):
    """Invia email di cancellazione al paziente."""
    try:
        logger.info('>>> Invio email annullamento appuntamento %s...', appuntamento.id)
        msg = Message(
            subject='Appuntamento cancellato - S.C. Studio Infermieristico',
            recipients=[appuntamento.email],
            body=(
                f'Gentile {appuntamento.nome},\n\n'
                f'ti informo che il tuo appuntamento è stato cancellato.\n\n'
                f'Servizio: {appuntamento.servizio}\n'
                f'Data:     {appuntamento.data}\n'
                f'Ora:      {appuntamento.ora}\n\n'
                f'Se desideri fissare un nuovo appuntamento puoi prenotare '
                f'direttamente dal sito o contattarmi al numero 3806317175.\n\n'
                f'A presto,\n'
                f'S.C. Studio Infermieristico'
            )
        )
        _invia_email_tracciata(msg, 'Appuntamento', appuntamento.id)
        logger.info('>>> Email annullamento inviata con successo!')
        return True
    except Exception as e:
        logger.error('>>> Errore invio email annullamento (%s).', type(e).__name__)
        registra_evento('email', 'errore', 'Email di annullamento appuntamento non inviata.', 'Appuntamento', appuntamento.id, {'errore': str(e)})
        return False


def invia_email_nuova_prenotazione(appuntamento):
    """Invia email di alert all'amministratore quando viene ricevuta una nuova richiesta di appuntamento."""
    try:
        logger.info('>>> Invio email alert nuova prenotazione...')
        link_admin = public_url(url_for('admin'))
        msg = Message(
            subject=f'Nuova prenotazione - {appuntamento.nome}',
            recipients=[app.config['MAIL_ADMIN_RECIPIENT']],
            body=(
                f'Hai ricevuto una nuova richiesta di appuntamento.\n\n'
                f'Nome:     {appuntamento.nome}\n'
                f'Telefono: {appuntamento.telefono}\n'
                f'Email:    {appuntamento.email}\n'
                f'Servizio: {appuntamento.servizio}\n'
                f'Data:     {appuntamento.data}\n'
                f'Ora:      {appuntamento.ora}\n'
                f'Note:     {appuntamento.note or "Nessuna"}\n\n'
                f'Gestisci la prenotazione nell\'area admin:\n{link_admin}'
            )
        )
        _invia_email_tracciata(msg, 'Appuntamento', appuntamento.id)
        logger.info('>>> Email alert inviata con successo!')
        return True
    except Exception as e:
        logger.error('>>> Errore invio email alert (%s).', type(e).__name__)
        registra_evento('email', 'errore', 'Email alert nuova prenotazione non inviata allo studio.', 'Appuntamento', appuntamento.id, {'errore': str(e)})
        return False


def invia_email_esito_riallineamento_calendar(risultato):
    """Invia un solo riepilogo amministrativo per ogni ciclo di retry Calendar."""
    destinatario = app.config.get('MAIL_ADMIN_RECIPIENT')
    if not destinatario:
        registra_evento(
            'email',
            'avviso',
            'Esito riallineamento Calendar non notificato: destinatario admin mancante.',
        )
        return False

    falliti = risultato['falliti']
    if falliti == 0:
        stato = 'riuscito'
    elif risultato['riusciti']:
        stato = 'parziale'
    else:
        stato = 'fallito'
    righe = '\n'.join(
        f"- {dettaglio['tipo']} #{dettaglio['id']}: {dettaglio['esito']}"
        for dettaglio in risultato['dettagli']
    )
    base_url = (app.config.get('PUBLIC_BASE_URL') or '').rstrip('/')
    link_admin = f'{base_url}/admin#admin-errori' if base_url else '/admin#admin-errori'
    msg = Message(
        subject=(
            f"Riallineamento Calendar {stato} · "
            f"{risultato['riusciti']}/{risultato['tentati']} riusciti"
        ),
        recipients=[destinatario],
        body=(
            'Il tentativo automatico di riallineamento con Google Calendar '
            f'è {stato}.\n\n'
            f"Tentati: {risultato['tentati']}\n"
            f"Riusciti: {risultato['riusciti']}\n"
            f"Falliti: {falliti}\n\n"
            f'{righe}\n\n'
            f'Controlla gli esiti nell’area admin:\n{link_admin}'
        ),
    )
    try:
        _invia_email_tracciata(msg, 'RiallineamentoCalendar', None)
        return True
    except Exception as errore:
        registra_evento(
            'email',
            'errore',
            'Email esito riallineamento Calendar non inviata.',
            dettagli={'errore': str(errore)},
        )
        return False


def invia_email_alert_nuova_iscrizione(iscrizione):
    """Invia email di alert all'amministratore quando arriva una richiesta di iscrizione corso."""
    try:
        logger.info('>>> Invio email alert nuova iscrizione corso...')
        extra = iscrizione.extra_dict()
        is_course_interest = iscrizione.tipo_richiesta == 'ricontatto'
        dettagli_extra = ''
        if extra.get('ente_azienda'):
            dettagli_extra += f'Azienda/gruppo: {extra["ente_azienda"]}\n'
        if extra.get('numero_partecipanti'):
            dettagli_extra += f'Partecipanti: {extra["numero_partecipanti"]}\n'
        msg = Message(
            subject=(
                f'Nuovo interesse corso - {iscrizione.corso_titolo}'
                if is_course_interest
                else f'Nuova iscrizione corso - {iscrizione.corso_titolo}'
            ),
            recipients=[app.config['MAIL_ADMIN_RECIPIENT']],
            body=(
                f'Hai ricevuto una nuova richiesta di {"ricontatto" if is_course_interest else "iscrizione corso"}.\n\n'
                f'Corso:    {iscrizione.corso_titolo}\n'
                f'Nome:     {iscrizione.nome}\n'
                f'Telefono: {iscrizione.telefono}\n'
                f'Email:    {iscrizione.email or "Non indicata"}\n'
                f'Data:     {iscrizione.data_corso or "Da definire"}\n'
                f'Tipo:     {iscrizione.partecipazione or "Non indicato"}\n'
                f'Note:     {iscrizione.note or "Nessuna"}\n\n'
                f'{dettagli_extra}'
                f'Accedi all\'area admin per gestire la richiesta.'
            )
        )
        _invia_email_tracciata(msg, 'IscrizioneCorso', iscrizione.id)
        logger.info('>>> Email alert iscrizione corso inviata con successo!')
        return True
    except Exception as e:
        logger.error('>>> Errore invio email alert corso (%s).', type(e).__name__)
        registra_evento('email', 'errore', 'Email alert iscrizione corso non inviata allo studio.', 'IscrizioneCorso', iscrizione.id, {'errore': str(e)})
        return False


def _invia_email_partecipante_corso(iscrizione, subject, body, failure_message):
    """Invia una comunicazione successiva alla richiesta senza modificare il dato principale."""
    if iscrizione.stato in STATI_LISTA_ATTESA:
        return None
    if not iscrizione.email:
        return None
    msg = Message(subject=subject, recipients=[iscrizione.email], body=body)
    try:
        _invia_email_tracciata(msg, 'IscrizioneCorso', iscrizione.id)
        return True
    except Exception as errore:
        registra_evento(
            'email',
            'errore',
            failure_message,
            'IscrizioneCorso',
            iscrizione.id,
            {'errore': str(errore)},
        )
        return False


def _firma_email_studio():
    """Restituisce i recapiti pubblici approvati per le comunicazioni ai partecipanti."""
    return (
        'S.C. Studio Infermieristico\n'
        'Telefono: 380 631 7175\n'
        'Email: info@scstudioinfermieristico.it'
    )


def invia_email_conferma_iscrizione_corso(iscrizione):
    """Send confirmation after a verified deposit or a manual confirmation."""
    if iscrizione.tipo_richiesta == 'open_day':
        return send_open_day_confirmation(iscrizione)
    if iscrizione.percorso_accompagnamento:
        return invia_email_iscrizione_accompagnamento(
            iscrizione,
            iscrizione.percorso_accompagnamento,
        )
    data_confermata = (
        _etichetta_data_corso(iscrizione.corso)
        if iscrizione.corso
        else re.sub(
            r'\s*·\s*lista d’attesa\s*$',
            '',
            iscrizione.data_corso or 'Da definire',
            flags=re.IGNORECASE,
        )
    )
    extra = iscrizione.extra_dict()
    deposit = extra.get('nexi_deposit')
    payment = extra.get('nexi_payment', {})
    quote = extra.get('nexi_quote')
    payment_details = ''
    is_test = payment.get('environment', 'sandbox') == 'sandbox'
    if (quote or deposit) and payment.get('status') == 'paid':
        def euros(cents):
            return f'{cents / 100:.2f}'.replace('.', ',') + ' €'
        total = (quote or deposit)['total_cents']
        due = quote['due_cents'] if quote else deposit['deposit_cents']
        balance = (quote or deposit)['balance_cents']
        due_label = 'Acconto del 50% verificato' if not quote or quote['due_percent'] == 50 else 'Pagamento verificato'
        payment_details = (
            ('Operazione simulata Nexi: nessun addebito reale.\n' if is_test else '')
            + f'Quota totale: {euros(total)}\n'
            + f'{due_label}: {euros(due)}\n'
            + f'Saldo in presenza il giorno del corso: {euros(balance)}\n'
            + f'Riferimento Nexi: {payment["order_id"]}\n\n'
            + (extra.get('condizioni_corso_testo') or 'Per le condizioni della tua iscrizione contatta lo Studio.')
            + '\n\n'
        )
    if iscrizione.corso_tipo == 'bls-d':
        payment_details += PHOTO_PROMPT + '\n\n'
        if iscrizione.corso and iscrizione.corso.data in (local_today().isoformat(), (local_today() + timedelta(days=1)).isoformat()):
            payment_details += 'Indossa abiti comodi per le manovre e le esercitazioni pratiche.\n\n'
    family = extra.get('weaning_family')
    if family:
        balance = extra.get('balance_cents', family['quote']['balance_cents'])
        payment_details += (
            f'Composizione attuale: {family["adults"]} adulti e {len(family["child_ids"])} bambini.\n'
            f'Quota attuale: {format_euro(family["quote"]["total_cents"])}. '
            f'Saldo residuo: {format_euro(balance)}.\n'
        )
        if extra.get('weaning_reductions'):
            payment_details += 'Il riepilogo Nexi sopra riportato riguarda il pagamento originale; le variazioni successive sono registrate dallo Studio.\n'
        payment_details += '\n'
    return _invia_email_partecipante_corso(
        iscrizione,
        f'{"[PROVA NEXI] " if (quote or deposit) and payment.get("status") == "paid" and is_test else ""}Posto confermato - {iscrizione.corso_titolo}',
        (
            f'Buongiorno {iscrizione.nome},\n\n'
            f'il tuo posto per {iscrizione.corso_titolo} è confermato.\n\n'
            f'Data e luogo: {data_confermata}\n'
            f'Partecipazione: {iscrizione.partecipazione or "Non indicata"}\n\n'
            f'{payment_details}'
            'Se hai bisogno di comunicare una variazione, contatta lo studio.\n\n'
            f'{_firma_email_studio()}'
        ),
        'Email di conferma iscrizione corso non inviata al partecipante.',
    )


def invia_email_annullamento_iscrizione_corso(iscrizione, stato_precedente):
    """Comunica l'annullamento distinguendo una richiesta da un posto già confermato."""
    descrizione = 'iscrizione' if stato_precedente == 'Confermato' else 'richiesta di iscrizione'
    return _invia_email_partecipante_corso(
        iscrizione,
        f'{descrizione.capitalize()} annullata - {iscrizione.corso_titolo}',
        (
            f'Buongiorno {iscrizione.nome},\n\n'
            f'la tua {descrizione} per {iscrizione.corso_titolo} è stata annullata.\n\n'
            f'Edizione: {iscrizione.data_corso or "Da definire"}\n\n'
            'Per chiarimenti o per valutare una data diversa, contatta lo studio.\n\n'
            f'{_firma_email_studio()}'
        ),
        'Email di annullamento iscrizione corso non inviata al partecipante.',
    )


def invia_email_spostamento_iscrizione_corso(iscrizione, edizione_precedente):
    """Comunica la nuova edizione senza trasformare una richiesta in conferma."""
    details = iscrizione.extra_dict()
    balance = details.get('balance_cents', (details.get('offer_quote') or {}).get('balance_cents'))
    balance_line = f'Saldo residuo: {balance / 100:.2f} €.'.replace('.', ',', 1) if balance is not None else ''
    stato_posto = (
        'Il posto resta confermato.'
        if iscrizione.stato == 'Confermato'
        else 'Il posto non è ancora confermato: riceverai una mail separata dopo la verifica dello studio.'
    )
    return _invia_email_partecipante_corso(
        iscrizione,
        f'Nuova edizione - {iscrizione.corso_titolo}',
        (
            f'Buongiorno {iscrizione.nome},\n\n'
            f'la tua richiesta per {iscrizione.corso_titolo} è stata spostata.\n\n'
            f'Edizione precedente: {edizione_precedente or "Da definire"}\n'
            f'Nuova edizione: {iscrizione.data_corso or "Da definire"}\n\n'
            f'{stato_posto}\n{balance_line}\n\n'
            f'{_firma_email_studio()}'
        ),
        'Email di spostamento iscrizione corso non inviata al partecipante.',
    )


def invia_email_annullamento_edizione_corso(iscrizione, corso, etichetta_edizione):
    """Avvisa un partecipante confermato che l'intera edizione è stata annullata."""
    return _invia_email_partecipante_corso(
        iscrizione,
        f'Edizione annullata - {corso.titolo}',
        (
            f'Buongiorno {iscrizione.nome},\n\n'
            f'ti informo che l’edizione di {corso.titolo} è stata annullata.\n\n'
            f'Data e luogo previsti: {etichetta_edizione}\n\n'
            'Per conoscere le prossime date disponibili o chiedere chiarimenti, '
            'puoi contattare lo studio ai seguenti recapiti:\n\n'
            f'{_firma_email_studio()}'
        ),
        'Email di annullamento corso non inviata al partecipante.',
    )


def _invia_annullamento_corso_ai_confermati(corso, etichetta_edizione):
    """Invia una sola comunicazione per ogni iscrizione confermata e non archiviata."""
    destinatari = IscrizioneCorso.query.filter(
        IscrizioneCorso.corso_id == corso.id,
        IscrizioneCorso.stato == 'Confermato',
        IscrizioneCorso.archiviata_il.is_(None),
    ).all()
    esito = {
        'destinatari': len(destinatari),
        'inviate': 0,
        'fallite': 0,
        'mancanti': 0,
    }
    for iscrizione in destinatari:
        risultato = invia_email_annullamento_edizione_corso(
            iscrizione,
            corso,
            etichetta_edizione,
        )
        if risultato is True:
            esito['inviate'] += 1
        elif risultato is False:
            esito['fallite'] += 1
        else:
            esito['mancanti'] += 1
    return esito


def _flash_annullamento_corso(prefisso, esito_email, calendar_ok):
    """Mostra all'operatore l'esito reale dell'annullamento e degli avvisi."""
    if not calendar_ok or esito_email['fallite'] or esito_email['mancanti']:
        problemi = []
        if not calendar_ok:
            problemi.append('Calendar richiede verifica.')
        if esito_email['fallite'] or esito_email['mancanti']:
            problemi.append(
                'Controlla il registro eventi e contatta manualmente chi non ha ricevuto l’avviso.'
            )
        flash(
            f'{prefisso}. Email inviate: {esito_email["inviate"]}; '
            f'email non inviate: {esito_email["fallite"]}; '
            f'email mancanti: {esito_email["mancanti"]}. '
            f'{" ".join(problemi)}',
            'error',
        )
    elif esito_email['destinatari']:
        flash(
            f'{prefisso} e partecipanti confermati avvisati '
            f'via email ({esito_email["inviate"]}).',
            'success',
        )
    else:
        flash(
            f'{prefisso}; non risultano partecipanti confermati da avvisare.',
            'success',
        )


def invia_email_richiesta_azienda(richiesta):
    """Conferma la ricezione e avvisa lo studio senza bloccare il salvataggio."""
    corso_label = CORSI_ADMIN_TIPI.get(richiesta.corso_tipo, {}).get('label', 'Formazione da definire')
    riuscite = 0
    messaggi = [
        Message(
            subject='Richiesta corso ricevuta',
            recipients=[richiesta.email],
            body=(
                f'Buongiorno {richiesta.referente},\n\n'
                f'ho ricevuto la richiesta per {richiesta.organizzazione}. '
                'Verificherò obiettivo, sede, numero di partecipanti e periodo prima di formulare una proposta.\n\n'
                'L’invio non conferma ancora data, disponibilità o preventivo. '
                'Ti ricontatterò entro il prossimo giorno lavorativo.\n\n'
                'S.C. Studio Infermieristico'
            ),
        ),
    ]
    if app.config.get('MAIL_ADMIN_RECIPIENT'):
        messaggi.append(Message(
            subject=f'Nuova richiesta azienda · {richiesta.organizzazione}',
            recipients=[app.config['MAIL_ADMIN_RECIPIENT']],
            body=(
                'Nuova richiesta dedicata ad azienda o gruppo.\n\n'
                f'Organizzazione: {richiesta.organizzazione}\n'
                f'Referente: {richiesta.referente}\n'
                f'Telefono: {richiesta.telefono}\n'
                f'Email: {richiesta.email}\n'
                f'Corso: {corso_label}\n'
                f'Partecipanti stimati: {richiesta.partecipanti_stimati or "Da definire"}\n'
                f'Sede: {richiesta.sede_preferita}\n'
                f'Periodo: {richiesta.periodo_preferito or "Da definire"}\n\n'
                'Apri la richiesta nell’area admin per registrare la prossima azione.'
            ),
        ))
    for messaggio in messaggi:
        try:
            _invia_email_tracciata(messaggio, 'RichiestaAzienda', richiesta.id)
            riuscite += 1
        except Exception as errore:
            registra_evento(
                'email',
                'errore',
                'Email relativa alla richiesta azienda non inviata.',
                'RichiestaAzienda',
                richiesta.id,
                {'errore': str(errore)},
            )
    return riuscite == len(messaggi)


def invia_email_iscrizione_accompagnamento(iscrizione, percorso):
    """Invia conferma alla famiglia per il modulo privato del percorso nascita."""
    if not iscrizione.email:
        return
    try:
        logger.info('>>> Invio email conferma iscrizione corso %s...', iscrizione.id)
        date_percorso = '\n'.join(_riepilogo_date_percorso(percorso)) or 'Le date verranno comunicate dallo studio.'
        contatti = percorso.contatti or '3806317175'
        extra = iscrizione.extra_dict()
        quote = extra.get('nexi_quote')
        payment = extra.get('nexi_payment', {})
        payment_details = ''
        is_test = payment.get('environment') == 'sandbox' and payment.get('status') == 'paid'
        if quote and payment.get('status') == 'paid':
            payment_details = (
                ('Operazione simulata Nexi: nessun addebito reale.\n' if is_test else '')
                + f'Quota totale: {format_euro(quote["total_cents"])}\n'
                + f'Pagamento verificato: {format_euro(payment["paid_cents"])}\n'
                + f'Saldo in presenza: {format_euro(quote["balance_cents"])}\n'
                + f'Riferimento Nexi: {payment["order_id"]}\n\n'
            )
        msg = Message(
            subject=('[PROVA NEXI] ' if is_test else '') + 'Iscrizione confermata - Corso di accompagnamento alla nascita',
            recipients=[iscrizione.email],
            body=(
                f'Gentile {iscrizione.nome},\n\n'
                f'la tua iscrizione al corso di accompagnamento alla nascita è confermata.\n\n'
                f'Percorso: {percorso.titolo}\n'
                f'Luogo:    Studio infermieristico\n\n'
                f'Calendario incontri:\n{date_percorso}\n\n'
                f'{payment_details}'
                f'Per qualsiasi necessità puoi contattarmi al numero {contatti}.\n\n'
                f'A presto,\n'
                f'S.C. Studio Infermieristico'
            )
        )
        _invia_email_tracciata(msg, 'IscrizioneCorso', iscrizione.id)
        logger.info('>>> Email conferma percorso accompagnamento inviata con successo!')
        return True
    except Exception as e:
        logger.error('>>> Errore invio email conferma percorso (%s).', type(e).__name__)
        registra_evento('email', 'errore', 'Email conferma percorso accompagnamento non inviata.', 'IscrizioneCorso', iscrizione.id, {'errore': str(e)})
        return False


def invia_email_alert_iscrizione_accompagnamento(iscrizione, percorso):
    """Invia allo studio la notifica della nuova richiesta al percorso nascita."""
    try:
        logger.info('>>> Invio email alert iscrizione percorso accompagnamento...')
        msg = Message(
            subject=f'Nuova richiesta di iscrizione - {percorso.titolo}',
            recipients=[app.config['MAIL_ADMIN_RECIPIENT']],
            body=(
                f'Nuova richiesta di iscrizione al corso di accompagnamento alla nascita.\n'
                f'Il posto non è ancora confermato.\n\n'
                f'Percorso: {percorso.titolo}\n'
                f'Nome:     {iscrizione.nome}\n'
                f'Telefono: {iscrizione.telefono}\n'
                f'Email:    {iscrizione.email or "Non indicata"}\n\n'
                f'Accedi all\'area admin per vedere i dettagli.'
            )
        )
        _invia_email_tracciata(msg, 'IscrizioneCorso', iscrizione.id)
        logger.info('>>> Email alert percorso accompagnamento inviata con successo!')
        return True
    except Exception as e:
        logger.error('>>> Errore invio email alert percorso (%s).', type(e).__name__)
        registra_evento('email', 'errore', 'Email alert percorso accompagnamento non inviata allo studio.', 'IscrizioneCorso', iscrizione.id, {'errore': str(e)})
        return False


def invia_email_ricordo_24h(appuntamento):
    """Invia email di promemoria 24 ore prima dell'appuntamento."""
    if showcase_enabled():
        return False
    delivery_key = hashlib.sha256(
        f'Appuntamento|{appuntamento.id}|{appuntamento.data}|{appuntamento.ora}|{appuntamento.email.lower()}'.encode()
    ).hexdigest()
    if db.session.get(CourseReminder, delivery_key):
        return False
    db.session.add(CourseReminder(
        delivery_key=delivery_key, event_date=date.fromisoformat(appuntamento.data),
    ))
    try:
        db.session.flush()
    except IntegrityError:
        db.session.rollback()
        return False
    try:
        logger.info('>>> Invio email ricordo appuntamento %s...', appuntamento.id)
        msg = Message(
            subject='Promemoria appuntamento - S.C. Studio Infermieristico',
            recipients=[appuntamento.email],
            body=(
                f'Gentile {appuntamento.nome},\n\n'
                f'Ti ricordiamo il tuo appuntamento:\n\n'
                f'Servizio: {appuntamento.servizio}\n'
                f'Data:     {appuntamento.data}\n'
                f'Ora:      {appuntamento.ora}\n\n'
                f'Se hai bisogno di modificare o cancellare l\'appuntamento, '
                f'puoi contattarmi al numero 3806317175.\n\n'
                f'A presto,\n'
                f'S.C. Studio Infermieristico'
            )
        )
        _invia_email_tracciata(msg, 'Appuntamento', appuntamento.id, commit_before_send=False)
        logger.info('>>> Email ricordo 24h inviata con successo!')
        return True
    except Exception as e:
        db.session.rollback()
        logger.error('>>> Errore invio email ricordo 24h (%s).', type(e).__name__)
        registra_evento('email', 'errore', 'Email promemoria 24h non inviata.', 'Appuntamento', appuntamento.id, {'errore': str(e)})
        return False


def controlla_e_invia_ricordi_24h():
    """Controlla gli appuntamenti che avvengono nelle prossime 24 ore e invia promemoria."""
    if showcase_enabled():
        return
    try:
        logger.info('>>> Controllo appuntamenti per invio ricordi 24h...')

        # Allow hourly retries after SMTP failures, until the appointment starts.
        adesso = local_now()
        window_start = adesso
        window_end = adesso + timedelta(hours=24, minutes=30)
        appuntamenti = Appuntamento.query.filter(
            Appuntamento.data >= window_start.date().isoformat(),
            Appuntamento.data <= window_end.date().isoformat(),
            Appuntamento.stato == 'Confermato',
            Appuntamento.archiviato_il.is_(None),
        ).all()

        ricordi_inviati = 0
        for app in appuntamenti:
            try:
                app_datetime, _ = _intervallo_locale(
                    app.data,
                    app.ora,
                    app.duration_minutes,
                )
                if window_start < app_datetime <= window_end:
                    if invia_email_ricordo_24h(app):
                        ricordi_inviati += 1
            except (TypeError, ValueError):
                # Salta gli appuntamenti con formato data/ora non valido
                continue

        logger.info(f'> Inviati {ricordi_inviati} ricordi 24h')
    except Exception as e:
        db.session.rollback()
        logger.error('> Errore controllo ricordi 24h (%s).', type(e).__name__)


def controlla_e_invia_promemoria_call_sonno(adesso=None):
    """Invia una sola volta i promemoria 24h e 2h delle call confermate."""
    if showcase_enabled():
        return
    adesso = adesso or local_now()
    oggi = adesso.date().isoformat()
    limite = (adesso.date() + timedelta(days=1)).isoformat()
    calls = CallSonno.query.filter(
        CallSonno.stato == 'Confermata',
        CallSonno.archiviata_il.is_(None),
        CallSonno.data >= oggi,
        CallSonno.data <= limite,
    ).all()

    for call in calls:
        try:
            inizio, _ = _intervallo_locale(
                call.data, call.ora, DURATA_CALL_SONNO_MINUTI
            )
        except (TypeError, ValueError):
            continue
        secondi_mancanti = (inizio - adesso).total_seconds()
        if secondi_mancanti <= 0:
            continue

        ore_promemoria = None
        if secondi_mancanti <= 2 * 3600 and call.promemoria_email_2h_il is None:
            ore_promemoria = 2
        elif (
            secondi_mancanti <= 24 * 3600
            and secondi_mancanti > 2 * 3600
            and call.promemoria_email_24h_il is None
        ):
            ore_promemoria = 24

        if ore_promemoria is None:
            continue

        if not invia_email_promemoria_call_sonno(call, ore_promemoria):
            continue
        timestamp = utc_now()
        if ore_promemoria == 24:
            call.promemoria_email_24h_il = timestamp
        else:
            call.promemoria_email_2h_il = timestamp

        db.session.commit()


def esegui_ricordi_24h_con_contesto():
    with app.app_context():
        controlla_e_invia_ricordi_24h()


def esegui_promemoria_call_sonno_con_contesto():
    with app.app_context():
        controlla_e_invia_promemoria_call_sonno()


def esegui_riconciliazione_con_contesto():
    with app.app_context():
        riallineamento = riallinea_calendar_automaticamente()
        riconciliazione = riconcilia_calendario()
        _segna_riconciliazione_admin_fresca()
        return {
            'riallineamento': riallineamento,
            'riconciliazione': riconciliazione,
        }


def esegui_manutenzione_admin_con_contesto():
    with app.app_context():
        elimina_email_scadute()
        applica_conservazione_privacy()


def questionnaire_deadline(course):
    return course.questionnaire_deadline or datetime.combine(date.fromisoformat(course.data) - timedelta(days=3), datetime_time(18))


def read_questionnaire_deadline(form, day):
    value = form.get('questionnaire_deadline', '')
    if not value:
        return None
    deadline = datetime.fromisoformat(value)
    if deadline.tzinfo is not None or deadline.date() > date.fromisoformat(day):
        raise ValueError('Verifica la scadenza del questionario.')
    return deadline


def run_questionnaire_reminders():
    with app.app_context():
        send_questionnaire_reminders()


def send_questionnaire_reminders():
    if showcase_enabled():
        return
    now = local_now_naive()
    registrations = IscrizioneCorso.query.join(Corso).filter(
        Corso.tipo == 'incontro-sonno', Corso.data >= now.date().isoformat(),
        Corso.stato.notin_(['Annullato', 'Concluso']), Corso.archiviato_il.is_(None),
        IscrizioneCorso.stato == 'Confermato', IscrizioneCorso.archiviata_il.is_(None),
        IscrizioneCorso.dati_anonimizzati_il.is_(None))
    for candidate in registrations:
        item = IscrizioneCorso.query.filter_by(id=candidate.id).populate_existing().with_for_update().one()
        info = item.extra_dict()
        deadline = questionnaire_deadline(item.corso)
        created = as_local_time(item.creato_il).replace(tzinfo=None)
        if (item.stato != 'Confermato' or item.archiviata_il or not item.email or info.get('questionnaire_received') or info.get('questionnaire_reminder')
                or now < deadline or created > deadline
                or now >= datetime.fromisoformat(item.corso.data + 'T' + (item.corso.ora or '23:59'))):
            continue
        info['questionnaire_reminder'] = now.isoformat()
        item.dati_extra = json.dumps(info, ensure_ascii=False)
        msg = Message(subject='Promemoria questionario · Incontro sul sonno infantile', recipients=[item.email],
                      body='Lo Studio attende ancora il questionario. Il tuo posto resta confermato. Le domande ricevute dopo la scadenza non saranno trattate in questa edizione.')
        try:
            _invia_email_tracciata(msg, 'IscrizioneCorso', item.id, commit_before_send=False)
        except Exception:
            db.session.rollback()
            registra_evento('email', 'errore', 'Promemoria questionario da ritentare.', 'IscrizioneCorso', item.id)
    db.session.commit()


def open_day_cancellation_url(registration):
    if not registration.token_lista_attesa:
        registration.token_lista_attesa = secrets.token_urlsafe(48)
        db.session.flush()
    origin = (app.config.get('PUBLIC_BASE_URL') or 'https://scstudioinfermieristico.it').rstrip('/')
    return f'{origin}/open-day/cancel/{registration.token_lista_attesa}'


def send_open_day_confirmation(registration):
    return _invia_email_partecipante_corso(registration,
        f'Posto famiglia confermato - {registration.corso_titolo}',
        f'La tua prenotazione all’open day gratuito è confermata.\n'
        f'{_etichetta_data_corso(registration.corso)}\n'
        f'Un posto famiglia, con o senza accompagnatore.\n'
        f'Per annullare, apri il link e conferma: {open_day_cancellation_url(registration)}\n\n'
        f'{_firma_email_studio()}',
        'Email di conferma open day non inviata.')


@app.route('/open-day/cancel/<token>', methods=['GET', 'POST'])
@limiter.limit('30 per hour')
def cancel_open_day(token):
    if showcase_enabled():
        abort(404)
    registration = IscrizioneCorso.query.filter_by(token_lista_attesa=token, tipo_richiesta='open_day').first_or_404()
    if (registration.dati_anonimizzati_il or not registration.corso
            or registration.corso.tipo != 'accompagnamento-nascita'
            or registration.stato not in {'Confermato', 'Annullato'}):
        abort(404)
    if request.method == 'POST':
        if not validate_csrf_token():
            abort(400)
        registration, _ = lock_course_registration(registration.id)
        if registration.stato != 'Annullato':
            registration.stato = 'Annullato'
            registration.posti = 0
            registration.archiviata_il = utc_now()
            db.session.commit()
            registra_evento('open_day', 'successo', 'Prenotazione annullata dalla famiglia.', 'IscrizioneCorso', registration.id)
    response = make_response(render_template('open_day_cancellation.html', registration=registration))
    response.headers['X-Robots-Tag'] = 'noindex, nofollow'
    response.headers['Cache-Control'] = 'no-store'
    response.headers['Referrer-Policy'] = 'no-referrer'
    return response


def send_open_day_reminders(now):
    """Claim each delivery in the same transaction as SMTP; failed sends remain retryable."""
    if showcase_enabled():
        return
    now = now.replace(tzinfo=FUSO_ORARIO) if now.tzinfo is None else now.astimezone(FUSO_ORARIO)
    ids = db.session.scalars(db.select(IscrizioneCorso.id).where(
        IscrizioneCorso.tipo_richiesta == 'open_day', IscrizioneCorso.stato == 'Confermato',
        IscrizioneCorso.archiviata_il.is_(None))).all()
    for registration_id in ids:
        registration, courses = lock_course_registration(registration_id)
        course = courses.get(registration.corso_id)
        if (registration.stato != 'Confermato' or registration.archiviata_il
                or not course or course.archiviato_il or course.stato in {'Annullato', 'Concluso'} or not registration.email):
            db.session.rollback()
            continue
        try:
            start = datetime.fromisoformat(f'{course.data}T{course.ora}').replace(tzinfo=FUSO_ORARIO)
        except (ValueError, TypeError):
            db.session.rollback()
            continue
        remaining = (start.astimezone(timezone.utc) - now.astimezone(timezone.utc)).total_seconds()
        if not 0 < remaining <= 86400:
            db.session.rollback()
            continue
        digest = hashlib.sha256(f'open-day|{registration.id}|{start.isoformat()}|{registration.email.lower()}'.encode()).hexdigest()
        if db.session.get(CourseReminder, digest):
            db.session.rollback()
            continue
        cancel_url = open_day_cancellation_url(registration)
        db.session.add(CourseReminder(delivery_key=digest, event_date=start.date()))
        try:
            db.session.flush()
            message = Message(subject='Promemoria open day nascita', recipients=[registration.email],
                body=f'Ti aspettiamo all’open day.\n{_etichetta_data_corso(course)}\n'
                     f'Per annullare, apri il link e conferma: {cancel_url}\n\n{_firma_email_studio()}')
            _invia_email_tracciata(message, 'IscrizioneCorso', registration.id, commit_before_send=False)
        except Exception:
            db.session.rollback()
            registra_evento('email', 'errore', 'Promemoria open day non inviato. Nuovo tentativo previsto.', 'IscrizioneCorso', registration_id)


def send_course_reminders(today=None):
    """Deliver once per recipient and scheduled start on the second preceding local day."""
    if showcase_enabled():
        return
    if today is None and local_now().hour < 9:
        return
    today = today or local_today()
    target = today + timedelta(days=2)
    CourseReminder.query.filter(CourseReminder.event_date < today).delete()
    db.session.commit()

    def send(kind, entity_id, start_key, email, title, details, practical=False):
        digest = hashlib.sha256(f'{kind}|{entity_id}|{start_key}|{email.lower()}'.encode()).hexdigest()
        if db.session.get(CourseReminder, digest):
            return
        db.session.add(CourseReminder(delivery_key=digest, event_date=target))
        try:
            db.session.flush()
        except IntegrityError:  # Another worker claimed this recipient.
            db.session.rollback()
            return
        body = f'Ti ricordiamo l’appuntamento per {title}.\n{details}\n'
        if practical:
            body += 'Indossa abiti comodi per le manovre e le esercitazioni pratiche.\n'
        msg = Message(subject=f'Promemoria · {title}', recipients=[email], body=body + '\n' + _firma_email_studio())
        try:
            _invia_email_tracciata(msg, kind, entity_id, commit_before_send=False)
        except Exception:
            db.session.rollback()
            registra_evento('email', 'errore', 'Promemoria del corso non inviato. Nuovo tentativo previsto.', kind, entity_id)

    registrations = IscrizioneCorso.query.join(Corso).filter(
        Corso.data == target.isoformat(), Corso.archiviato_il.is_(None), Corso.stato.notin_(['Annullato', 'Concluso']),
        IscrizioneCorso.stato == 'Confermato', IscrizioneCorso.tipo_richiesta.notin_(['ricontatto', 'open_day']),
        IscrizioneCorso.archiviata_il.is_(None), IscrizioneCorso.email.isnot(None),
    )
    for registration in registrations:
        course = registration.corso
        recipients = {email for email in (registration.email, registration.extra_dict().get('second_email')) if email}
        for recipient in recipients:
            send('IscrizioneCorso', registration.id, f'{course.id}/{course.data}/{course.ora}', recipient,
                 course.titolo, _etichetta_data_corso(course), course.tipo == 'bls-d')
    for meeting in IncontroAccompagnamento.query.join(PercorsoAccompagnamento).filter(
        IncontroAccompagnamento.data == target.isoformat(),
        IncontroAccompagnamento.archiviato_il.is_(None),
        PercorsoAccompagnamento.stato.notin_(['Annullato', 'Concluso']),
    ):
        details = f'{_formatta_data_corso(meeting.data)} · {meeting.ora or ""}–{meeting.end_time or ""} · {meeting.luogo or ""}'
        for email in meeting.percorso.reminder_emails or []:
            send('IncontroAccompagnamento', meeting.id, meeting.data, email,
                 f'{meeting.percorso.titolo} · {meeting.tema}', details)


def esegui_promemoria_richieste_con_contesto():
    with app.app_context():
        genera_promemoria_richieste()
        send_course_reminders()
        send_open_day_reminders(local_now())


# Pianifica il controllo dei promemoria per eseguirlo ogni ora.
#
# Protezioni:
# - Non parte affatto durante i test (TESTING=True), per non inviare email
#   né lasciare thread in background attivi dopo la fine della test suite.
# - Non parte due volte in sviluppo: con `debug=True`, Werkzeug avvia un
#   processo "reloader" che riesegue l'intero modulo in un sottoprocesso.
#   Senza questo controllo, sia il processo padre che quello riavviato
#   registrano e avviano il proprio scheduler, con il risultato di due
#   promemoria 24h duplicati per ogni appuntamento (visibile in app.log
#   come doppio "Scheduler started").
if (
    not app.config.get('TESTING')
    and os.environ.get('DISABLE_SCHEDULER', '').lower() not in {'1', 'true', 'yes'}
    and (not app.debug or os.environ.get('WERKZEUG_RUN_MAIN') == 'true')
):
    scheduler.add_job(
        func=esegui_ricordi_24h_con_contesto,
        trigger="interval",
        hours=1,
        id='ricordi_24h_job',
        name='Controllo e invio ricordi 24h',
        replace_existing=True
    )
    scheduler.add_job(
        func=esegui_promemoria_call_sonno_con_contesto,
        trigger="interval",
        minutes=15,
        id='promemoria_call_sonno_job',
        name='Controllo promemoria call sonno 24h e 2h',
        replace_existing=True,
    )
    scheduler.add_job(func=run_questionnaire_reminders, trigger='cron', minute='*',
                      id='course_questionnaire_reminders', replace_existing=True, max_instances=1)
    scheduler.add_job(
        func=esegui_promemoria_richieste_con_contesto,
        trigger='interval',
        hours=1,
        id='promemoria_richieste_job',
        name='Promemoria richieste operative scadute',
        replace_existing=True,
    )
    scheduler.add_job(
        func=esegui_riconciliazione_con_contesto,
        trigger='interval',
        hours=1,
        id='riconciliazione_calendar_job',
        name='Riallineamento e riconciliazione oraria Google Calendar',
        replace_existing=True,
    )
    scheduler.add_job(
        func=esegui_manutenzione_admin_con_contesto,
        trigger='interval',
        days=1,
        id='manutenzione_admin_job',
        name='Conservazione privacy e pulizia email operative',
        replace_existing=True,
    )
    scheduler.start()

@app.route('/da-dove-parto')
def da_dove_parto():
    """Orientamento non clinico verso i flussi pubblici già approvati."""
    return render_template('da_dove_parto.html')



# ─── PAGINE SITO ───

@app.route('/')
def homepage():
    if showcase_enabled():
        return render_template('homepage.html', corsi=[])
    oggi = local_today().isoformat()
    corsi = Corso.query.filter(
        Corso.data >= oggi,
        Corso.stato == 'Aperto',
    ).order_by(Corso.data, Corso.ora).all()
    return render_template('homepage.html', corsi=corsi)


@app.route('/chi-sono')
def chi_siamo():
    return render_template('chi_siamo.html')


@app.route('/faq')
def faq():
    if showcase_enabled():
        shared_topics = {'durata-corsi', 'disostruzione-pediatrica-tagli-sicuri',
                         'consulenze-online-presenza', 'dove-si-trova-studio'}
        items = [
            {'id': 'interesse-online', 'question': 'Posso prenotare dal sito?',
             'answer': 'In questo momento il sito raccoglie richieste di informazioni e interesse. I moduli non prenotano appuntamenti, non iscrivono ai corsi e non riservano posti.',
             'link_href': url_for('iscrizione_corsi'), 'link_text': 'Scopri i corsi'},
            {'id': 'ricontatto', 'question': 'Cosa succede dopo l’invio?',
             'answer': 'Lo studio riceve i tuoi recapiti e ti ricontatta per chiarire la richiesta e valutare le possibilità. Non sono richiesti pagamenti dal modulo di interesse.'},
            {'id': 'informazioni-prestazioni', 'question': 'Come chiedo informazioni sulle prestazioni?',
             'answer': 'Consulta le prestazioni e lascia i tuoi recapiti nel modulo dedicato. Non inviare referti o informazioni sanitarie nel modulo.',
             'link_href': url_for('prestazioni', _anchor='interesse'), 'link_text': 'Lascia il tuo interesse'},
            *(item for item in FAQ_ITEMS if item['id'] in shared_topics),
        ]
        return render_template('faq.html', faq_items=items)
    items = [dict(item, answer=item['answer'].replace('serie di 9 incontri', 'serie di 9+1 incontri') + ' Uno dei nove incontri è con Libreria Origami. Il decimo appuntamento si svolge presso Farmacia Russo.')
             if item['id'] == 'durata-corsi' else item for item in FAQ_ITEMS]
    return render_template('faq.html', faq_items=items)


@app.route('/prestazioni-infermieristiche')
def prestazioni():
    return render_template(
        'prestazioni_infermieristiche.html',
        prestazioni_categorie=PRESTAZIONI_CATEGORIE,
        prestazioni_totale=len(SERVIZI_PRENOTABILI),
        studio_map_embed_src=STUDIO_MAP_EMBED_SRC,
        studio_map_link=STUDIO_MAP_LINK,
    )


@app.route('/corso-accompagnamento-nascita')
def prima_della_nascita():
    return render_template('prima_della_nascita.html')


@app.route('/prima-della-nascita')
def prima_della_nascita_legacy():
    return redirect(url_for('prima_della_nascita'), code=301)


@app.route('/consulenze-online')
def consulenze_online():
    return render_template('consulenze_online.html')


def _email_valida(email):
    try:
        return normalize_email_address(email) is not None
    except PatientDataValidationError:
        return False


def _telefono_valido(telefono):
    try:
        return normalize_phone_number(telefono) is not None
    except PatientDataValidationError:
        return False


def _checkbox_checked(field_name):
    return request.form.get(field_name) in ['on', 'si', 'ACCONSENTO', 'true', '1']


def _posti_iscrizione_da_partecipazione(partecipazione):
    if partecipazione and partecipazione.lower().startswith('coppia'):
        return 2
    return 1


def _posti_attivi_corso(corso_id):
    iscrizioni = IscrizioneCorso.query.filter(
        IscrizioneCorso.corso_id == corso_id,
        IscrizioneCorso.stato.notin_(NON_OCCUPYING_REGISTRATION_STATUSES),
        IscrizioneCorso.archiviata_il.is_(None),
    ).all()
    return course_recovery_service['holds'](corso_id) + sum(
        iscrizione.posti
        if iscrizione.posti is not None
        else _posti_iscrizione_da_partecipazione(iscrizione.partecipazione)
        for iscrizione in iscrizioni
    )


def _posti_liberi_corso(corso):
    if corso.capienza_massima is None:
        return None
    return max(corso.capienza_massima - _posti_attivi_corso(corso.id), 0)


def same_course_activity(source, target):
    if not source or not target or catalog.edition_key(source) != catalog.edition_key(target):
        return False
    return source.tipo != 'bls-d' or source.academy_type == target.academy_type


app.jinja_env.globals['same_course_activity'] = same_course_activity


def lock_course_registration(registration_id, destination_id=None):
    """Lock editions before registrations, matching merge and public booking order."""
    source_id = db.session.scalar(
        db.select(IscrizioneCorso.corso_id).where(IscrizioneCorso.id == registration_id)
    )
    course_ids = {value for value in (source_id, destination_id) if value is not None}
    courses = {}
    if course_ids:
        locked_courses = (
            Corso.query.filter(Corso.id.in_(course_ids))
            .order_by(Corso.id).populate_existing().with_for_update().all()
        )
        courses = {course.id: course for course in locked_courses}
    registration = (
        IscrizioneCorso.query.filter_by(id=registration_id)
        .populate_existing().with_for_update().first_or_404()
    )
    if registration.corso_id != source_id:
        # A concurrent merge moved it while this request waited for the edition lock.
        db.session.rollback()
        abort(409, description='L’iscrizione è stata spostata. Ricarica la pratica prima di riprovare.')
    return registration, courses


def confirm_admin_course_capacity(course, additional_seats, return_url):
    """Require a fresh acknowledgement before an administrative overbooking."""
    kind = catalog.edition_key(course)
    capacity = course.capienza_massima
    if capacity is None:
        capacity = catalog.CAPACITY.get(kind)
    if kind == 'svezzamento':
        capacity = min(capacity or 8, 8)
    if capacity is None or additional_seats <= 0:
        return None
    occupied = _posti_attivi_corso(course.id)
    total = occupied + additional_seats
    if total <= capacity:
        return None
    if course_recovery_service['holds'](course.id):
        db.session.rollback()
        abort(409, description='I posti riservati ai recuperi non possono essere superati.')
    if kind == 'svezzamento':
        db.session.rollback()
        flash('Lo svezzamento non può superare la capienza massima di otto bambini.', 'error')
        return redirect(return_url)
    snapshot = f'{course.id}:{occupied}:{additional_seats}:{capacity}'
    if request.form.get('confirm_capacity') == '1' and request.form.get('capacity_snapshot') == snapshot:
        return None
    title = course.titolo
    fields = [
        (key, value) for key, value in request.form.items(multi=True)
        if key not in {'confirm_capacity', 'capacity_snapshot'}
    ]
    # Do not keep provisional patient changes or locks across the confirmation screen.
    db.session.rollback()
    return render_template(
        'admin_capacity_confirmation.html', course_title=title,
        occupied=occupied, capacity=capacity, total=total, capacity_snapshot=snapshot,
        form_fields=fields, post_url=request.path, return_url=return_url,
    )


def online_seat_limit(course):
    """Return the largest booking accepted now, or None for unlimited capacity."""
    kind = catalog.edition_key(course)
    if course.tipo == 'accompagnamento-nascita':
        return max((course.capienza_massima or 0) - _posti_attivi_corso(course.id), 0)
    if kind == 'svezzamento' and not showcase_enabled():
        capacity = min(course.capienza_massima or catalog.CAPACITY[kind], catalog.CAPACITY[kind])
        return max(capacity - _posti_attivi_corso(course.id), 0)
    if kind in catalog.CAPACITY and course.capienza_massima in (None, catalog.CAPACITY[kind]) and not showcase_enabled():
        occupied = _posti_attivi_corso(course.id)
        if kind == 'disostruzione-pediatrica' and occupied > 18:
            return 0
        return max(catalog.CAPACITY[kind] - occupied, 0)
    remaining = _posti_liberi_corso(course)
    # Legacy pair flexibility cannot consume places held for recovery invitations.
    if course_recovery_service['holds'](course.id):
        return remaining
    # Legacy editions allow a pair to take the last nominal seat together.
    if remaining is None or remaining == 0:
        return remaining
    return remaining + 1


def _corso_accetta_prenotazione_online(corso, posti_richiesti=1):
    limit = online_seat_limit(corso)
    return limit is None or (limit > 0 and posti_richiesti <= limit)


def _corso_ha_posti(corso):
    return _corso_accetta_prenotazione_online(corso, 1)


def _persona_v2_da_codice_fiscale(codice_fiscale=''):
    return find_active_patient_by_tax_code(
        db.session,
        Persona,
        codice_fiscale,
    )


def _persona_v2_attiva(persona_id):
    if persona_id is None:
        return None
    return Persona.query.filter(
        Persona.id == persona_id,
        Persona.dati_anonimizzati_il.is_(None),
        Persona.stato == 'attiva',
    ).first()


def _imposta_recapito_principale(persona, tipo, valore):
    normalizer = {
        'telefono': normalize_phone_number,
        'email': normalize_email_address,
    }[tipo]
    normalizzato = normalizer(valore)
    attivi = [
        recapito
        for recapito in persona.recapiti
        if recapito.tipo == tipo and recapito.archiviato_il is None
    ]
    if normalizzato is None:
        for recapito in attivi:
            recapito.principale = False
            recapito.archiviato_il = utc_now()
        return None

    recapiti_archiviati = False
    for recapito in attivi:
        if recapito.principale and recapito.valore_normalizzato != normalizzato:
            recapito.principale = False
            recapito.archiviato_il = utc_now()
            recapiti_archiviati = True
    if recapiti_archiviati:
        # Evita una violazione transitoria dell'indice univoco parziale quando
        # un recapito principale viene sostituito con uno già archiviato.
        db.session.flush()

    recapito = next(
        (
            item for item in persona.recapiti
            if item.tipo == tipo and item.valore_normalizzato == normalizzato
        ),
        None,
    )
    if recapito is None:
        recapito = RecapitoPersona(
            persona=persona,
            tipo=tipo,
            valore=(valore or '').strip(),
            valore_normalizzato=normalizzato,
        )
        db.session.add(recapito)
    else:
        recapito.valore = (valore or '').strip()
        recapito.archiviato_il = None
    recapito.principale = True
    return recapito


def _crea_persona_v2_da_snapshot(nome, telefono='', email='', codice_fiscale=''):
    nome_normalizzato = normalize_patient_name(nome)
    if not nome_normalizzato:
        raise PatientDataValidationError('Il nome del paziente è obbligatorio.')
    persona = Persona(
        nome=nome_normalizzato,
        cognome=None,
        codice_fiscale=normalize_tax_code(codice_fiscale),
        anagrafica_da_verificare=True,
    )
    db.session.add(persona)
    for tipo, valore in (('telefono', telefono), ('email', email)):
        try:
            _imposta_recapito_principale(persona, tipo, valore)
        except PatientDataValidationError:
            # La pratica resta la fotografia storica. Un recapito non valido non
            # deve impedire il salvataggio dell'anagrafica da verificare.
            continue
    return persona


def _aggiorna_persona_v2_da_snapshot(persona, nome='', telefono='', email='', codice_fiscale=''):
    # Serialize incoming changes for the same patient, including pending-review deduplication.
    db.session.query(Persona).filter_by(id=persona.id).with_for_update().first()
    if persona.anagrafica_da_verificare and nome:
        persona.nome = normalize_patient_name(nome)
        persona.cognome = None
    if codice_fiscale:
        persona.codice_fiscale = normalize_tax_code(codice_fiscale)
    for tipo, valore in (('telefono', telefono), ('email', email)):
        if not valore:
            continue
        try:
            queue_patient_contact_review(persona, tipo, valore)
        except PatientDataValidationError:
            continue
    return persona


def queue_patient_contact_review(patient, contact_type, value):
    normalizer = normalize_phone_number if contact_type == 'telefono' else normalize_email_address
    normalized = normalizer(value)
    if normalized is None:
        return
    active = [r for r in patient.recapiti if r.tipo == contact_type and r.archiviato_il is None]
    if any(r.valore_normalizzato == normalized for r in active):
        return
    if not active:
        _imposta_recapito_principale(patient, contact_type, value)
        return
    pending = PatientContactReview.query.filter_by(
        patient_id=patient.id, contact_type=contact_type, normalized_value=normalized, status='pending').first()
    if pending is None:
        db.session.add(PatientContactReview(patient_id=patient.id, contact_type=contact_type,
                                          proposed_value=value.strip(), normalized_value=normalized))


def _possibili_duplicati_persona(persona):
    """Segnala contatti condivisi senza unire automaticamente le persone."""
    contatti = db.select(RecapitoPersona.tipo, RecapitoPersona.valore_normalizzato).where(
        RecapitoPersona.persona_id == persona.id, RecapitoPersona.archiviato_il.is_(None),
    )
    return Persona.query.join(Persona.recapiti).filter(
        Persona.id != persona.id,
        Persona.dati_anonimizzati_il.is_(None),
        Persona.stato == 'attiva',
        RecapitoPersona.archiviato_il.is_(None),
        tuple_(RecapitoPersona.tipo, RecapitoPersona.valore_normalizzato).in_(contatti),
    ).distinct().order_by(Persona.id).all()


def _patient_practices(persona):
    """Return v2 links plus the read-only legacy history mapped by PAZ-A2."""
    records = []
    seen = set()

    def add_record(record_type, record):
        key = (record_type, record.id)
        if key not in seen:
            seen.add(key)
            records.append((record_type, record))

    for record_type, items in (
        ('Appuntamento', Appuntamento.query.filter_by(persona_id=persona.id).all()),
        ('CallSonno', CallSonno.query.filter_by(persona_id=persona.id).all()),
        ('IscrizioneCorso', IscrizioneCorso.query.filter_by(persona_v2_id=persona.id).all()),
    ):
        for record in items:
            add_record(record_type, record)

    if persona.legacy_persona_corso_id:
        for record in IscrizioneCorso.query.filter_by(
            persona_id=persona.legacy_persona_corso_id,
        ).all():
            add_record('IscrizioneCorso', record)
        for link in CollegamentoPersona.query.filter_by(
            persona_id=persona.legacy_persona_corso_id,
        ).all():
            if link.entita_tipo not in {'Appuntamento', 'CallSonno'}:
                continue
            record = _entita_admin(
                link.entita_tipo,
                link.entita_id,
            )
            if record is not None:
                add_record(link.entita_tipo, record)
    return records


def _storico_persona_admin(persona):
    """Restituisce le pratiche v2 e la compatibilità di lettura legacy."""
    storico = []
    for tipo, pratica in _patient_practices(persona):
        titolo = (
            getattr(pratica, 'servizio', None)
            or ('Call sonno' if tipo == 'CallSonno' else None)
            or getattr(pratica, 'corso_titolo', None)
            or _nome_entita_admin(tipo, pratica)
        )
        storico.append({
            'tipo': tipo,
            'id': pratica.id,
            'titolo': titolo,
            'data': getattr(pratica, 'data', None) or getattr(pratica, 'data_corso', '') or '',
            'creato_il': getattr(pratica, 'creato_il', None),
        })
    return sorted(
        storico,
        key=lambda voce: voce['creato_il'] or datetime.min,
        reverse=True,
    )


def _sync_patient_privacy_consent(persona, entita_tipo, entita):
    """Copy practice consent evidence to the Patients 2.0 history."""
    db.session.flush()
    consent = ConsensoPrivacyPaziente.query.filter_by(
        entita_tipo=entita_tipo,
        entita_id=entita.id,
    ).first()
    if consent is None:
        consent = ConsensoPrivacyPaziente(
            persona_v2=persona,
            entita_tipo=entita_tipo,
            entita_id=entita.id,
        )
        db.session.add(consent)
    else:
        consent.persona = None
        consent.persona_v2 = persona
    consent.accettato = bool(getattr(entita, 'consenso_privacy', False))
    consent.accettato_il = (
        getattr(entita, 'creato_il', None) if consent.accettato else None
    )
    return consent


def _patient_privacy_history(persona):
    history = []
    patient_filters = [ConsensoPrivacyPaziente.persona_v2_id == persona.id]
    if persona.legacy_persona_corso_id:
        patient_filters.append(
            ConsensoPrivacyPaziente.persona_id == persona.legacy_persona_corso_id
        )
    consents = ConsensoPrivacyPaziente.query.filter(
        db.or_(*patient_filters)
    ).order_by(
        ConsensoPrivacyPaziente.accettato_il.desc(),
        ConsensoPrivacyPaziente.creato_il.desc(),
    ).all()
    for consent in consents:
        practice = _entita_admin(consent.entita_tipo, consent.entita_id)
        if consent.entita_tipo == 'Appuntamento' and practice:
            title = practice.servizio
            practice_date = f'{practice.data} · ore {practice.ora}'
        elif consent.entita_tipo == 'IscrizioneCorso' and practice:
            title = practice.corso_titolo
            practice_date = practice.data_corso or 'Data non indicata'
        elif consent.entita_tipo == 'CallSonno' and practice:
            title = 'Call sonno'
            practice_date = f'{practice.data} · ore {practice.ora}'
        else:
            title = f'{consent.entita_tipo} #{consent.entita_id}'
            practice_date = 'Pratica non più disponibile'
        notice_time = None
        if consent.entita_tipo == 'IscrizioneCorso' and practice:
            try:
                notice_time = datetime.fromisoformat(practice.extra_dict().get('privacy_notice_provided_at', ''))
            except (TypeError, ValueError):
                pass
        history.append({
            'consent': consent,
            'title': title,
            'practice_date': practice_date,
            'practice_available': practice is not None,
            'notice_provided_at': notice_time,
        })
    return history


def _ensure_patient_for_confirmed_practice(practice, entity_type):
    """Link the patient and consent evidence shared by appointments and sleep calls."""
    patient = practice.persona_v2
    created = patient is None
    if created:
        patient = _crea_persona_v2_da_snapshot(practice.nome, practice.telefono, practice.email)
        practice.persona_v2 = patient
    _sync_patient_privacy_consent(patient, entity_type, practice)
    return patient, created


def _ensure_patient_for_appointment(appointment):
    """Create and link a patient only when an appointment is confirmed."""
    return _ensure_patient_for_confirmed_practice(appointment, 'Appuntamento')


def _ensure_patient_for_sleep_call(call):
    """Create and link a Patients 2.0 record when the sleep call is confirmed."""
    return _ensure_patient_for_confirmed_practice(call, 'CallSonno')


def _ensure_patient_for_course_registration(registration):
    """Create or link the primary registrant when they enter the patient list."""
    if registration.persona_v2:
        _sync_patient_privacy_consent(
            registration.persona_v2,
            'IscrizioneCorso',
            registration,
        )
        return registration.persona_v2, False

    existing_patient = _persona_v2_da_codice_fiscale(
        codice_fiscale=registration.codice_fiscale,
    )
    if existing_patient:
        patient = _aggiorna_persona_v2_da_snapshot(
            existing_patient,
            nome=registration.nome,
            telefono=registration.telefono,
            email=registration.email or '',
            codice_fiscale=registration.codice_fiscale,
        )
    else:
        patient = _crea_persona_v2_da_snapshot(
            registration.nome,
            registration.telefono,
            registration.email or '',
            registration.codice_fiscale,
        )
    registration.persona_v2 = patient
    _sync_patient_privacy_consent(patient, 'IscrizioneCorso', registration)
    return patient, existing_patient is None


def _audit_automatic_patient_link(entity_type, entity_id, patient, patient_created,
                                  creation_action):
    registra_modifica(
        'collegamento_paziente_automatico',
        entity_type,
        entity_id,
        {'persona_v2_id': patient.id, 'nuova_anagrafica': patient_created},
    )
    if patient_created:
        registra_modifica(
            creation_action,
            'Persona',
            patient.id,
            {'tipo_pratica': entity_type, 'pratica_id': entity_id},
        )


def _audit_automatic_course_patient_link(registration, patient, patient_created,
                                         creation_action):
    _audit_automatic_patient_link(
        'IscrizioneCorso',
        registration.id,
        patient,
        patient_created,
        creation_action,
    )


def read_course_guests(kind, count):
    guests = []
    if kind not in ('bls-d', 'baby-first-aid'):
        return guests
    for number in range(2, count + 1):
        prefix = f'person_{number}_'
        email = request.form.get(prefix + 'email', '').strip()
        name = request.form.get(prefix + 'name', '').strip()
        if len(name) > 100 or (email and not _email_valida(email)):
            raise ValueError(f'Controlla i dati del partecipante {number}.')
        guest = dict(email=email, name=name or f'Partecipante {number}')
        if kind == 'bls-d':
            values = {field: request.form.get(prefix + field, '') for field in ['academy_' + key for key, _, _ in ACADEMY_FIELDS]}
            academy = participant_details(values)
            tax_code = request.form.get(prefix + 'tax_code', '').strip()
            name = academy['first_name'] + ' ' + academy['last_name']
            phone = request.form.get(prefix + 'phone', '').strip()
            if not _telefono_valido(phone) or not email or not tax_code or len(tax_code) > 32 or len(name) > 100:
                raise ValueError(f'Completa i dati e l’email del partecipante {number}.')
            guest.update(academy=academy, tax_code=tax_code, name=name, phone=phone)
        guests.append(guest)
    return guests


def confirm_group_members(registration, extra):
    guests = extra.pop('guests', [])
    if not guests:
        return []
    members = []
    individual_quote = catalog.catalog_quote(registration.corso_tipo)
    for guest in guests:
        details = {key: value for key, value in extra.items() if key.startswith('condizioni_corso_')}
        details.update(group_booking_id=registration.id, offer_quote=individual_quote, balance_cents=individual_quote['balance_cents'])
        if 'academy' in guest:
            details['academy'] = guest['academy']
        child = IscrizioneCorso(corso=registration.corso, corso_tipo=registration.corso_tipo,
            corso_titolo=registration.corso_titolo, data_corso=registration.data_corso, nome=guest['name'],
            email=guest['email'] or None, telefono=guest.get('phone', registration.telefono), codice_fiscale=guest.get('tax_code', ''),
            stato='Confermato', posti=1, posti_richiesti=1, partecipazione='Iscrizione individuale',
            dati_extra=json.dumps(details, ensure_ascii=False))
        db.session.add(child)
        members.append(child)
    registration.posti = registration.posti_richiesti = 1
    extra['balance_cents'] = individual_quote['balance_cents']
    return members


def prepare_paid_course_registration(registration, payment):
    """Persist the paid enrollment and patient link in the payment transaction."""
    patient, created = _ensure_patient_for_course_registration(registration)
    extra = registration.extra_dict()
    members = confirm_group_members(registration, extra)
    extra['nexi_payment'] = {
        'status': 'paid', 'order_id': payment.order_id,
        'environment': getattr(payment, 'environment', 'sandbox'),
        'paid_cents': payment.amount_cents, 'confirmed_at': utc_now().isoformat(),
        'email_status': 'pending',
    }
    if extra.get('weaning_family'):
        extra['weaning_family']['paid_cents'] = payment.amount_cents
        extra['weaning_family']['deposit_paid_cents'] = min(payment.amount_cents, extra['weaning_family']['quote']['due_cents'])
        extra['balance_cents'] = max(extra['weaning_family']['quote']['total_cents'] - payment.amount_cents, 0)
    registration.dati_extra = json.dumps(extra, ensure_ascii=False)
    registration.stato = 'Confermato'
    registration.scadenza_gestione = None
    return patient, created, members


def send_paid_course_confirmation(registration, payment, context):
    """Send once, after commit; delivery errors never undo a paid enrollment."""
    patient, created, members = context
    _audit_automatic_course_patient_link(
        registration, patient, created, 'creazione_anagrafica_da_acconto',
    )
    sent = invia_email_conferma_iscrizione_corso(registration)
    for member in members:
        if member.corso_tipo == 'bls-d':
            invia_email_conferma_iscrizione_corso(member)
    extra = registration.extra_dict()
    extra['nexi_payment']['email_status'] = 'sent' if sent is True else 'failed'
    registration.dati_extra = json.dumps(extra, ensure_ascii=False)
    db.session.commit()
    if sent is not True:
        registra_evento('nexi_course_sandbox', 'errore',
                        'Iscrizione e acconto confermati; email al partecipante da reinviare.',
                        'IscrizioneCorso', registration.id, {'order_id': payment.order_id})


def _slugify(value):
    value = (value or '').strip().lower()
    value = re.sub(r'[^a-z0-9]+', '-', value)
    value = value.strip('-')
    return value or f'percorso-{secrets.token_hex(4)}'


def _slug_unico_percorso(base_slug):
    slug = _slugify(base_slug)
    candidate = slug
    counter = 2
    while PercorsoAccompagnamento.query.filter_by(slug=candidate).first():
        candidate = f'{slug}-{counter}'
        counter += 1
    return candidate


def _incontri_percorso(percorso):
    return sorted(
        [incontro for incontro in percorso.incontri if incontro.archiviato_il is None],
        key=lambda incontro: (incontro.numero or 0, incontro.data or '', incontro.ora or ''),
    )


def _iscrizioni_percorso(percorso):
    return IscrizioneCorso.query.filter(
        IscrizioneCorso.percorso_accompagnamento_id == percorso.id,
        IscrizioneCorso.stato != 'Annullato'
    ).order_by(IscrizioneCorso.creato_il.desc()).all()


def _riepilogo_date_percorso(percorso):
    righe = []
    for incontro in _incontri_percorso(percorso):
        data = _formatta_data_corso(incontro.data)
        ora = f' ore {incontro.ora}' if incontro.ora else ''
        luogo_testo = ' - Studio infermieristico'
        righe.append(
            f'{incontro.numero}. {data}{ora} - {incontro.professionista}: {incontro.tema}{luogo_testo}'
        )
    return righe


def _panoramica_percorsi_accompagnamento(percorsi):
    panoramica = []
    for percorso in percorsi:
        iscrizioni = _iscrizioni_percorso(percorso)
        incontri = _incontri_percorso(percorso)
        capienza = percorso.capienza_coppie
        posti_liberi = None if capienza is None else max(capienza - len(iscrizioni), 0)
        panoramica.append({
            'percorso': percorso,
            'iscrizioni': iscrizioni,
            'incontri': incontri,
            'iscritti_count': len(iscrizioni),
            'incontri_count': len(incontri),
            'capienza': capienza,
            'posti_liberi': posti_liberi,
        })
    return panoramica


def _presenze_per_percorso(percorso, iscrizioni=None, incontri=None):
    iscrizioni = iscrizioni if iscrizioni is not None else _iscrizioni_percorso(percorso)
    incontri = incontri if incontri is not None else _incontri_percorso(percorso)
    iscrizione_ids = [iscrizione.id for iscrizione in iscrizioni]
    incontro_ids = [incontro.id for incontro in incontri]
    presenze = {}
    if iscrizione_ids and incontro_ids:
        righe = PresenzaAccompagnamento.query.filter(
            PresenzaAccompagnamento.iscrizione_id.in_(iscrizione_ids),
            PresenzaAccompagnamento.incontro_id.in_(incontro_ids)
        ).all()
        presenze = {(p.iscrizione_id, p.incontro_id): p for p in righe}
    return presenze


def _escape_pdf_text(value):
    testo = str(value or '')
    return testo.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')


def _crea_pdf_testuale(titolo, righe):
    righe_pdf = [titolo, '']
    for riga in righe:
        testo = str(riga)
        if not testo:
            righe_pdf.append('')
            continue
        righe_pdf.extend(textwrap.wrap(testo, width=86, break_long_words=False) or [''])
    righe_per_pagina = 42
    pagine = [righe_pdf[i:i + righe_per_pagina] for i in range(0, len(righe_pdf), righe_per_pagina)] or [[]]
    objects = [
        b'<< /Type /Catalog /Pages 2 0 R >>',
        None,
        b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
    ]
    page_ids = []
    for pagina in pagine:
        page_id = len(objects) + 1
        content_id = page_id + 1
        page_ids.append(page_id)
        commands = ['BT', '/F1 11 Tf', '50 800 Td', '14 TL']
        for riga in pagina:
            commands.append(f'({_escape_pdf_text(riga)}) Tj')
            commands.append('T*')
        commands.append('ET')
        content = '\n'.join(commands).encode('latin-1', 'replace')
        objects.append(f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R >> >> /Contents {content_id} 0 R >>'.encode('latin-1'))
        objects.append(f'<< /Length {len(content)} >>\nstream\n'.encode('latin-1') + content + b'\nendstream')

    kids = ' '.join(f'{page_id} 0 R' for page_id in page_ids)
    objects[1] = f'<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>'.encode('latin-1')

    pdf = bytearray(b'%PDF-1.4\n')
    offsets = [0]
    for index, obj in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf.extend(f'{index} 0 obj\n'.encode('latin-1'))
        pdf.extend(obj)
        pdf.extend(b'\nendobj\n')
    xref_offset = len(pdf)
    pdf.extend(f'xref\n0 {len(objects) + 1}\n'.encode('latin-1'))
    pdf.extend(b'0000000000 65535 f \n')
    for offset in offsets[1:]:
        pdf.extend(f'{offset:010d} 00000 n \n'.encode('latin-1'))
    pdf.extend(
        f'trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF'.encode('latin-1')
    )
    return bytes(pdf)


def _formatta_data_corso(data_iso):
    try:
        return datetime.strptime(data_iso, '%Y-%m-%d').strftime('%d/%m/%Y')
    except (TypeError, ValueError):
        return data_iso or 'Data da definire'


def _etichetta_data_corso(corso):
    parti = [_formatta_data_corso(corso.data)]
    if corso.ora:
        parti.append(f'ore {corso.ora}')
    if corso.luogo:
        parti.append(corso.luogo)
    return ' - '.join(parti)


def _etichetta_data_e_ora_corso(corso):
    parti = [_formatta_data_corso(corso.data)]
    if corso.ora:
        parti.append(f'ore {corso.ora}')
    return ' - '.join(parti)


def _opzioni_date_corso(corso_tipo):
    oggi = local_today().strftime('%Y-%m-%d')
    corsi = Corso.query.filter(
        Corso.tipo == corso_tipo,
        Corso.data >= oggi,
        Corso.stato == 'Aperto'
    ).order_by(Corso.data, Corso.ora).all()
    opzioni = []
    for corso in corsi:
        seat_limit = online_seat_limit(corso)
        posti_disponibili = seat_limit is None or seat_limit > 0
        data_label = _etichetta_data_e_ora_corso(corso)
        etichetta_completa = _etichetta_data_corso(corso)
        opzioni.append({
            'value': str(corso.id),
            'weaning': corso.weaning,
            'corso_id': corso.id,
            'label': (
                etichetta_completa
                if posti_disponibili
                else f'{etichetta_completa} · lista d’attesa'
            ),
            'date_label': (
                data_label
                if posti_disponibili
                else f'{data_label} · lista d’attesa'
            ),
            'location': corso.luogo or 'Sede da definire',
            'posti_disponibili': posti_disponibili,
            'seat_limit': seat_limit,
            'questionnaire_deadline': questionnaire_deadline(corso).strftime('%d/%m/%Y alle %H:%M') if corso.tipo == 'incontro-sonno' else None,
            'payment_quote': quote_for_edition(corso),
        })
    return opzioni


def _corso_iscrivibile_con_date(corso_tipo):
    corso = dict(CORSI_ISCRIVIBILI[corso_tipo])
    corso['data_options'] = [] if showcase_enabled() else _opzioni_date_corso(corso_tipo)
    corso['weaning_only'] = bool(request.view_args and request.view_args.get('corso_tipo') == 'svezzamento')
    if corso['weaning_only']:
        corso['titolo'] = 'Laboratorio di svezzamento'
        corso['data_options'] = [
            option for option in corso['data_options']
            if option['weaning'] and option['posti_disponibili']
        ]
    corso['price_description'] = catalog.PRICES.get('svezzamento' if corso['weaning_only'] else corso_tipo)
    if corso_tipo in ('baby-first-aid', 'bls-d', 'incontro-sonno'):
        maximum = 2 if corso_tipo == 'incontro-sonno' else catalog.CAPACITY[corso_tipo]
        corso['group_quotes'] = [catalog.catalog_quote(corso_tipo, n) for n in range(1, maximum + 1)]
    corso['has_open_dates'] = len(corso['data_options']) > 0
    corso['interest_topic'] = 'svezzamento' if corso['weaning_only'] else COURSE_INTEREST_TOPIC_BY_TYPE[corso_tipo]
    corso['lab_updates_consent_text'] = LAB_UPDATES_CONSENT_TEXT
    corso['photo_consent_text'] = COURSE_PHOTO_CONSENT_TEXT
    corso['nexi_only'] = nexi_only_mode() and corso_tipo != 'accompagnamento-nascita'
    corso['nexi_ready'] = checkout_ready()
    corso['sandbox_payment_available'] = (
        not showcase_enabled() and corso_tipo == 'disostruzione-pediatrica' and course_payment_sandbox['ready']()
    )
    return corso


def _luogo_corso_per_modulo(corso, form_data):
    valore_selezionato = str(form_data.get('data_corso', '') or '')
    for option in corso['data_options']:
        if option['value'] == valore_selezionato:
            return option['location']
    return ''


def _slug_pubblico_corso(corso_tipo):
    return CORSI_SLUG_PUBBLICI.get(corso_tipo, corso_tipo)


def _render_iscrizione_con_errore(corso_tipo, messaggio, campo=None):
    flash(messaggio, 'error')
    corso = _corso_iscrivibile_con_date(corso_tipo)
    return render_template(
        'iscrizione_corso.html',
        corso_tipo=corso_tipo,
        corso_slug='svezzamento' if corso['weaning_only'] else _slug_pubblico_corso(corso_tipo),
        corso=corso,
        form_data=request.form,
        form_error_field=campo,
        selected_course_location=_luogo_corso_per_modulo(corso, request.form),
    )


def _render_richiesta_azienda_error(messaggio):
    flash(messaggio, 'error')
    return render_template(
        'richiesta_azienda.html',
        tipi_organizzazione=TIPI_ORGANIZZAZIONE,
        corsi_azienda=FORMAZIONE_AZIENDA_TIPI,
        sedi_azienda=SEDI_AZIENDA,
        form_data=request.form,
    )


@app.route('/aziende-e-gruppi', methods=['GET', 'POST'])
@limiter.limit('5 per minute', methods=['POST'])
def richiesta_azienda():
    """Raccoglie richieste organizzative senza usare il modulo individuale."""
    if request.method == 'POST':
        token = session.pop('_csrf_token', None)
        if not token or token != request.form.get('_csrf_token'):
            return _render_richiesta_azienda_error('Richiesta non valida. Riprova.')

        organizzazione = request.form.get('organizzazione', '').strip()
        referente = request.form.get('referente', '').strip()
        telefono = request.form.get('telefono', '').strip()
        email = request.form.get('email', '').strip()
        tipo_organizzazione = request.form.get('tipo_organizzazione', '').strip()
        corso_tipo = request.form.get('corso_tipo', '').strip()
        sede_preferita = request.form.get('sede_preferita', '').strip()
        periodo_preferito = request.form.get('periodo_preferito', '').strip()
        note = request.form.get('note', '').strip()
        partecipanti_raw = request.form.get('partecipanti_stimati', '').strip()
        partecipanti = int(partecipanti_raw) if partecipanti_raw.isdigit() else None

        if not organizzazione or len(organizzazione) > 160:
            return _render_richiesta_azienda_error('Inserisci il nome dell’azienda o del gruppo.')
        if not referente or len(referente) > 100:
            return _render_richiesta_azienda_error('Inserisci il nome del referente.')
        if not _telefono_valido(telefono):
            return _render_richiesta_azienda_error('Inserisci un numero di telefono valido.')
        if not _email_valida(email):
            return _render_richiesta_azienda_error('Inserisci un indirizzo email valido.')
        if tipo_organizzazione not in TIPI_ORGANIZZAZIONE:
            return _render_richiesta_azienda_error('Seleziona il tipo di organizzazione.')
        if corso_tipo not in FORMAZIONE_AZIENDA_TIPI:
            return _render_richiesta_azienda_error('Seleziona il corso o il progetto da valutare.')
        if sede_preferita not in SEDI_AZIENDA:
            return _render_richiesta_azienda_error('Seleziona una preferenza per la sede.')
        if partecipanti_raw and (partecipanti is None or not 2 <= partecipanti <= 500):
            return _render_richiesta_azienda_error('Indica un numero stimato di partecipanti tra 2 e 500.')
        if len(periodo_preferito) > 160 or len(note) > 2000:
            return _render_richiesta_azienda_error('Riduci la lunghezza del periodo o delle note.')
        if not _checkbox_checked('consenso_privacy'):
            return _render_richiesta_azienda_error('Devi dichiarare di aver letto l’informativa privacy.')

        scadenza = prossima_scadenza_lavorativa()
        nuova = RichiestaAzienda(
            organizzazione=organizzazione,
            referente=referente,
            telefono=telefono,
            email=email,
            tipo_organizzazione=tipo_organizzazione,
            corso_tipo=corso_tipo,
            partecipanti_stimati=partecipanti,
            sede_preferita=sede_preferita,
            periodo_preferito=periodo_preferito,
            note=note,
            consenso_privacy=True,
            scadenza_gestione=scadenza,
        )
        db.session.add(nuova)
        db.session.flush()
        db.session.add(AttivitaAdmin(
            titolo=f'Qualificare richiesta · {organizzazione}',
            scadenza=scadenza,
            entita_tipo='RichiestaAzienda',
            entita_id=nuova.id,
            note='Verificare obiettivo, partecipanti, sede e periodo prima della proposta.',
        ))
        db.session.commit()
        invia_email_richiesta_azienda(nuova)
        return redirect(url_for('richiesta_azienda_conferma'))

    return render_template(
        'richiesta_azienda.html',
        tipi_organizzazione=TIPI_ORGANIZZAZIONE,
        corsi_azienda=FORMAZIONE_AZIENDA_TIPI,
        sedi_azienda=SEDI_AZIENDA,
        form_data={},
    )


@app.route('/aziende-e-gruppi/conferma')
def richiesta_azienda_conferma():
    return render_template('conferma_richiesta_azienda.html')


def interest_topics():
    if showcase_enabled():
        return COURSE_INTEREST_TOPICS
    return {**COURSE_INTEREST_TOPICS, **{key: {'label': catalog.NAMES[key], 'course_type': key} for key in ('baby-first-aid', 'incontro-sonno')}, 'svezzamento': {'label': 'Laboratorio di svezzamento', 'course_type': 'laboratorio-infanzia'}}


def _render_course_interest_error(message):
    flash(message, 'error')
    return render_template(
        'interesse_corsi.html',
        topics=interest_topics(),
        form_data=request.form,
    )


@app.route('/iscrizione-corsi/interesse', methods=['GET', 'POST'])
@limiter.limit('5 per minute', methods=['POST'])
def course_interest():
    return _handle_course_interest()


def _handle_course_interest(topic_key=None):
    if request.method == 'POST':
        token = session.pop('_csrf_token', None)
        if not token or token != request.form.get('_csrf_token'):
            return _render_course_interest_error('Richiesta non valida. Riprova.')

        name = request.form.get('nome', '').strip()
        phone = request.form.get('telefono', '').strip()
        email = request.form.get('email', '').strip()
        topic_key = topic_key or request.form.get('tematica', '').strip()
        notes = request.form.get('note', '').strip()
        privacy_consent = _checkbox_checked('consenso_privacy')
        topic = interest_topics().get(topic_key)

        if not name or len(name) > 100:
            return _render_course_interest_error('Inserisci nome e cognome.')
        if not phone or not _telefono_valido(phone):
            return _render_course_interest_error('Inserisci un numero di telefono valido.')
        if email and not _email_valida(email):
            return _render_course_interest_error('Inserisci un indirizzo email valido.')
        if not topic:
            return _render_course_interest_error('Seleziona il corso o la tematica che ti interessa.')
        if len(notes) > 2000:
            return _render_course_interest_error('Le note sono troppo lunghe.')
        if not privacy_consent:
            return _render_course_interest_error('Devi dichiarare di aver letto l’informativa privacy.')

        interest = IscrizioneCorso(
            corso_id=None,
            corso_tipo=topic['course_type'],
            corso_titolo=topic['label'],
            nome=name,
            telefono=phone,
            email=email,
            codice_fiscale='',
            data_corso='Da ricontattare per prossime date',
            partecipazione=None,
            note=notes,
            dati_extra=json.dumps({
                'richiesta_prossime_date': True,
                'tematica_interesse': topic_key,
            }, ensure_ascii=False),
            tipo_richiesta='ricontatto',
            posti=0,
            consenso_privacy=privacy_consent,
            consenso_immagini=False,
            scadenza_gestione=prossima_scadenza_lavorativa(),
            posti_richiesti=0,
        )
        db.session.add(interest)
        db.session.commit()
        invia_email_alert_nuova_iscrizione(interest)
        return redirect(url_for('course_interest_confirmation'))

    topic_key = request.args.get('tematica', '').strip()
    form_data = {'tematica': topic_key} if topic_key in interest_topics() else {}
    return render_template(
        'interesse_corsi.html',
        topics=interest_topics(),
        form_data=form_data,
    )


@app.route('/iscrizione-corsi/interesse/conferma')
def course_interest_confirmation():
    return render_template('conferma_interesse_corsi.html')


@app.route('/iscrizione-corsi/<corso_tipo>', methods=['GET', 'POST'])
@limiter.limit("5 per minute", methods=['POST'])
def iscrizione_corso(corso_tipo):
    if showcase_enabled() and corso_tipo in ('baby-first-aid', 'incontro-sonno'):
        abort(404)
    if corso_tipo == 'svezzamento':
        if showcase_enabled():
            abort(404)
        corso_tipo = 'laboratorio-infanzia'
    if corso_tipo == 'bls-d':
        return redirect(
            url_for('iscrizione_corso', corso_tipo='blsd'),
            code=308 if request.method == 'POST' else 301,
        )

    corso_tipo = next(
        (tipo for tipo, slug in CORSI_SLUG_PUBBLICI.items() if slug == corso_tipo),
        corso_tipo,
    )
    if corso_tipo not in CORSI_ISCRIVIBILI:
        abort(404)

    corso = _corso_iscrivibile_con_date(corso_tipo)
    if request.method == 'POST':
        if not corso['has_open_dates']:
            # Old open pages must not collect enrollment data for a callback.
            return _handle_course_interest(corso['interest_topic'])
        token = session.pop('_csrf_token', None)
        if not token or token != request.form.get('_csrf_token'):
            return _render_iscrizione_con_errore(corso_tipo, 'Richiesta non valida. Riprova.')

        sandbox_payment_requested = request.form.get('payment_method') == 'nexi_sandbox'
        if sandbox_payment_requested and not corso['sandbox_payment_available']:
            return _render_iscrizione_con_errore(corso_tipo, 'Il pagamento di prova Nexi non è disponibile.')
        if corso['sandbox_payment_available']:
            sandbox_payment_requested = True

        nome = request.form.get('nome', '').strip()
        telefono = request.form.get('telefono', '').strip()
        email = request.form.get('email', '').strip()
        codice_fiscale = request.form.get('codice_fiscale', '').strip()
        nome_bambino = request.form.get('nome_bambino', '').strip()
        eta_bambino = request.form.get('eta_bambino', '').strip()
        lab_updates_requested = (
            corso_tipo == 'disostruzione-pediatrica' and _checkbox_checked('lab_updates_consent')
        )
        if corso_tipo == 'disostruzione-pediatrica':
            nome_bambino = ''
            if not lab_updates_requested:
                eta_bambino = ''
        extra = {}
        data_corso_id = request.form.get('data_corso', '').strip()
        opzioni_date = {option['value']: option for option in corso['data_options']}
        if data_corso_id not in opzioni_date:
            return _render_iscrizione_con_errore(
                corso_tipo,
                'Seleziona una data disponibile tra quelle aperte.',
                'data_corso',
            )
        data_scelta = opzioni_date[data_corso_id]
        corso_id = data_scelta['corso_id']
        data_corso = data_scelta['label']
        partecipazione = request.form.get('partecipazione', '').strip()
        consenso_privacy = _checkbox_checked('consenso_privacy')
        condizioni_corso_accettate = _checkbox_checked('condizioni_corso')
        consenso_dati_gravidanza = _checkbox_checked('consenso_dati_gravidanza')
        if corso_tipo == 'disostruzione-pediatrica':
            consenso_dati_gravidanza = False
        tipo_richiesta = 'open_day' if corso_tipo == 'accompagnamento-nascita' else 'richiesta_iscrizione'

        if corso_tipo == 'bls-d':
            try:
                extra['academy'] = participant_details(request.form)
            except ValueError as error:
                return _render_iscrizione_con_errore(corso_tipo, str(error))
            nome = extra['academy']['first_name'] + ' ' + extra['academy']['last_name']
        if not nome or len(nome) > 100:
            return _render_iscrizione_con_errore(corso_tipo, 'Inserisci nome e cognome.', 'nome')
        if corso_tipo != 'accompagnamento-nascita' and (not codice_fiscale or len(codice_fiscale) > 32):
            return _render_iscrizione_con_errore(corso_tipo, 'Inserisci il codice fiscale.', 'codice_fiscale')
        if not telefono or not _telefono_valido(telefono):
            return _render_iscrizione_con_errore(corso_tipo, 'Inserisci un numero di telefono valido.', 'telefono')
        if not email:
            return _render_iscrizione_con_errore(
                corso_tipo,
                'Inserisci un indirizzo email: verrà usato per comunicarti la conferma del posto.',
                'email',
            )
        if not _email_valida(email):
            return _render_iscrizione_con_errore(corso_tipo, 'Inserisci un indirizzo email valido.', 'email')
        if len(nome_bambino) > 100:
            return _render_iscrizione_con_errore(corso_tipo, 'Il nome del bambino è troppo lungo.', 'nome_bambino')
        if len(eta_bambino) > 40:
            return _render_iscrizione_con_errore(corso_tipo, 'L\'età del bambino è troppo lunga.', 'eta_bambino')
        if not consenso_privacy:
            return _render_iscrizione_con_errore(corso_tipo, 'Devi dichiarare di aver letto l’informativa privacy.', 'consenso_privacy')
        if not condizioni_corso_accettate:
            return _render_iscrizione_con_errore(
                corso_tipo,
                'Devi dichiarare di aver letto e accettato le Condizioni di iscrizione ai corsi.',
                'condizioni_corso',
            )
        if nome_bambino:
            extra['nome_bambino'] = nome_bambino
        if eta_bambino:
            extra['eta_bambino'] = eta_bambino

        if corso_tipo == 'bls-d':
            if partecipazione not in corso['partecipazione_options']:
                return _render_iscrizione_con_errore(corso_tipo, 'Seleziona il tipo di partecipazione.', 'partecipazione')

        elif corso_tipo == 'disostruzione-pediatrica':
            if partecipazione not in corso['partecipazione_options']:
                return _render_iscrizione_con_errore(corso_tipo, 'Seleziona se partecipi da solo/a o in coppia.', 'partecipazione')
            partecipazione_coppia = partecipazione == 'Coppia 60 euro'
            nome_secondo = request.form.get('nome_secondo_partecipante', '').strip() if partecipazione_coppia else ''
            cf_secondo = request.form.get('codice_fiscale_secondo_partecipante', '').strip() if partecipazione_coppia else ''
            if partecipazione_coppia and (not nome_secondo or len(nome_secondo) > 100):
                return _render_iscrizione_con_errore(
                    corso_tipo,
                    'Per la partecipazione in coppia inserisci il nome del secondo partecipante.',
                    'nome_secondo_partecipante',
                )
            if len(cf_secondo) > 32:
                return _render_iscrizione_con_errore(
                    corso_tipo,
                    'Il codice fiscale del secondo partecipante è troppo lungo.',
                    'codice_fiscale_secondo_partecipante',
                )

            extra = {
                **extra,
                'nome_secondo_partecipante': nome_secondo,
                'codice_fiscale_secondo_partecipante': cf_secondo,
                'privacy_notice_version': VERSIONE_INFORMATIVA_PRIVACY,
                'privacy_notice_provided_at': utc_now().isoformat(),
                'privacy_notice_acknowledged': True,
                'privacy_legal_basis': 'contract',
                'course_conditions_acceptance': 'terms_and_privacy_notice',
                'lab_updates_consent': {
                    'accepted': lab_updates_requested,
                    'accepted_at': utc_now().isoformat() if lab_updates_requested else None,
                    'notice_version': VERSIONE_INFORMATIVA_PRIVACY,
                    'channels': ['email', 'whatsapp'] if lab_updates_requested else [],
                    'text': LAB_UPDATES_CONSENT_TEXT,
                },
            }

        elif corso_tipo == 'accompagnamento-nascita':
            try:
                due_date = date.fromisoformat(request.form.get('data_presunta_parto', ''))
                if due_date < local_today():
                    raise ValueError()
            except ValueError:
                return _render_iscrizione_con_errore(corso_tipo, 'Inserisci una data presunta del parto valida.', 'data_presunta_parto')
            if not consenso_dati_gravidanza:
                return _render_iscrizione_con_errore(corso_tipo,
                    'Per procedere serve il consenso esplicito al trattamento dei dati della gravidanza richiesti.',
                    'consenso_dati_gravidanza')
            if request.form.get('partner_presente') not in ('Si', 'No'):
                return _render_iscrizione_con_errore(corso_tipo, 'Indica se partecipa un accompagnatore.', 'partner_presente')
            partner = request.form.get('nome_partner', '').strip()
            if len(partner) > 100:
                return _render_iscrizione_con_errore(corso_tipo, 'Il nome dell’accompagnatore è troppo lungo.', 'nome_partner')
            codice_fiscale = ''
            partecipazione = 'Un posto famiglia'
            extra = dict(data_presunta_parto=due_date.isoformat(),
                partner_presente=request.form['partner_presente'],
                nome_partner=partner if request.form['partner_presente'] == 'Si' else '',
                privacy_notice_version=VERSIONE_INFORMATIVA_PRIVACY,
                privacy_notice_acknowledged=True,
                pregnancy_consent_text='Acconsento esplicitamente al trattamento della data presunta del parto per organizzare l’open day.')

        elif corso_tipo == 'laboratorio-infanzia':
            if partecipazione not in corso['partecipazione_options']:
                return _render_iscrizione_con_errore(corso_tipo, 'Seleziona il tipo di partecipazione.', 'partecipazione')
            if not data_scelta['weaning'] and request.form.get('conferma_finale') != 'on':
                return _render_iscrizione_con_errore(corso_tipo, 'Devi confermare la richiesta di iscrizione al laboratorio.', 'conferma_finale')

        try:
            billing = None if tipo_richiesta == 'open_day' else read_billing_details(request.form)
        except BillingError as error:
            return _render_iscrizione_con_errore(corso_tipo, str(error), error.field)

        terms = current_course_document('svezzamento' if data_scelta['weaning'] else corso_tipo)
        extra['condizioni_corso_documento'] = terms['key']
        extra['condizioni_corso_versione'] = terms['version']
        extra['condizioni_corso_accettate_il'] = utc_now().isoformat()
        extra['condizioni_corso_testo'] = '\n\n'.join([terms['title'] + ' — versione ' + terms['version'], *(heading + '\n' + '\n'.join(lines) for heading, lines in terms['sections'])])

        posti_richiesti = 1 if tipo_richiesta == 'open_day' else _posti_iscrizione_da_partecipazione(partecipazione)
        corso_selezionato = Corso.query.filter_by(id=corso_id).with_for_update().first()
        if (not corso_selezionato or corso_selezionato.stato != 'Aperto' or corso_selezionato.tipo != corso_tipo
                or corso_selezionato.archiviato_il or corso_selezionato.data < local_today().isoformat()):
            db.session.rollback()
            return _render_iscrizione_con_errore(
                corso_tipo,
                'La data scelta non è più aperta. Seleziona un’altra edizione.',
                'data_corso',
            )
        if corso_selezionato.weaning:
            try:
                extra['weaning'] = weaning_details(request.form, utc_now())
            except ValueError as error:
                return _render_iscrizione_con_errore(corso_tipo, str(error))
        people = posti_richiesti
        kind = catalog.edition_key(corso_selezionato)
        if kind in ('svezzamento', 'baby-first-aid', 'incontro-sonno', 'bls-d'):
            count_key = 'weaning_adults' if kind == 'svezzamento' else 'adult_count'
            try:
                people = int(request.form.get(count_key, '1'))
                children = extra['weaning']['child_count'] if kind == 'svezzamento' else 1
                if not catalog.catalog_quote(kind, people, children=children):
                    raise ValueError('Verifica il numero dei partecipanti.')
                guests = read_course_guests(kind, people)
            except ValueError as error:
                return _render_iscrizione_con_errore(corso_tipo, str(error) or 'Numero di partecipanti non valido.')
            extra['adult_count'] = people
            if guests:
                extra['guests'] = guests
            posti_richiesti = people if kind in ('baby-first-aid', 'bls-d') else 1
            if kind == 'svezzamento':
                posti_richiesti = children
        if kind == 'disostruzione-pediatrica' and people == 2:
            second_email = request.form.get('second_email', '').strip()
            if second_email and not _email_valida(second_email):
                return _render_iscrizione_con_errore(corso_tipo, 'Verifica la seconda email.')
            extra['second_email'] = second_email
        if kind in catalog.NAMES:
            extra['privacy_notice_version'] = VERSIONE_INFORMATIVA_PRIVACY
            extra['privacy_notice_acknowledged'] = True
            extra['offer_quote'] = catalog.catalog_quote(kind, people, children=posti_richiesti if kind == 'svezzamento' else 1)
            if kind == 'svezzamento':
                extra['weaning_family'] = new_family(extra['weaning'], extra['offer_quote'])
                extra['balance_cents'] = extra['offer_quote']['total_cents']
        in_lista_attesa = not _corso_accetta_prenotazione_online(
            corso_selezionato,
            posti_richiesti,
        )

        if sandbox_payment_requested and not in_lista_attesa:
            extra['nexi_deposit'] = deposit_quote(partecipazione)

        if corso['nexi_only'] and not in_lista_attesa:
            quote = quote_for_edition(corso_selezionato, partecipazione, people,
                                      children=posti_richiesti if kind == 'svezzamento' else 1)
            if not checkout_ready() or not quote:
                db.session.rollback()
                return _render_iscrizione_con_errore(corso_tipo,
                    'Il pagamento Nexi non è ancora disponibile per questa edizione. Contatta lo studio; nessun posto è stato riservato.')
            extra['nexi_quote'] = quote

        iscrizione = IscrizioneCorso(
            billing_details=billing,
            corso_id=corso_id,
            corso_tipo=corso_tipo,
            corso_titolo=corso['titolo'],
            nome=nome,
            telefono=telefono,
            email=email,
            codice_fiscale=codice_fiscale,
            data_corso=data_corso,
            partecipazione=partecipazione,
            note=request.form.get('note', '').strip(),
            dati_extra=json.dumps(extra, ensure_ascii=False),
            tipo_richiesta=tipo_richiesta,
            posti=0 if in_lista_attesa else posti_richiesti,
            posti_richiesti=posti_richiesti,
            scadenza_gestione=prossima_scadenza_lavorativa(),
            consenso_privacy=consenso_privacy and corso_tipo != 'disostruzione-pediatrica',
            consenso_immagini=False,
            consenso_dati_gravidanza=consenso_dati_gravidanza,
            consenso_dati_gravidanza_il=(utc_now() if consenso_dati_gravidanza else None),
            stato='Lista attesa' if in_lista_attesa else ('Confermato' if tipo_richiesta == 'open_day' else 'Nuova'),
            token_lista_attesa=secrets.token_urlsafe(48) if in_lista_attesa or tipo_richiesta == 'open_day' else None,
        )
        db.session.add(iscrizione)
        if corso_tipo == 'disostruzione-pediatrica' and request.form.get('course_photo_consent') == 'on':
            db.session.add(AutorizzazioneImmagini(
                iscrizione=iscrizione,
                soggetto_nome=nome,
                soggetto_tipo='Adulto',
                finalita_didattica=True,
                versione_informativa=VERSIONE_INFORMATIVA_PRIVACY,
                note=f'Modulo di iscrizione · {data_corso}. {COURSE_PHOTO_CONSENT_TEXT}',
            ))
        patient = None
        patient_created = False
        if in_lista_attesa or tipo_richiesta == 'open_day':
            try:
                patient, patient_created = _ensure_patient_for_course_registration(iscrizione)
            except AmbiguousPatientMatchError:
                db.session.rollback()
                return _render_iscrizione_con_errore(
                    corso_tipo,
                    'Non posso collegare automaticamente questa iscrizione: '
                    'contatta lo studio per una verifica dell’anagrafica.',
                    'codice_fiscale',
                )
        db.session.commit()
        if patient:
            _audit_automatic_course_patient_link(
                iscrizione,
                patient,
                patient_created,
                'creazione_anagrafica_da_lista_attesa',
            )
        if sandbox_payment_requested and not in_lista_attesa:
            return course_payment_sandbox['start_checkout'](iscrizione)
        if corso['nexi_only'] and not in_lista_attesa:
            return nexi_checkout['start'](iscrizione, 'course')
        invia_email_alert_nuova_iscrizione(iscrizione)
        if tipo_richiesta == 'open_day' and not in_lista_attesa:
            invia_email_conferma_iscrizione_corso(iscrizione)
        if in_lista_attesa:
            return redirect(url_for('conferma_iscrizione_corso', lista_attesa='1', open_day='1' if tipo_richiesta == 'open_day' else None))
        return redirect(url_for('conferma_iscrizione_corso', corso='blsd' if corso_tipo == 'bls-d' else None, open_day='1' if tipo_richiesta == 'open_day' else None))

    corso_id_preselezionato = request.args.get('corso_id', type=int)
    opzioni_disponibili = {option['corso_id'] for option in corso['data_options']}
    form_data = (
        {'data_corso': str(corso_id_preselezionato)}
        if corso_id_preselezionato in opzioni_disponibili
        else {}
    )
    return render_template(
        'iscrizione_corso.html',
        corso_tipo=corso_tipo,
        corso_slug='svezzamento' if corso['weaning_only'] else _slug_pubblico_corso(corso_tipo),
        corso=corso,
        form_data=form_data,
        form_error_field=None,
        selected_course_location=_luogo_corso_per_modulo(corso, form_data),
    )


@app.get('/corsi')
@app.route('/iscrizione-corsi')
def iscrizione_corsi():
    if request.path == '/corsi' and showcase_enabled():
        abort(404)
    if showcase_enabled():
        return render_template('iscrizione_corsi.html', edizioni_programmate=[])
    oggi = local_today().isoformat()
    corsi_in_calendario = Corso.query.filter(
        Corso.tipo.in_(tuple(CORSI_ISCRIVIBILI)),
        Corso.data >= oggi,
        Corso.stato.in_(['Aperto', 'Completo']),
        Corso.archiviato_il.is_(None),
    ).order_by(Corso.data, Corso.ora).all()
    edizioni_programmate = []
    for corso in corsi_in_calendario:
        corso_slug = _slug_pubblico_corso(corso.tipo)
        iscrivibile = corso.stato == 'Aperto'
        destinazione = url_for(
            'iscrizione_corso',
            corso_tipo=corso_slug,
            **({'corso_id': corso.id} if iscrivibile else {}),
        )
        if iscrivibile:
            ancora = 'iscrizione-individuale' if corso.tipo == 'bls-d' else 'modulo-iscrizione-corso'
            destinazione = f'{destinazione}#{ancora}'
        edizioni_programmate.append({
            'corso': corso,
            'data_label': _formatta_data_corso(corso.data),
            'destinazione': destinazione,
            'stato_label': 'Lista d’attesa' if iscrivibile and not _corso_ha_posti(corso) else corso.stato,
            'iscrivibile': iscrivibile,
        })
    return render_template(
        'iscrizione_corsi.html',
        edizioni_programmate=edizioni_programmate,
    )


@app.route('/iscrizione-corsi/conferma')
def conferma_iscrizione_corso():
    return render_template(
        'conferma_iscrizione_corso.html',
        lista_attesa=request.args.get('lista_attesa') == '1',
    )


@app.route('/iscrizione-accompagnamento/<slug>', methods=['GET', 'POST'])
@limiter.limit("5 per minute", methods=['POST'])
def iscrizione_accompagnamento_privata(slug):
    """Old invitations now lead to the studio's offline enrollment instructions."""
    if request.method == 'POST':
        return render_template('errore.html', titolo='Iscrizioni presso lo studio',
                               messaggio='Per iscriverti al percorso completo contatta lo studio. Nessun dato è stato salvato.'), 410
    return redirect(url_for('prima_della_nascita'), code=303)


@app.route('/iscrizione-accompagnamento/conferma')
def conferma_iscrizione_accompagnamento():
    return render_template('conferma_iscrizione_accompagnamento.html')


def _orari_call_occupati(data_str, ignore_call_id=None, ignore_google_event_id=None):
    return {
        ora for ora in ORARI_CALL_SONNO
        if slot_occupato_db(data_str, ora, BLOCCO_CALL_SONNO_MINUTI, ignore_call_id)
        or intervallo_occupato_da_calendario(
            data_str,
            ora,
            BLOCCO_CALL_SONNO_MINUTI,
            ignore_google_event_id,
        )
    }


@app.route('/prenota-call-sonno', methods=['GET', 'POST'])
@limiter.limit('5 per hour', methods=['POST'])
def prenota_call_sonno():
    prima_data = prima_data_call_disponibile().isoformat()
    template_context = {
        'prima_data': prima_data,
        'difficolta_sonno': DIFFICOLTA_SONNO,
        'durate_difficolta_sonno': DURATE_DIFFICOLTA_SONNO,
        'ruoli_richiedente_sonno': RUOLI_RICHIEDENTE_SONNO,
        'orari_call': ORARI_CALL_SONNO,
    }
    if request.method == 'POST':
        token = session.pop('_csrf_token', None)
        if not token or token != request.form.get('_csrf_token'):
            flash('Richiesta non valida. Riprova.', 'error')
            return render_template(
                'prenota_call_sonno.html', form_data=request.form, **template_context
            )

        nome = request.form.get('nome', '').strip()
        telefono = request.form.get('telefono', '').strip()
        email = request.form.get('email', '').strip()
        difficolta = request.form.get('difficolta_principale', '').strip()
        difficolta_altro = request.form.get('difficolta_altro', '').strip()
        ruolo_richiedente = request.form.get('ruolo_richiedente', '').strip()
        durata_difficolta = request.form.get('durata_difficolta', '').strip()
        obiettivo_call = request.form.get('obiettivo_call', '').strip()
        data_scelta = request.form.get('data', '').strip()
        ora = request.form.get('ora', '').strip()
        eta_raw = request.form.get('eta_bambino_mesi', '').strip()

        errori = []
        try:
            eta_mesi = int(eta_raw)
        except ValueError:
            eta_mesi = -1
        if not nome or len(nome) > 100:
            errori.append('Inserisci nome e cognome (massimo 100 caratteri).')
        if not _telefono_valido(telefono):
            errori.append('Inserisci un numero di telefono valido.')
        if not _email_valida(email):
            errori.append('Inserisci un indirizzo email valido.')
        if eta_mesi < 0 or eta_mesi > 2_147_483_647:
            errori.append('Inserisci un numero di mesi valido.')
        if ruolo_richiedente not in RUOLI_RICHIEDENTE_SONNO:
            errori.append('Indica se sei genitore o tutore legale del bambino.')
        if difficolta not in DIFFICOLTA_SONNO:
            errori.append('Seleziona la difficoltà principale.')
        if difficolta == 'Altro' and not difficolta_altro:
            errori.append('Descrivi brevemente la difficoltà principale.')
        if len(difficolta_altro) > 300:
            errori.append('La descrizione può contenere al massimo 300 caratteri.')
        if durata_difficolta not in DURATE_DIFFICOLTA_SONNO:
            errori.append('Indica da quanto tempo osservi la difficoltà.')
        if len(obiettivo_call) > 300:
            errori.append('Il testo sull’obiettivo della call può contenere al massimo 300 caratteri.')
        if not request.form.get('presa_visione_offerta'):
            errori.append('Conferma di aver visto modalità e prezzi delle consulenze.')
        if not request.form.get('conferma_ambito'):
            errori.append('Conferma che la richiesta non riguarda un’urgenza o una diagnosi.')
        if not request.form.get('consenso_privacy'):
            errori.append('Devi dichiarare di aver letto l’informativa privacy per procedere.')
        if not orario_call_prenotabile(data_scelta, ora):
            errori.append('Scegli un giorno lavorativo e uno degli orari disponibili.')
        elif (
            slot_occupato_db(data_scelta, ora, BLOCCO_CALL_SONNO_MINUTI, lock=True)
            or intervallo_occupato_da_calendario(data_scelta, ora, BLOCCO_CALL_SONNO_MINUTI)
        ):
            errori.append('Questo orario non è più disponibile. Scegline un altro.')

        if errori:
            for errore in errori:
                flash(errore, 'error')
            return render_template(
                'prenota_call_sonno.html', form_data=request.form, **template_context
            )

        utm = {
            campo: request.form.get(campo, '').strip()[:100] or None
            for campo in ['utm_source', 'utm_medium', 'utm_campaign', 'utm_content']
        }

        nuova_call = CallSonno(
            nome=nome,
            telefono=telefono,
            email=email,
            eta_bambino_mesi=eta_mesi,
            difficolta_principale=difficolta,
            difficolta_altro=difficolta_altro if difficolta == 'Altro' else None,
            ruolo_richiedente=ruolo_richiedente,
            durata_difficolta=durata_difficolta,
            obiettivo_call=obiettivo_call or None,
            presa_visione_offerta=True,
            conferma_ambito=True,
            consenso_privacy=True,
            data=data_scelta,
            ora=ora,
            scadenza_gestione=prossima_scadenza_lavorativa(),
            **utm,
        )
        db.session.add(nuova_call)
        db.session.commit()
        crea_o_aggiorna_evento_calendario_call_sonno(nuova_call)
        invia_email_ricezione_call_sonno(nuova_call)
        invia_email_alert_call_sonno(nuova_call)
        session['ultima_call_sonno'] = nuova_call.id
        return redirect(url_for('conferma_call_sonno'))

    form_data = {
        campo: request.args.get(campo, '').strip()[:100]
        for campo in ['utm_source', 'utm_medium', 'utm_campaign', 'utm_content']
    }
    return render_template(
        'prenota_call_sonno.html', form_data=form_data, **template_context
    )


@app.route('/prenota-call-sonno/conferma')
def conferma_call_sonno():
    call_id = session.get('ultima_call_sonno')
    call = db.session.get(CallSonno, call_id) if call_id else None
    return render_template('conferma_call_sonno.html', call=call)


@app.route('/api/orari-call-sonno/<data_str>')
@limiter.limit('30 per minute')
def api_orari_call_sonno(data_str):
    if not re.match(r'^\d{4}-\d{2}-\d{2}$', data_str):
        abort(400)
    try:
        selected_date = datetime.strptime(data_str, '%Y-%m-%d').date()
    except ValueError:
        abort(400)
    if not _giorno_lavorativo_call(selected_date):
        return jsonify({'occupati': ORARI_CALL_SONNO})
    return jsonify({'occupati': sorted(_orari_call_occupati(data_str))})


@app.route('/questionario-sonno/<token>', methods=['GET', 'POST'])
@limiter.limit('10 per hour', methods=['POST'])
def questionario_sonno(token):
    if not re.match(r'^[A-Za-z0-9_-]{32,96}$', token):
        abort(404)
    call = CallSonno.query.filter_by(token_questionario=token).first_or_404()
    if not call.formula_scelta:
        abort(404)
    legacy_invite = call.questionario_inviato_il and call.condizioni_versione is None
    if not call.pagamento_confermato_il and not legacy_invite:
        abort(404)
    if call.questionario:
        return render_template('questionario_sonno_completato.html', call=call)

    if request.method == 'POST':
        csrf = session.pop('_csrf_token', None)
        if not csrf or csrf != request.form.get('_csrf_token'):
            flash('Richiesta non valida. Riprova.', 'error')
            return render_template('questionario_sonno.html', call=call, form_data=request.form, formule_sonno=FORMULE_SONNO)
        if not request.form.get('consenso_dati_sanitari'):
            flash('Il consenso al trattamento dei dati sanitari è necessario per inviare il questionario.', 'error')
            return render_template('questionario_sonno.html', call=call, form_data=request.form, formule_sonno=FORMULE_SONNO)

        campi = [
            'nome_bambino', 'data_nascita', 'nascita', 'eta_corretta', 'gestione_sonno',
            'alimentazione', 'poppate_notturne', 'addormentamento_seno', 'risveglio_mattino',
            'pisolini', 'routine_serale', 'ora_addormentamento', 'cambiamenti_routine',
            'dove_si_addormenta', 'dove_dorme', 'supporti_addormentamento', 'risvegli_dettaglio',
            'riaddormentamento', 'risveglio_precoce', 'durata_difficolta', 'tentativi_fatti',
            'eventi_recenti', 'momento_piu_difficile', 'cambiamento_desiderato',
            'cosa_non_cambiare', 'partecipanti_consulenza', 'condizioni_note',
            'terapie_indicazioni', 'professionisti_coinvolti', 'note_finali',
        ]
        risposte = {campo: request.form.get(campo, '').strip()[:2000] for campo in campi}
        obbligatori = ['nome_bambino', 'data_nascita', 'alimentazione', 'dove_dorme',
                       'durata_difficolta', 'cambiamento_desiderato']
        if any(not risposte[campo] for campo in obbligatori):
            flash('Completa tutti i campi contrassegnati come obbligatori.', 'error')
            return render_template('questionario_sonno.html', call=call, form_data=request.form, formule_sonno=FORMULE_SONNO)

        db.session.add(QuestionarioSonno(
            call_sonno=call,
            risposte=json.dumps(risposte, ensure_ascii=False),
            consenso_dati_sanitari=True,
            consenso_marketing=bool(request.form.get('consenso_marketing')),
        ))
        db.session.add(AttivitaAdmin(
            titolo=f'Leggere il questionario di {call.nome}',
            scadenza=local_now_naive(),
            entita_tipo='CallSonno',
            entita_id=call.id,
            note='Questionario compilato: apri la pratica e seleziona “Leggi questionario”.',
        ))
        db.session.commit()
        invia_email_alert_questionario_sonno_compilato(call)
        registra_evento('questionario_sonno', 'successo', 'Questionario sonno compilato.', 'CallSonno', call.id)
        return redirect(url_for('questionario_sonno', token=token))

    return render_template('questionario_sonno.html', call=call, form_data={}, formule_sonno=FORMULE_SONNO)


def _panoramica_corsi(corsi):
    iscrizioni_per_corso = defaultdict(list)
    corso_ids = [corso.id for corso in corsi]
    if corso_ids:
        iscrizioni = IscrizioneCorso.query.filter(
            IscrizioneCorso.corso_id.in_(corso_ids)
        ).order_by(IscrizioneCorso.creato_il.desc()).all()
        for iscrizione in iscrizioni:
            iscrizioni_per_corso[iscrizione.corso_id].append(iscrizione)

    panoramica = []
    for corso in corsi:
        iscrizioni_corso = iscrizioni_per_corso.get(corso.id, [])
        attive = [i for i in iscrizioni_corso if i.stato not in NON_OCCUPYING_REGISTRATION_STATUSES and i.archiviata_il is None]
        lista_attesa = [i for i in iscrizioni_corso if i.stato in {'Lista attesa', 'Invitato'}]
        confermate = [i for i in attive if i.stato == 'Confermato']
        open_day = [i for i in attive if i.tipo_richiesta == 'open_day']
        effettive = [i for i in attive if i.tipo_richiesta == 'iscrizione_effettiva']
        richieste = [
            i for i in attive
            if i.tipo_richiesta in ['richiesta_iscrizione', 'iscrizione_effettiva']
        ]
        posti_attivi = _posti_attivi_corso(corso.id)
        posti_confermati = sum(
            iscrizione.posti
            if iscrizione.posti is not None
            else _posti_iscrizione_da_partecipazione(iscrizione.partecipazione)
            for iscrizione in confermate
        )
        capienza = corso.capienza_massima
        posti_liberi = None if capienza is None else max(capienza - posti_attivi, 0)
        stato = corso.stato or 'Aperto'
        if stato == 'Aperto' and (posti_liberi == 0 or (corso.tipo == 'disostruzione-pediatrica' and posti_attivi >= 19 and not showcase_enabled())):
            stato = 'Completo'
        panoramica.append({
            'corso': corso,
            'iscrizioni': iscrizioni_corso,
            'attive_count': len(attive),
            'lista_attesa_count': len(lista_attesa),
            'confermate_count': len(confermate),
            'open_day_count': len(open_day),
            'effettive_count': len(effettive),
            'richieste_count': len(richieste),
            'posti_attivi': posti_attivi,
            'posti_confermati': posti_confermati,
            'capienza': capienza,
            'posti_liberi': posti_liberi,
            'stato': stato,
        })
    return panoramica


@app.route('/prenota', methods=['GET', 'POST'])
@limiter.limit("5 per minute", methods=['POST'])
def prenota():
    if request.method == 'POST':
        # Protezione CSRF
        token = session.pop('_csrf_token', None)
        if not token or token != request.form.get('_csrf_token'):
            flash('Richiesta non valida. Riprova.', 'error')
            return render_template('prenota.html', form_data=request.form)

        if not request.form.get('consenso_privacy'):
            flash('Devi dichiarare di aver letto l\'informativa privacy per procedere.')
            return render_template('prenota.html', form_data=request.form)

        # Estrai i dati del modulo
        nome = request.form.get('nome', '').strip()
        telefono = request.form.get('telefono', '').strip()
        email = request.form.get('email', '').strip()
        servizio = request.form.get('servizio', '').strip()
        data_scelta = request.form.get('data', '').strip()
        ora = request.form.get('ora', '').strip()
        note = request.form.get('note', '').strip()

        # Valida i campi obbligatori
        if not nome:
            flash('Il nome è obbligatorio.')
            return render_template('prenota.html', form_data=request.form)
        if not telefono:
            flash('Il telefono è obbligatorio.')
            return render_template('prenota.html', form_data=request.form)
        if not email:
            flash('L\'email è obbligatoria.')
            return render_template('prenota.html', form_data=request.form)
        if not servizio:
            flash('Il servizio è obbligatorio.')
            return render_template('prenota.html', form_data=request.form)
        if not data_scelta:
            flash('La data è obbligatoria.')
            return render_template('prenota.html', form_data=request.form)
        if not ora:
            flash('L\'ora è obbligatoria.')
            return render_template('prenota.html', form_data=request.form)

        # Valida la lunghezza del nome
        if len(nome) > 100:
            flash('Il nome è troppo lungo (max 100 caratteri).')
            return render_template('prenota.html', form_data=request.form)

        # Valida il formato del telefono (consenti cifre, spazi, +, -, (), lunghezza 7-20)
        if not _telefono_valido(telefono):
            flash('Il numero di telefono non è valido.')
            return render_template('prenota.html', form_data=request.form)

        # Valida il formato dell'email
        if not _email_valida(email):
            flash('L\'indirizzo email non è valido.')
            return render_template('prenota.html', form_data=request.form)

        # Valida il servizio
        if servizio not in SERVIZI_VALIDI:
            flash('Servizio non valido. Seleziona un servizio dalla lista.')
            return render_template('prenota.html', form_data=request.form)

        # Valida che la data non sia nel passato
        oggi = local_today().strftime('%Y-%m-%d')
        if data_scelta < oggi:
            flash('Non puoi prenotare una data nel passato.')
            return render_template('prenota.html', form_data=request.form)

        # Valida la lunghezza delle note (opzionale)
        if len(note) > 500:
            flash('Le note sono troppo lunghe (max 500 caratteri).')
            return render_template('prenota.html', form_data=request.form)

        # Valida che l'orario sia uno di quelli previsti
        if ora not in ORARI_DISPONIBILI:
            flash('Orario non valido. Seleziona un orario dalla lista.')
            return render_template('prenota.html', form_data=request.form)

        if not orario_prenotabile(data_scelta, ora):
            flash('Lo studio è chiuso nella data o nell\'orario selezionato. Scegli un altro appuntamento.')
            return render_template('prenota.html', form_data=request.form)

        # Verifica che lo slot non sia già occupato (in DB o su Arzamed/Google
        # Calendar). Il form disabilita già questi orari via JavaScript, ma
        # questo controllo lato server evita doppie prenotazioni nel caso in
        # cui qualcuno invii comunque la richiesta (bypassando il JS, o per
        # una prenotazione fatta nel frattempo da un altro utente).
        gia_occupato_db = slot_occupato_db(
            data_scelta, ora, DURATA_SLOT_MINUTI, lock=True
        )
        gia_occupato_calendario = ora in orari_occupati_da_calendario(data_scelta)
        if gia_occupato_db or gia_occupato_calendario:
            flash('Questo orario non è più disponibile. Scegline un altro.')
            return render_template('prenota.html', form_data=request.form)

        try:
            billing = read_billing_details(request.form)
        except BillingError as error:
            flash(str(error), 'error')
            return render_template('prenota.html', form_data=request.form)
        nuovo = Appuntamento(
            billing_details=billing,
            nome=nome,
            telefono=telefono,
            email=email,
            servizio=servizio,
            data=data_scelta,
            ora=ora,
            note=note,
            consenso_privacy=True,
            scadenza_gestione=prossima_scadenza_lavorativa(),
        )
        db.session.add(nuovo)
        db.session.commit()
        invia_email_nuova_prenotazione(nuovo)
        return redirect(url_for('conferma'))

    return render_template('prenota.html')


@app.route('/conferma')
def conferma():
    return render_template('conferma.html')


@app.route('/privacy')
def privacy():
    return render_template('privacy.html')


@app.route('/condizioni-iscrizione-corsi')
def condizioni_iscrizione_corsi():
    return render_template(
        'condizioni_iscrizione_corsi.html', terms_sections=COURSE_TERMS_SECTIONS,
        terms_version=COURSE_TERMS_VERSION if showcase_enabled() else catalog.VERSION, terms_updated_label=COURSE_TERMS_UPDATED_LABEL if showcase_enabled() else catalog.UPDATED_LABEL,
    )


@app.route('/condizioni-baby-first-aid', defaults={'activity': 'baby-first-aid'})
@app.route('/condizioni-incontro-sonno', defaults={'activity': 'incontro-sonno'})
@app.route('/condizioni-svezzamento', defaults={'activity': 'svezzamento'})
@app.route('/condizioni-blsd', defaults={'activity': 'blsd'})
@app.route('/condizioni-laboratori', defaults={'activity': 'laboratori'})
@app.route('/condizioni-disostruzione', defaults={'activity': 'disostruzione'})
def activity_course_terms(activity):
    course_type = next((key for key, (slug, _) in ACTIVITY_TERMS.items() if slug == activity), activity)
    if showcase_enabled() and course_type not in ACTIVITY_TERMS:
        abort(404)
    document = current_course_document(course_type)
    return render_template('activity_course_terms.html', document=document)


@app.route('/condizioni-consulenza-sonno')
def condizioni_consulenza_sonno():
    return render_template(
        'condizioni_consulenza_sonno.html',
        terms_sections=SLEEP_TERMS_SECTIONS,
        terms_version=SLEEP_TERMS_VERSION,
        terms_updated_label=SLEEP_TERMS_UPDATED_LABEL,
    )


payment_sandbox = register_payment_sandbox(
    app, db, CallSonno, SandboxPaymentAttempt,
    lambda call: invia_email_questionario_sonno(call),
    lambda *args, **kwargs: registra_evento(*args, **kwargs),
)
course_payment_sandbox = register_course_payment_sandbox(
    app, db, IscrizioneCorso, SandboxCoursePaymentAttempt,
    validate_csrf_token, lambda *args, **kwargs: registra_evento(*args, **kwargs),
    limiter.limit,
    lambda registration, payment: prepare_paid_course_registration(registration, payment),
    lambda registration, payment, context: send_paid_course_confirmation(registration, payment, context),
)
paypal_sleep_sandbox = register_paypal_sleep_sandbox(
    app, db, CallSonno, _proposta_sonno_valida,
    lambda call: invia_email_questionario_sonno(call),
    lambda *args, **kwargs: registra_evento(*args, **kwargs), talisman, limiter.limit,
)
nexi_checkout = register_nexi_checkout(
    app, db, CallSonno, IscrizioneCorso, NexiPaymentAttempt,
    _proposta_sonno_valida, validate_csrf_token,
    lambda *args, **kwargs: registra_evento(*args, **kwargs), limiter.limit,
    lambda registration, payment: prepare_paid_course_registration(registration, payment),
    lambda registration, payment, context: send_paid_course_confirmation(registration, payment, context),
    lambda call: invia_email_questionario_sonno(call),
)

register_public_showcase(
    app, db, mail, EmailOperativa, utc_now, GIORNI_CONSERVAZIONE_PRENOTAZIONI,
    validate_csrf_token, _email_valida, _telefono_valido, registra_evento, limiter.limit,
)


@app.route('/offerta-sonno/<token>', methods=['GET', 'POST'])
@limiter.limit('10 per hour', methods=['POST'])
def offerta_sonno(token):
    if not re.match(r'^[A-Za-z0-9_-]{32,96}$', token):
        abort(404)
    call = CallSonno.query.filter_by(proposta_token=token).first_or_404()
    paid = call.pagamento_confermato_il is not None
    valid = _proposta_sonno_valida(call)
    formulas = _formule_per_proposta_sonno(call.proposta_tipo)
    edit_payment = request.args.get('modifica') == '1'

    def render_offer(form_data=None, status_code=200):
        formula_details = [
            {
                'value': formula,
                'label': FORMULE_SONNO[formula],
                'price': PREZZI_SONNO_CENTESIMI[formula],
                'paypal_available': _paypal_link_sonno(formula) is not None,
            }
            for formula in formulas
        ]
        paypal_available = bool(formula_details) and all(
            item['paypal_available'] for item in formula_details
        )
        return render_template(
            'offerta_sonno.html',
            call=call,
            form_data=form_data or {},
            formula_details=formula_details,
            paypal_available=paypal_available,
            nexi_only=nexi_only_mode(), nexi_ready=checkout_ready(),
            nexi_payment=NexiPaymentAttempt.query.filter_by(sleep_call_id=call.id).order_by(NexiPaymentAttempt.id.desc()).first(),
            proposal_valid=valid,
            payment_confirmed=paid,
            bank_transfer_available=_bonifico_sonno_configurato(),
            bank_holder=app.config.get('BONIFICO_INTESTATARIO'),
            bank_iban=app.config.get('BONIFICO_IBAN'),
            offer_reference=_causale_bonifico_sonno(call),
            edit_payment=edit_payment,
            terms_version=SLEEP_TERMS_VERSION,
            formula_labels=FORMULE_SONNO,
            format_euro=format_euro,
            sandbox_mode=payment_sandbox['enabled'](),
            sandbox_available=payment_sandbox['ready'](),
            paypal_sandbox_mode=paypal_sleep_sandbox['enabled'](),
            paypal_sandbox_ready=paypal_sleep_sandbox['ready'](),
            paypal_sandbox_payment=paypal_sleep_sandbox['latest'](call.id),
            sandbox_payment=(
                SandboxPaymentAttempt.query.filter_by(sleep_call_id=call.id)
                .order_by(SandboxPaymentAttempt.id.desc()).first()
                if payment_sandbox['enabled']() else None
            ),
        ), status_code

    if request.method == 'POST':
        if paid:
            flash('Il pagamento risulta già confermato.', 'error')
            return render_offer(request.form, 400)
        if not valid:
            flash('La proposta non è più valida. Contatta lo Studio per ricevere un nuovo collegamento.', 'error')
            return render_offer(request.form, 410)
        csrf = session.pop('_csrf_token', None)
        if not csrf or csrf != request.form.get('_csrf_token'):
            flash('Richiesta non valida. Riprova.', 'error')
            return render_offer(request.form, 400)

        active_payment = payment_sandbox['active_payment'](call.id)
        if active_payment:
            return redirect(payment_sandbox['result_location'](active_payment), code=303)
        nexi_attempt = nexi_checkout['active'](call, 'sleep')
        if nexi_attempt:
            return redirect(nexi_checkout['result_location'](nexi_attempt), code=303)
        paypal_attempt = paypal_sleep_sandbox['latest'](call.id)
        if paypal_attempt:
            return redirect(paypal_sleep_sandbox['result_location'](paypal_attempt), code=303)

        formula = request.form.get('formula_scelta', '').strip()
        payment_method = request.form.get('metodo_pagamento', '').strip()
        errors = []
        if formula not in formulas:
            errors.append('Seleziona una delle formule proposte.')
        if not _checkbox_checked('condizioni_sonno'):
            errors.append('Devi dichiarare di aver letto e accettato le Condizioni della consulenza sonno.')
        billing = None
        if nexi_only_mode():
            if payment_method != 'nexi' or not checkout_ready():
                errors.append('Il pagamento Nexi non è ancora disponibile. Nessun acquisto è stato avviato.')
            try:
                billing = read_billing_details(request.form)
            except BillingError as error:
                errors.append(str(error))
        if paypal_sleep_sandbox['enabled']():
            if payment_method != 'paypal_sandbox' or not paypal_sleep_sandbox['ready']():
                errors.append('Nel collaudo è disponibile soltanto PayPal a rate di prova, se configurato.')
            try:
                billing = read_billing_details(request.form)
            except BillingError as error:
                errors.append(str(error))
        if payment_method not in {'paypal', 'bonifico', 'nexi_sandbox', 'paypal_sandbox', 'nexi'}:
            errors.append('Seleziona un metodo di pagamento disponibile.')
        elif payment_method == 'nexi' and not (nexi_only_mode() and checkout_ready()):
            errors.append('Il pagamento Nexi non è disponibile.')
        elif payment_method == 'paypal_sandbox' and not paypal_sleep_sandbox['ready']():
            errors.append('Il pagamento PayPal di prova non è disponibile.')
        elif payment_method == 'nexi_sandbox' and not payment_sandbox['ready']():
            errors.append('Il pagamento di prova non è disponibile.')
        elif payment_method == 'paypal' and (formula not in formulas or not _paypal_link_sonno(formula)):
            errors.append('Il pagamento PayPal non è ancora disponibile per questa formula.')
        elif payment_method == 'bonifico' and not _bonifico_sonno_configurato():
            errors.append('Il pagamento tramite bonifico non è ancora disponibile.')
        if errors:
            for error in errors:
                flash(error, 'error')
            return render_offer(request.form, 400)

        accepted_at = utc_now()
        early_start = _checkbox_checked('avvio_anticipato')
        call.formula_scelta = formula
        call.prezzo_centesimi = PREZZI_SONNO_CENTESIMI[formula]
        call.metodo_pagamento = payment_method
        call.stato_pagamento = 'In attesa'
        call.condizioni_versione = SLEEP_TERMS_VERSION
        call.condizioni_accettate_il = accepted_at
        call.avvio_anticipato = early_start
        call.avvio_anticipato_accettato_il = accepted_at if early_start else None
        if billing is not None:
            call.billing_details = billing
        db.session.commit()
        registra_evento(
            'pagamento_sonno',
            'successo',
            'Offerta sonno accettata; pagamento in attesa di conferma.',
            'CallSonno',
            call.id,
            {'formula': formula, 'metodo': payment_method, 'condizioni': SLEEP_TERMS_VERSION},
        )
        if payment_method == 'paypal':
            return redirect(_paypal_link_sonno(formula))
        if payment_method == 'nexi':
            return nexi_checkout['start'](call, 'sleep')
        if payment_method == 'nexi_sandbox':
            return payment_sandbox['start_checkout'](call)
        if payment_method == 'paypal_sandbox':
            return paypal_sleep_sandbox['prepare'](call, billing)
        return redirect(url_for('offerta_sonno', token=token))

    return render_offer()


# ─── LOGIN / LOGOUT ───

@app.route('/admin/login', methods=['GET', 'POST'])
@limiter.limit("5 per minute", methods=['POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('admin'))
    if request.method == 'POST':
        # Protezione CSRF
        token = session.pop('_csrf_token', None)
        if not token or token != request.form.get('_csrf_token'):
            flash('Richiesta non valida. Riprova.', 'error')
            return render_template('login.html')
        username = request.form['username']
        password = request.form['password']
        utente = Admin.query.filter_by(username=username).first()
        if utente and check_password_hash(utente.password, password):
            login_user(utente, remember=False)
            session.permanent = True
            session.pop('conflitti_calendar_rimandati', None)
            next_page = request.args.get('next')
            if is_safe_redirect_target(next_page):
                return redirect(next_page)
            return redirect(url_for('admin'))
        else:
            flash('Username o password errati.')
    return render_template('login.html')


@app.route('/admin/logout', methods=['POST'])
@login_required
def logout():
    if not validate_csrf_token():
        abort(400)
    logout_user()
    session.clear()
    return redirect(url_for('login'))


# ─── AREA ADMIN ───

@app.route('/admin')
@login_required
def admin():
    esito_controllo_calendar = _riconciliazione_admin_se_necessaria()
    oggi = local_today().strftime('%Y-%m-%d')
    filtro = request.args.get('filtro', 'in_attesa')

    # Gli appuntamenti confermati già trascorsi diventano conclusi; lo stato
    # resta sempre correggibile dalla scheda pratica.
    adesso_locale = local_now()
    for elemento in Appuntamento.query.filter_by(stato='Confermato').all():
        try:
            fine = _intervallo_locale(
                elemento.data,
                elemento.ora,
                elemento.duration_minutes or DURATA_SLOT_MINUTI,
            )[1]
        except (TypeError, ValueError):
            continue
        if fine < adesso_locale:
            elemento.stato = 'Concluso'
            db.session.add(RegistroModifica(
                azione='stato_automatico',
                entita_tipo='Appuntamento',
                entita_id=elemento.id,
                dettagli=json.dumps(
                    {'da': 'Confermato', 'a': 'Concluso'},
                    ensure_ascii=False,
                ),
                admin_id=current_user.id,
            ))
    db.session.commit()

    vista_agenda = request.args.get('vista', 'settimana')
    if vista_agenda not in {'giorno', 'settimana', 'mese'}:
        vista_agenda = 'settimana'
    mese_richiesto = request.args.get('mese', '').strip()
    try:
        if vista_agenda == 'mese' and mese_richiesto:
            data_agenda = datetime.strptime(mese_richiesto, '%Y-%m').date().replace(day=1)
        else:
            data_agenda = datetime.strptime(request.args.get('data', oggi), '%Y-%m-%d').date()
    except ValueError:
        data_agenda = local_today()
    if vista_agenda == 'mese':
        inizio_agenda = data_agenda.replace(day=1)
        ultimo_giorno = calendar_module.monthrange(inizio_agenda.year, inizio_agenda.month)[1]
        fine_agenda = inizio_agenda.replace(day=ultimo_giorno)
        agenda_precedente = (inizio_agenda - timedelta(days=1)).replace(day=1)
        agenda_successiva = (fine_agenda + timedelta(days=1)).replace(day=1)
    elif vista_agenda == 'settimana':
        # La settimana amministrativa è sempre lunedì-domenica, come un'agenda
        # professionale: una data nel mezzo della settimana resta solo l'ancora
        # usata per individuare il periodo.
        inizio_agenda = data_agenda - timedelta(days=data_agenda.weekday())
        fine_agenda = inizio_agenda + timedelta(days=6)
        agenda_precedente = inizio_agenda - timedelta(days=7)
        agenda_successiva = inizio_agenda + timedelta(days=7)
    else:
        inizio_agenda = data_agenda
        fine_agenda = data_agenda
        agenda_precedente = inizio_agenda - timedelta(days=1)
        agenda_successiva = inizio_agenda + timedelta(days=1)
    agenda = _agenda_operativa(inizio_agenda, fine_agenda)
    if vista_agenda == 'settimana':
        # La posizione iniziale degli eventi viene calcolata anche lato server.
        # In questo modo gli eventi restano nella fascia oraria corretta anche
        # se il JavaScript del drag & drop non viene eseguito o viene caricato
        # in ritardo. Il JS può poi aggiornare gli stessi valori durante il drag.
        inizio_griglia_minuti = 7 * 60
        fine_griglia_minuti = 22 * 60
        durata_griglia_minuti = fine_griglia_minuti - inizio_griglia_minuti
        for evento_agenda in agenda:
            inizio_evento_minuti = (
                evento_agenda['inizio'].hour * 60
                + evento_agenda['inizio'].minute
            )
            durata_evento_minuti = max(
                1,
                int(
                    (
                        evento_agenda['fine'] - evento_agenda['inizio']
                    ).total_seconds() // 60
                ),
            )
            evento_agenda['week_duration_minutes'] = durata_evento_minuti
            fine_evento_minuti = inizio_evento_minuti + durata_evento_minuti
            inizio_visibile = max(
                inizio_griglia_minuti,
                inizio_evento_minuti,
            )
            fine_visibile = min(
                fine_griglia_minuti,
                fine_evento_minuti,
            )
            evento_agenda['week_top_percent'] = (
                (inizio_visibile - inizio_griglia_minuti)
                / durata_griglia_minuti * 100
            )
            evento_agenda['week_height_percent'] = max(
                (fine_visibile - inizio_visibile)
                / durata_griglia_minuti * 100,
                1.8,
            )
            evento_agenda['week_hidden'] = (
                fine_evento_minuti <= inizio_griglia_minuti
                or inizio_evento_minuti >= fine_griglia_minuti
            )
    agenda_per_giorno = defaultdict(list)
    for evento_agenda in agenda:
        agenda_per_giorno[evento_agenda['inizio'].date()].append(evento_agenda)
    giorni_agenda = (
        [inizio_agenda + timedelta(days=offset) for offset in range(7)]
        if vista_agenda == 'settimana'
        else []
    )
    calendario_mese = []
    if vista_agenda == 'mese':
        for settimana in calendar_module.Calendar(firstweekday=0).monthdatescalendar(
            inizio_agenda.year,
            inizio_agenda.month,
        ):
            calendario_mese.append([
                {
                    'data': giorno,
                    'nel_mese': giorno.month == inizio_agenda.month,
                    'oggi': giorno == local_today(),
                    'eventi': agenda_per_giorno.get(giorno, []),
                }
                for giorno in settimana

            ])
    etichetta_mese = f'{MESI_ITALIANI[inizio_agenda.month - 1]} {inizio_agenda.year}'
    richieste_admin = []
    for elemento in Appuntamento.query.filter(Appuntamento.stato == 'In attesa', Appuntamento.archiviato_il.is_(None)).all():
        richieste_admin.append({'tipo': 'Appuntamento', 'id': elemento.id, 'nome': elemento.nome, 'oggetto': elemento.servizio, 'scadenza': elemento.scadenza_gestione, 'stato': elemento.stato})
    for elemento in CallSonno.query.filter(CallSonno.stato == 'In attesa', CallSonno.archiviata_il.is_(None)).all():
        richieste_admin.append({'tipo': 'CallSonno', 'id': elemento.id, 'nome': elemento.nome, 'oggetto': 'Call sonno', 'scadenza': elemento.scadenza_gestione, 'stato': elemento.stato})
    filtro_tipo_richieste = request.args.get('tipo_corso', '').strip()
    iscrizioni_richieste_query = IscrizioneCorso.query.filter(IscrizioneCorso.stato.in_(['Nuova', 'Contattato', 'Lista attesa', 'Invitato']), IscrizioneCorso.archiviata_il.is_(None))
    if filtro_tipo_richieste in CORSI_ADMIN_TIPI:
        iscrizioni_richieste_query = iscrizioni_richieste_query.filter(IscrizioneCorso.corso_tipo == filtro_tipo_richieste)
    for elemento in iscrizioni_richieste_query.all():
        richieste_admin.append({'tipo': 'IscrizioneCorso', 'id': elemento.id, 'nome': elemento.nome, 'oggetto': elemento.corso_titolo, 'scadenza': elemento.scadenza_gestione, 'stato': elemento.stato})
    richieste_azienda = RichiestaAzienda.query.filter(
        RichiestaAzienda.archiviata_il.is_(None),
    ).order_by(RichiestaAzienda.creato_il.desc()).all()
    for elemento in richieste_azienda:
        if elemento.stato not in {'Confermata', 'Chiusa'}:
            richieste_admin.append({'tipo': 'RichiestaAzienda', 'id': elemento.id, 'nome': elemento.organizzazione, 'oggetto': FORMAZIONE_AZIENDA_TIPI.get(elemento.corso_tipo, 'Progetto da valutare'), 'scadenza': elemento.scadenza_gestione, 'stato': elemento.stato})

    richieste_admin.sort(key=lambda elemento: elemento['scadenza'] or datetime.max)
    for elemento in richieste_admin:
        elemento['urgente'] = bool(elemento['scadenza'] and elemento['scadenza'] < local_now_naive())

    attivita_admin = AttivitaAdmin.query.filter(AttivitaAdmin.stato != 'Chiusa').order_by(AttivitaAdmin.scadenza).all()
    errori_aperti = RegistroEvento.query.filter(
        RegistroEvento.esito.in_(['errore', 'avviso']),
        RegistroEvento.risolto_il.is_(None),
    ).order_by(RegistroEvento.creato_il.desc()).all()
    conflitti_calendar = _conflitti_calendar_prioritari()
    conflitti_calendar_chiavi = {
        f"{voce['tipo']}:{voce['id']}"
        for voce in conflitti_calendar
    }
    if not conflitti_calendar:
        session.pop('conflitti_calendar_rimandati', None)
    conflitti_rimandati_salvati = session.get('conflitti_calendar_rimandati', [])
    conflitti_rimandati = set(
        conflitti_rimandati_salvati
        if isinstance(conflitti_rimandati_salvati, list)
        else []
    )
    mostra_modal_conflitti = bool(
        conflitti_calendar_chiavi - conflitti_rimandati
    )
    fine_settimana = (local_today() + timedelta(days=7)).isoformat()
    corsi_settimana = Corso.query.filter(
        Corso.data.between(oggi, fine_settimana),
        Corso.stato != 'Annullato',
        Corso.archiviato_il.is_(None),
    ).all()
    posti_corsi_settimana = sum(_posti_attivi_corso(corso.id) for corso in corsi_settimana)
    capienza_corsi_settimana = sum(corso.capienza_massima or 0 for corso in corsi_settimana)
    funnel_sonno = {
        'in_attesa': CallSonno.query.filter_by(stato='In attesa').count(),
        'confermate': CallSonno.query.filter_by(stato='Confermata').count(),
        'concluse': CallSonno.query.filter_by(stato='Conclusa').count(),
    }

    ricerca = request.args.get('q', '').strip()
    filtro_pazienti = request.args.get('stato_paziente', 'attiva').strip()
    if filtro_pazienti not in {'attiva', 'verifica', 'archiviata', 'tutte'}:
        filtro_pazienti = 'attiva'
    ordine_pazienti = request.args.get('ordine_pazienti', 'recenti').strip()
    if ordine_pazienti not in {'recenti', 'nome'}:
        ordine_pazienti = 'recenti'
    risultati_ricerca = []
    calendar_search_state = {
        'items': [],
        'page': 1,
        'pages': 1,
        'total': 0,
        'unavailable': False,
        'partial': False,
    }
    pazienti_base_query = Persona.query.options(
        selectinload(Persona.recapiti),
    ).filter(
        Persona.dati_anonimizzati_il.is_(None),
    )
    pazienti_metriche_lista = pazienti_base_query.all()
    pending_contact_patient_ids = set(db.session.scalars(
        db.select(PatientContactReview.patient_id).where(PatientContactReview.status == 'pending')).all())
    pazienti_attivi = [
        paziente for paziente in pazienti_metriche_lista
        if paziente.stato == 'attiva'
    ]
    proprietari_recapiti = defaultdict(set)
    for paziente in pazienti_attivi:
        for recapito in paziente.recapiti:
            if recapito.archiviato_il is None and recapito.valore_normalizzato:
                proprietari_recapiti[
                    (recapito.tipo, recapito.valore_normalizzato)
                ].add(paziente.id)
    pazienti_in_collisione = {
        paziente_id
        for proprietari in proprietari_recapiti.values()
        if len(proprietari) > 1
        for paziente_id in proprietari
    }
    metriche_pazienti = {
        'totali': len(pazienti_attivi),
        'da_verificare': sum(
            1 for paziente in pazienti_attivi
            if paziente.anagrafica_da_verificare or paziente.id in pending_contact_patient_ids
        ),
        'recapiti_incompleti': sum(
            1 for paziente in pazienti_attivi
            if not paziente.telefono or not paziente.email
        ),
        'collisioni': len(pazienti_in_collisione),
    }
    pazienti_query = pazienti_base_query
    if filtro_pazienti == 'verifica':
        pazienti_query = pazienti_query.filter(
            Persona.stato == 'attiva',
            db.or_(Persona.anagrafica_da_verificare.is_(True), Persona.id.in_(pending_contact_patient_ids)),
        )
    elif filtro_pazienti != 'tutte':
        pazienti_query = pazienti_query.filter(
            Persona.stato == filtro_pazienti,
        )
    if ricerca:
        criterio = f'%{ricerca}%'
        pazienti_query = pazienti_query.filter(db.or_(
            Persona.nome.ilike(criterio),
            Persona.cognome.ilike(criterio),
            Persona.legacy_nome_completo.ilike(criterio),
            Persona.codice_fiscale.ilike(criterio),
            Persona.recapiti.any(db.and_(
                RecapitoPersona.archiviato_il.is_(None),
                RecapitoPersona.valore.ilike(criterio),
            )),
        ))
        for elemento in Appuntamento.query.filter(db.or_(Appuntamento.nome.ilike(criterio), Appuntamento.telefono.ilike(criterio), Appuntamento.email.ilike(criterio))).limit(20):
            risultati_ricerca.append({'tipo': 'Appuntamento', 'id': elemento.id, 'nome': elemento.nome, 'dettaglio': f'{elemento.telefono} · {elemento.servizio}'})
        for elemento in CallSonno.query.filter(db.or_(CallSonno.nome.ilike(criterio), CallSonno.telefono.ilike(criterio), CallSonno.email.ilike(criterio))).limit(20):
            risultati_ricerca.append({'tipo': 'CallSonno', 'id': elemento.id, 'nome': elemento.nome, 'dettaglio': f'{elemento.telefono} · call sonno'})
        for elemento in IscrizioneCorso.query.filter(db.or_(IscrizioneCorso.nome.ilike(criterio), IscrizioneCorso.telefono.ilike(criterio), IscrizioneCorso.email.ilike(criterio), IscrizioneCorso.codice_fiscale.ilike(criterio))).limit(20):
            risultati_ricerca.append({'tipo': 'IscrizioneCorso', 'id': elemento.id, 'nome': elemento.nome, 'dettaglio': f'{elemento.telefono} · {elemento.corso_titolo}'})

        for elemento in RichiestaAzienda.query.filter(db.or_(RichiestaAzienda.organizzazione.ilike(criterio), RichiestaAzienda.referente.ilike(criterio), RichiestaAzienda.telefono.ilike(criterio), RichiestaAzienda.email.ilike(criterio))).limit(20):
            risultati_ricerca.append({'tipo': 'RichiestaAzienda', 'id': elemento.id, 'nome': elemento.organizzazione, 'dettaglio': f'{elemento.referente} · {elemento.telefono}'})
        calendar_search_state = _calendar_global_search(
            ricerca,
            request.args.get('calendar_page', 1, type=int) or 1,
        )
    if ordine_pazienti == 'nome':
        pazienti_query = pazienti_query.order_by(
            Persona.cognome,
            Persona.nome,
            Persona.id,
        )
    else:
        pazienti_query = pazienti_query.order_by(
            Persona.aggiornato_il.desc(),
            Persona.id.desc(),
        )
    pazienti = pazienti_query.all()
    practice_counts = load_patient_practice_counts(
        db.session,
        pazienti,
        appointment_model=Appuntamento,
        sleep_call_model=CallSonno,
        registration_model=IscrizioneCorso,
        legacy_link_model=CollegamentoPersona,
    )
    for paziente in pazienti:
        paziente._numero_pratiche_precaricato = practice_counts.get(paziente.id, 0)
    # Query gli appuntamenti in base al filtro
    if filtro == 'in_attesa':
        appuntamenti = Appuntamento.query.filter(
            Appuntamento.stato == 'In attesa'
        ).order_by(Appuntamento.data, Appuntamento.ora).all()
        in_attesa_count = len(appuntamenti)  # riusa il conteggio
    else:
        # Per gli altri filtri, abbiamo comunque bisogno del conto di "In attesa" per il badge
        in_attesa_count = Appuntamento.query.filter(
            Appuntamento.stato == 'In attesa'
        ).count()
        if filtro == 'confermati':
            appuntamenti = Appuntamento.query.filter(
                Appuntamento.stato == 'Confermato',
                Appuntamento.data >= oggi
            ).order_by(Appuntamento.data, Appuntamento.ora).all()
        elif filtro == 'annullati':
            appuntamenti = Appuntamento.query.filter(
                Appuntamento.stato == 'Annullato'
            ).order_by(Appuntamento.data, Appuntamento.ora).all()
        elif filtro == 'passati':
            appuntamenti = Appuntamento.query.filter(
                Appuntamento.data < oggi,
                Appuntamento.stato != 'Annullato'
            ).order_by(Appuntamento.data.desc(), Appuntamento.ora.desc()).all()
        else:
            appuntamenti = []

    corsi = Corso.query.filter(
        Corso.data >= oggi,
        Corso.stato != 'Annullato',
        Corso.archiviato_il.is_(None),
    ).order_by(Corso.data, Corso.ora).all()
    corsi_archivio = Corso.query.filter(db.or_(
        Corso.data < oggi,
        Corso.stato == 'Annullato',
        Corso.archiviato_il.is_not(None),
    )).order_by(Corso.data.desc(), Corso.ora.desc()).all()
    panoramica_corsi = _panoramica_corsi(corsi)
    panoramica_corsi_archivio = _panoramica_corsi(corsi_archivio)
    persone_corsi = Persona.query.filter(
        Persona.dati_anonimizzati_il.is_(None),
        Persona.stato == 'attiva',
    ).order_by(Persona.cognome, Persona.nome).all()
    percorsi_accompagnamento = PercorsoAccompagnamento.query.order_by(PercorsoAccompagnamento.creato_il.desc()).all()
    panoramica_percorsi_accompagnamento = _panoramica_percorsi_accompagnamento(percorsi_accompagnamento)
    presenze_accompagnamento = {}
    for item in panoramica_percorsi_accompagnamento:
        percorso = item['percorso']
        presenze = _presenze_per_percorso(percorso, item['iscrizioni'], item['incontri'])
        presenze_accompagnamento[percorso.id] = {
            f'{chiave[0]}-{chiave[1]}': presenza for chiave, presenza in presenze.items()
    }
    corso_filtro_id = request.args.get('corso_id', type=int)
    filtro_iscrizioni = request.args.get('iscrizioni', '').strip()
    filtro_tipo_corso = request.args.get('tipo_corso', '').strip()
    if filtro_tipo_corso not in CORSI_ADMIN_TIPI:
        filtro_tipo_corso = ''
    if filtro_iscrizioni not in {'', 'ricontatto', 'open_day', 'altra-data', 'gestiti'}:
        filtro_iscrizioni = ''
    if filtro_iscrizioni == 'open_day' and filtro_tipo_corso != 'accompagnamento-nascita':
        filtro_iscrizioni = ''
    course_section = request.args.get('course_section', '').strip()
    if course_section not in {'editions', 'withdrawals', 'payments', 'open-days', 'birth-series'}:
        course_section = 'open-days' if filtro_iscrizioni == 'open_day' else 'editions'
    if course_section == 'birth-series':
        filtro_tipo_corso = ''
        corso_filtro_id = None
        filtro_iscrizioni = ''
    filtro_tipo_corso_label = (
        CORSI_ADMIN_TIPI[filtro_tipo_corso]['label']
        if filtro_tipo_corso
        else ''
    )
    corso_filtro_attivo = db.session.get(Corso, corso_filtro_id) if corso_filtro_id else None
    if corso_filtro_attivo and filtro_tipo_corso and corso_filtro_attivo.tipo != filtro_tipo_corso:
        corso_filtro_attivo = None

    iscrizioni_per_tipo_count = {
        tipo: 0
        for tipo in CORSI_ADMIN_TIPI
    }
    filtri_iscrizioni_da_gestire = (
        IscrizioneCorso.archiviata_il.is_(None),
        db.or_(
            IscrizioneCorso.stato.in_(STATI_ISCRIZIONE_DA_GESTIRE),
            db.and_(
                IscrizioneCorso.tipo_richiesta == 'ricontatto',
                IscrizioneCorso.stato.notin_(['Annullato', 'Gestito', 'Altra data']),
            ),
        ),
    )
    conteggi_tipo = db.session.query(
        IscrizioneCorso.corso_tipo,
        db.func.count(IscrizioneCorso.id)
    ).filter(*filtri_iscrizioni_da_gestire).group_by(IscrizioneCorso.corso_tipo).all()
    for tipo, count in conteggi_tipo:
        if tipo in iscrizioni_per_tipo_count:
            iscrizioni_per_tipo_count[tipo] = count

    iscrizioni_query = IscrizioneCorso.query.filter(*filtri_iscrizioni_da_gestire)
    if filtro_iscrizioni in ('altra-data', 'gestiti'):
        iscrizioni_query = IscrizioneCorso.query.filter_by(tipo_richiesta='ricontatto', dati_anonimizzati_il=None,
            stato='Altra data' if filtro_iscrizioni == 'altra-data' else 'Gestito')
    if request.args.get('tema') == 'svezzamento':
        iscrizioni_query = iscrizioni_query.filter_by(corso_tipo='laboratorio-infanzia', corso_titolo='Laboratorio di svezzamento')
    if corso_filtro_attivo:
        iscrizioni_query = iscrizioni_query.filter(IscrizioneCorso.corso_id == corso_filtro_attivo.id)
    else:
        if filtro_tipo_corso:
            iscrizioni_query = iscrizioni_query.filter(IscrizioneCorso.corso_tipo == filtro_tipo_corso)
        if filtro_iscrizioni == 'ricontatto':
            iscrizioni_query = iscrizioni_query.filter(IscrizioneCorso.tipo_richiesta == 'ricontatto')
        elif filtro_iscrizioni == 'open_day':
            iscrizioni_query = iscrizioni_query.filter(IscrizioneCorso.tipo_richiesta == 'open_day')

    course_filter_editions = [c for c in [*corsi, *corsi_archivio]
                              if not filtro_tipo_corso or c.tipo == filtro_tipo_corso]
    operational_query = IscrizioneCorso.query.filter(
        IscrizioneCorso.archiviata_il.is_(None),
        IscrizioneCorso.dati_anonimizzati_il.is_(None))
    if filtro_tipo_corso:
        operational_query = operational_query.filter_by(corso_tipo=filtro_tipo_corso)
    if corso_filtro_attivo:
        operational_query = operational_query.filter_by(corso_id=corso_filtro_attivo.id)
    operational_registrations = operational_query.order_by(IscrizioneCorso.creato_il.desc()).all()
    course_lists = {'withdrawals': [], 'payments': [], 'open-days': []}
    for registration in operational_registrations:
        extra = registration.extra_dict()
        if registration.tipo_richiesta == 'open_day':
            course_lists['open-days'].append(registration)
        elif registration.tipo_richiesta != 'ricontatto' and registration.corso_tipo != 'accompagnamento-nascita':
            if extra.get('offer_quote') or extra.get('nexi_quote') or extra.get('manual_payment'):
                course_lists['payments'].append(registration)
        if registration.stato == 'Annullato' or extra.get('recovery_pending') or extra.get('refund_status') or extra.get('weaning_reductions'):
            course_lists['withdrawals'].append(registration)
    course_open_day_editions = [item for item in panoramica_corsi
                               if item['corso'].tipo == 'accompagnamento-nascita'
                               and (not filtro_tipo_corso or filtro_tipo_corso == 'accompagnamento-nascita')
                               and (not corso_filtro_attivo or item['corso'].id == corso_filtro_attivo.id)]
    if (filtro_tipo_corso and filtro_tipo_corso != 'accompagnamento-nascita') or corso_filtro_attivo:
        panoramica_percorsi_accompagnamento = []
    panoramica_corsi = [item for item in panoramica_corsi
                       if (not filtro_tipo_corso or item['corso'].tipo == filtro_tipo_corso)
                       and (not corso_filtro_attivo or item['corso'].id == corso_filtro_attivo.id)]
    course_section_counts = {key: len(rows) for key, rows in course_lists.items()}
    course_section_counts.update(editions=len(panoramica_corsi), **{'birth-series': len(panoramica_percorsi_accompagnamento)})

    iscrizioni_corsi = iscrizioni_query.order_by(IscrizioneCorso.creato_il.desc()).all()
    iscrizioni_totali_count = IscrizioneCorso.query.filter(*filtri_iscrizioni_da_gestire).count()
    iscrizioni_nuove_count = IscrizioneCorso.query.filter(
        IscrizioneCorso.stato == 'Nuova',
        IscrizioneCorso.archiviata_il.is_(None),
    ).count()
    call_sonno = CallSonno.query.order_by(CallSonno.data, CallSonno.ora).all()
    call_sonno_in_attesa_count = CallSonno.query.filter_by(stato='In attesa').count()
    registro_eventi = RegistroEvento.query.order_by(RegistroEvento.creato_il.desc()).limit(30).all()
    riferimenti_eventi = {
        evento.id: _riferimento_registro_evento(evento)
        for evento in [*errori_aperti, *registro_eventi]
    }
    eventi_critici_count = RegistroEvento.query.filter(
        RegistroEvento.esito.in_(['errore', 'avviso']),
        RegistroEvento.creato_il >= utc_now() - timedelta(days=7)
    ).count()
    return render_template('admin.html',
                           course_section=course_section,
                           birth_pending=[r for r in IscrizioneCorso.query.filter_by(tipo_richiesta='open_day', stato='Confermato', archiviata_il=None, dati_anonimizzati_il=None).all() if r.extra_dict().get('birth_enrollment', {}).get('status') == 'waiting_calendar'],
                           course_section_counts=course_section_counts,
                           course_filter_editions=course_filter_editions,
                           course_open_day_editions=course_open_day_editions,
                           course_section_registrations=course_lists.get(course_section, []),
                           agenda_per_giorno=dict(agenda_per_giorno),
                           giorni_agenda=giorni_agenda,
                           inizio_agenda=inizio_agenda,
                           fine_agenda=fine_agenda,
                           agenda_precedente=agenda_precedente,
                           agenda_successiva=agenda_successiva,
                           calendario_mese=calendario_mese,
                           etichetta_mese=etichetta_mese,
                           giorni_settimana_brevi=GIORNI_SETTIMANA_BREVI,
                           richieste_azienda=richieste_azienda,
                           oggi_admin=local_today(),
                           formazione_azienda_tipi=FORMAZIONE_AZIENDA_TIPI,
                           richieste_azienda_aperte_count=sum(1 for elemento in richieste_azienda if elemento.stato not in {'Confermata', 'Chiusa'}),
                           adesso_admin=local_now_naive(),
                           vista_agenda=vista_agenda,
                           richieste_admin=richieste_admin,
                           richieste_urgenti_count=sum(1 for elemento in richieste_admin if elemento['urgente']),
                           richieste_nuove_count=len(richieste_admin),
                           attivita_admin=attivita_admin,
                           errori_aperti=errori_aperti,
                           conflitti_calendar=conflitti_calendar,
                           conflitti_calendar_chiavi=conflitti_calendar_chiavi,
                           mostra_modal_conflitti=mostra_modal_conflitti,
                           errore_controllo_calendar=(
                               esito_controllo_calendar.get('errore')
                               if esito_controllo_calendar
                               else None
                           ),
                           ricerca=ricerca,
                           filtro_pazienti=filtro_pazienti,
                           ordine_pazienti=ordine_pazienti,
                           metriche_pazienti=metriche_pazienti,
                           pending_contact_patient_ids=pending_contact_patient_ids,
                           pazienti_in_collisione=pazienti_in_collisione,
                           risultati_ricerca=risultati_ricerca,
                           calendar_search_state=calendar_search_state,
                           pazienti=pazienti,
                           calendar_configurato=bool(app.config.get('GOOGLE_CALENDAR_ID') and app.config.get('GOOGLE_SERVICE_ACCOUNT_FILE')),
                           mail_soppressa=bool(app.config.get('MAIL_SUPPRESS_SEND')),
                           eventi_oggi_count=sum(len(eventi) for giorno, eventi in agenda_per_giorno.items() if giorno == local_today()),
                           corsi_settimana_count=len(corsi_settimana),
                           posti_corsi_settimana=posti_corsi_settimana,
                           capienza_corsi_settimana=capienza_corsi_settimana,
                           funnel_sonno=funnel_sonno,
                           appuntamenti=appuntamenti,
                           corsi=corsi,
                           corsi_archivio=corsi_archivio,
                           panoramica_corsi=panoramica_corsi,
                           panoramica_corsi_archivio=panoramica_corsi_archivio,
                           corsi_admin_tipi={k: v for k, v in CORSI_ADMIN_TIPI.items() if not showcase_enabled() or k not in ('baby-first-aid', 'incontro-sonno')},
                           persone_corsi=persone_corsi,
                           panoramica_percorsi_accompagnamento=panoramica_percorsi_accompagnamento,
                           presenze_accompagnamento=presenze_accompagnamento,
                           stati_percorso_accompagnamento=STATI_PERCORSO_ACCOMPAGNAMENTO_VALIDI,
                           iscrizioni_corsi=iscrizioni_corsi,
                           iscrizioni_totali_count=iscrizioni_totali_count,
                           persone_corsi_count=len(persone_corsi),
                           iscrizioni_nuove_count=iscrizioni_nuove_count,
                           call_sonno=call_sonno,
                           call_sonno_in_attesa_count=call_sonno_in_attesa_count,
                           formule_sonno=FORMULE_SONNO,
                           registro_eventi=registro_eventi,
                           riferimenti_eventi=riferimenti_eventi,
                           eventi_critici_count=eventi_critici_count,
                           tipo_richiesta_labels=TIPI_RICHIESTA_CORSO,
                           corso_filtro_attivo=corso_filtro_attivo,
                           filtro_tipo_corso=filtro_tipo_corso,
                           filtro_tipo_corso_label=filtro_tipo_corso_label,
                           iscrizioni_per_tipo_count=iscrizioni_per_tipo_count,
                           iscrizioni_filtrate_count=len(iscrizioni_corsi),
                           filtro_iscrizioni=filtro_iscrizioni,
                           filtro=filtro,
                           in_attesa_count=in_attesa_count)


def _csrf_admin_valido():
    return validate_csrf_token()


def _url_dettaglio_admin(tipo, entita_id):
    return url_for('dettaglio_admin', tipo=tipo, entita_id=entita_id)


@app.route('/admin/pratica/<tipo>/<int:entita_id>')
@login_required
def dettaglio_admin(tipo, entita_id):
    entita = _entita_admin(tipo, entita_id)
    if entita is None:
        abort(404)
    note = NotaAdmin.query.filter_by(entita_tipo=tipo, entita_id=entita_id).order_by(NotaAdmin.creata_il.desc()).all()
    email = EmailOperativa.query.filter_by(entita_tipo=tipo, entita_id=entita_id).order_by(EmailOperativa.creata_il.desc()).all()
    modifiche = RegistroModifica.query.filter_by(entita_tipo=tipo, entita_id=entita_id).order_by(RegistroModifica.creato_il.desc()).all()
    difformita = {}
    if getattr(entita, 'difformita_calendario', None):
        try:
            difformita = json.loads(entita.difformita_calendario)
        except json.JSONDecodeError:
            difformita = {'dettaglio': entita.difformita_calendario}
    elif getattr(entita, 'sincronizzazione', None) in {
        'difforme', 'eliminato_esternamente'
    }:
        difformita = _dettagli_anomalia_calendar(tipo, entita)
    duplicati = _possibili_duplicati_persona(entita.persona_v2) if tipo == 'IscrizioneCorso' and entita.persona_v2 else []
    corsi_disponibili = Corso.query.filter(
        Corso.data >= local_today().isoformat(),
        Corso.stato != 'Annullato',
        Corso.archiviato_il.is_(None),
    ).order_by(Corso.data, Corso.ora).all()
    collegamento_persona = CollegamentoPersona.query.filter_by(entita_tipo=tipo, entita_id=entita_id).first()
    persona_collegata = getattr(entita, 'persona_v2', None)
    if persona_collegata is None:
        persona_legacy = entita.persona if tipo == 'IscrizioneCorso' else (collegamento_persona.persona if collegamento_persona else None)
        if persona_legacy:
            persona_collegata = Persona.query.filter_by(
                legacy_persona_corso_id=persona_legacy.id,
            ).first()
    storico_persona = _storico_persona_admin(persona_collegata) if persona_collegata else []
    iscrizioni_corso = (
        IscrizioneCorso.query.filter_by(corso_id=entita.id).order_by(IscrizioneCorso.nome).all()
        if tipo == 'Corso'
        else []
    )
    destinatari_aggiornamento_corso = [
        iscrizione
        for iscrizione in iscrizioni_corso
        if iscrizione.email
        and iscrizione.stato not in NON_OCCUPYING_REGISTRATION_STATUSES
        and iscrizione.archiviata_il is None
    ]
    avvio_lavoro_sonno = (
        _data_avvio_lavoro_sonno(entita)
        if tipo == 'CallSonno'
        else None
    )
    callback = entita if tipo == 'IscrizioneCorso' and entita.tipo_richiesta == 'ricontatto' and not showcase_enabled() else None
    return render_template(
        'admin_dettaglio.html',
        callback=callback,
        matching_registrations=matching_callback_registrations(callback).all() if callback else [],
        callback_series=PercorsoAccompagnamento.query.filter(PercorsoAccompagnamento.reminder_emails.isnot(None),
            PercorsoAccompagnamento.incontri.any(db.and_(IncontroAccompagnamento.data >= local_today().isoformat(),
                                                          IncontroAccompagnamento.archiviato_il.is_(None)))).all()
            if callback and callback.corso_tipo == 'accompagnamento-nascita' else [],
        nexi_payments=(NexiPaymentAttempt.query.filter_by(**(
            {'sleep_call_id': entita.id} if tipo == 'CallSonno' else {'registration_id': entita.id}
        )).order_by(NexiPaymentAttempt.id.desc()).all() if tipo in {'CallSonno', 'IscrizioneCorso'} else []),
        tipo=tipo,
        entita=entita,
        can_propose_slot=can_receive_slot_proposal(entita),
        sleep_slot_minutes=BLOCCO_CALL_SONNO_MINUTI,
        nome_entita=_nome_entita_admin(tipo, entita),
        note_admin=note,
        email_admin=email,
        modifiche_admin=modifiche,
        difformita=difformita,
        duplicati=duplicati,
        corsi_disponibili=corsi_disponibili,
        iscrizioni_corso=iscrizioni_corso,
        academy_photo_ids=({r.id for r in db.session.query(IscrizioneCorso.id).filter(
            IscrizioneCorso.corso_id == entita.id, IscrizioneCorso.academy_photo.isnot(None))}
            if tipo == 'Corso' and entita.tipo == 'bls-d' else set()),
        destinatari_aggiornamento_corso=destinatari_aggiornamento_corso,
        persone_disponibili=Persona.query.filter(
            Persona.dati_anonimizzati_il.is_(None),
            Persona.stato == 'attiva',
        ).order_by(Persona.cognome, Persona.nome).all(),
        persona_collegata=persona_collegata,
        storico_persona=storico_persona,
        stati_appuntamento=STATI_APPUNTAMENTO_ADMIN,
        stati_richiesta_azienda=STATI_RICHIESTA_AZIENDA,
        corsi_admin_tipi={k: v for k, v in CORSI_ADMIN_TIPI.items() if not showcase_enabled() or k not in ('baby-first-aid', 'incontro-sonno')},
        formazione_azienda_tipi=FORMAZIONE_AZIENDA_TIPI,
        tipi_proposta_sonno=TIPI_PROPOSTA_SONNO,
        formule_sonno=FORMULE_SONNO,
        fasi_percorso_sonno=FASI_PERCORSO_SONNO,
        stati_pagamento_sonno=STATI_PAGAMENTO_SONNO,
        avvio_lavoro_sonno=avvio_lavoro_sonno,
        paypal_sandbox_payment=(paypal_sleep_sandbox['latest'](entita.id) if tipo == 'CallSonno' else None),
        format_euro=format_euro,
    )


@app.route('/admin/iscrizione-corso/<int:id>/autorizzazione-immagini', methods=['POST'])
@login_required
def aggiungi_autorizzazione_immagini_admin(id):
    if not _csrf_admin_valido():
        abort(400)
    iscrizione = db.get_or_404(IscrizioneCorso, id)
    soggetto_nome = request.form.get('soggetto_nome', '').strip()
    soggetto_tipo = request.form.get('soggetto_tipo', '').strip()
    primo_genitore = request.form.get('primo_genitore_nome', '').strip()
    secondo_genitore = request.form.get('secondo_genitore_nome', '').strip()
    responsabilita_esclusiva = _checkbox_checked('responsabilita_esclusiva')
    finalita = {
        'finalita_didattica': _checkbox_checked('finalita_didattica'),
        'finalita_informativa': _checkbox_checked('finalita_informativa'),
        'finalita_promozionale': _checkbox_checked('finalita_promozionale'),
    }
    canali = {
        'canale_sito': _checkbox_checked('canale_sito'),
        'canale_social': _checkbox_checked('canale_social'),
        'canale_materiali': _checkbox_checked('canale_materiali'),
    }
    note = request.form.get('note', '').strip()
    if not soggetto_nome or len(soggetto_nome) > 160:
        flash('Indica la persona a cui si riferisce l’autorizzazione.', 'error')
        return redirect(_url_dettaglio_admin('IscrizioneCorso', id))
    if soggetto_tipo not in TIPI_SOGGETTO_IMMAGINI:
        flash('Seleziona se l’autorizzazione riguarda un adulto o un minore.', 'error')
        return redirect(_url_dettaglio_admin('IscrizioneCorso', id))
    if not any(finalita.values()) or not any(canali.values()):
        flash('Seleziona almeno una finalità e un canale autorizzato.', 'error')
        return redirect(_url_dettaglio_admin('IscrizioneCorso', id))
    if len(note) > 2000:
        flash('Le note dell’autorizzazione sono troppo lunghe.', 'error')
        return redirect(_url_dettaglio_admin('IscrizioneCorso', id))
    if soggetto_tipo == 'Minore':
        if not primo_genitore:
            flash('Indica il primo esercente la responsabilità genitoriale.', 'error')
            return redirect(_url_dettaglio_admin('IscrizioneCorso', id))
        if responsabilita_esclusiva == bool(secondo_genitore):
            flash(
                'Per un minore indica il secondo genitore oppure dichiara la responsabilità esclusiva.',
                'error',
            )
            return redirect(_url_dettaglio_admin('IscrizioneCorso', id))
    else:
        primo_genitore = ''
        secondo_genitore = ''
        responsabilita_esclusiva = False

    autorizzazione = AutorizzazioneImmagini(
        iscrizione=iscrizione,
        soggetto_nome=soggetto_nome,
        soggetto_tipo=soggetto_tipo,
        primo_genitore_nome=primo_genitore or None,
        secondo_genitore_nome=secondo_genitore or None,
        responsabilita_esclusiva=responsabilita_esclusiva,
        versione_informativa=VERSIONE_INFORMATIVA_PRIVACY,
        note=note or None,
        **finalita,
        **canali,
    )
    db.session.add(autorizzazione)
    db.session.commit()
    registra_modifica(
        'autorizzazione_immagini_registrata',
        'IscrizioneCorso',
        iscrizione.id,
        {'autorizzazione_id': autorizzazione.id, 'soggetto_tipo': soggetto_tipo},
    )
    flash('Autorizzazione immagini registrata per la persona indicata.', 'success')
    return redirect(_url_dettaglio_admin('IscrizioneCorso', id))


@app.route('/admin/autorizzazione-immagini/<int:id>/revoca', methods=['POST'])
@login_required
def revoca_autorizzazione_immagini_admin(id):
    if not _csrf_admin_valido():
        abort(400)
    autorizzazione = db.get_or_404(AutorizzazioneImmagini, id)
    if autorizzazione.revocato_il is None:
        autorizzazione.revocato_il = utc_now()
        db.session.commit()
        registra_modifica(
            'autorizzazione_immagini_revocata',
            'IscrizioneCorso',
            autorizzazione.iscrizione_id,
            {'autorizzazione_id': autorizzazione.id},
        )
        flash('Revoca registrata: interrompi ogni nuovo utilizzo delle immagini.', 'success')
    else:
        flash('La revoca era già stata registrata.', 'success')
    return redirect(_url_dettaglio_admin('IscrizioneCorso', autorizzazione.iscrizione_id))


@app.route('/admin/iscrizione-corso/<int:id>/informativa-terzo', methods=['POST'])
@login_required
def registra_informativa_terzo_admin(id):
    if not _csrf_admin_valido():
        abort(400)
    iscrizione = db.get_or_404(IscrizioneCorso, id)
    destinatario = request.form.get('destinatario', '').strip()
    if not destinatario or len(destinatario) > 160:
        flash('Indica il partner o secondo partecipante informato.', 'error')
        return redirect(_url_dettaglio_admin('IscrizioneCorso', id))
    iscrizione.informativa_terzi_destinatario = destinatario
    iscrizione.informativa_terzi_consegnata_il = utc_now()
    db.session.commit()
    registra_modifica(
        'informativa_privacy_terzo_consegnata',
        'IscrizioneCorso',
        iscrizione.id,
        {'modalita': 'in presenza'},
    )
    flash('Consegna in presenza dell’informativa registrata.', 'success')
    return redirect(_url_dettaglio_admin('IscrizioneCorso', id))


@app.route('/admin/pratica/<tipo>/<int:entita_id>/nota', methods=['POST'])
@login_required
def aggiungi_nota_admin(tipo, entita_id):
    if not _csrf_admin_valido() or _entita_admin(tipo, entita_id) is None:
        abort(400)
    testo = request.form.get('testo', '').strip()
    if not testo or len(testo) > 4000:
        flash('Inserisci una nota da 1 a 4000 caratteri.', 'error')
    else:
        db.session.add(NotaAdmin(entita_tipo=tipo, entita_id=entita_id, testo=testo))
        db.session.commit()
        registra_modifica('nota_aggiunta', tipo, entita_id)
        flash('Nota aggiunta.', 'success')
    return redirect(_url_dettaglio_admin(tipo, entita_id))


@app.route('/admin/pratica/<tipo>/<int:entita_id>/collega-persona', methods=['POST'])
@login_required
def collega_persona_admin(tipo, entita_id):
    if not _csrf_admin_valido() or tipo not in {'Appuntamento', 'CallSonno'}:
        abort(400)
    pratica = _entita_admin(tipo, entita_id)
    if pratica is None:
        abort(404)
    persona = _persona_v2_attiva(request.form.get('persona_id', type=int))
    if not persona:
        flash('Seleziona una persona valida.', 'error')
        return redirect(_url_dettaglio_admin(tipo, entita_id))
    pratica.persona_v2 = persona
    _sync_patient_privacy_consent(persona, tipo, pratica)
    db.session.commit()
    registra_modifica('collegamento_persona_v2', tipo, entita_id, {'persona_v2_id': persona.id})
    flash('Pratica collegata manualmente alla persona.', 'success')
    return redirect(_url_dettaglio_admin(tipo, entita_id))


@app.route('/admin/pratica/<tipo>/<int:entita_id>/crea-paziente', methods=['POST'])
@login_required
def crea_paziente_da_pratica_admin(tipo, entita_id):
    if not _csrf_admin_valido() or tipo not in {'Appuntamento', 'CallSonno'}:
        abort(400)
    pratica = _entita_admin(tipo, entita_id)
    if pratica is None:
        abort(404)
    if pratica.persona_v2:
        flash('La pratica è già collegata a un paziente.', 'error')
        return redirect(_url_dettaglio_admin(tipo, entita_id))
    if pratica.telefono and not _telefono_valido(pratica.telefono):
        flash('Correggi prima il numero di telefono della pratica.', 'error')
        return redirect(_url_dettaglio_admin(tipo, entita_id))
    if pratica.email and not _email_valida(pratica.email):
        flash('Correggi prima l’indirizzo email della pratica.', 'error')
        return redirect(_url_dettaglio_admin(tipo, entita_id))
    try:
        paziente = _crea_persona_v2_da_snapshot(
            pratica.nome,
            pratica.telefono,
            pratica.email or '',
        )
    except PatientDataValidationError as errore:
        flash(str(errore), 'error')
        return redirect(_url_dettaglio_admin(tipo, entita_id))
    pratica.persona_v2 = paziente
    _sync_patient_privacy_consent(paziente, tipo, pratica)
    db.session.commit()
    registra_modifica(
        'creazione_anagrafica_da_pratica',
        'Persona',
        paziente.id,
        {'tipo_pratica': tipo, 'pratica_id': entita_id},
    )
    flash('Paziente creato e pratica collegata.', 'success')
    return redirect(url_for('dettaglio_paziente_admin', id=paziente.id))


@app.route('/admin/paziente/aggiungi', methods=['POST'])
@login_required
def aggiungi_paziente_admin():
    if not _csrf_admin_valido():
        abort(400)
    nome = request.form.get('nome', '').strip()
    cognome = request.form.get('cognome', '').strip()
    telefono = request.form.get('telefono', '').strip()
    email = request.form.get('email', '').strip()
    try:
        nome = normalize_patient_name(nome)
        cognome = normalize_patient_name(cognome)
        codice_fiscale = normalize_tax_code(request.form.get('codice_fiscale', ''))
        sesso_anagrafico = validate_sex_code(request.form.get('sesso_anagrafico', ''))
        telefono_normalizzato = normalize_phone_number(telefono)
        email_normalizzata = normalize_email_address(email)
    except PatientDataValidationError as errore:
        flash(str(errore), 'error')
        return redirect(url_for('admin') + '#admin-pazienti')
    if not nome or not cognome:
        flash('Inserisci nome e cognome del paziente.', 'error')
        return redirect(url_for('admin') + '#admin-pazienti')
    data_nascita = None
    if request.form.get('data_nascita', '').strip():
        try:
            data_nascita = date.fromisoformat(request.form['data_nascita'])
        except ValueError:
            flash('Inserisci una data di nascita valida.', 'error')
            return redirect(url_for('admin') + '#admin-pazienti')
        if data_nascita > local_today():
            flash('La data di nascita non può essere futura.', 'error')
            return redirect(url_for('admin') + '#admin-pazienti')
    if codice_fiscale:
        try:
            esistente = _persona_v2_da_codice_fiscale(codice_fiscale)
        except AmbiguousPatientMatchError as errore:
            flash(str(errore), 'error')
            return redirect(url_for('admin') + '#admin-pazienti')
        if esistente:
            flash('Esiste già un paziente con questo codice fiscale.', 'error')
            return redirect(url_for('dettaglio_paziente_admin', id=esistente.id))
    paziente = Persona(
        nome=nome,
        cognome=cognome,
        data_nascita=data_nascita,
        sesso_anagrafico=sesso_anagrafico,
        codice_fiscale=codice_fiscale,
        anagrafica_da_verificare=False,
    )
    db.session.add(paziente)
    if telefono_normalizzato:
        _imposta_recapito_principale(paziente, 'telefono', telefono)
    if email_normalizzata:
        _imposta_recapito_principale(paziente, 'email', email)
    db.session.commit()
    registra_modifica('creazione_anagrafica', 'Persona', paziente.id)
    flash('Paziente aggiunto all’anagrafica.', 'success')
    return redirect(url_for('dettaglio_paziente_admin', id=paziente.id))


def _campi_anagrafici_persona_da_form():
    valori = {
        'nome': normalize_patient_name(request.form.get('nome', '')),
        'cognome': normalize_patient_name(request.form.get('cognome', '')),
        'codice_fiscale': normalize_tax_code(request.form.get('codice_fiscale', '')),
        'sesso_anagrafico': validate_sex_code(request.form.get('sesso_anagrafico', '')),
        'comune_nascita': normalize_patient_name(request.form.get('comune_nascita', '')),
        'provincia_nascita': (request.form.get('provincia_nascita', '').strip().upper() or None),
        'stato_nascita': normalize_patient_name(request.form.get('stato_nascita', '')),
        'indirizzo_residenza': (request.form.get('indirizzo_residenza', '').strip() or None),
        'cap_residenza': (request.form.get('cap_residenza', '').strip() or None),
        'comune_residenza': normalize_patient_name(request.form.get('comune_residenza', '')),
        'provincia_residenza': (request.form.get('provincia_residenza', '').strip().upper() or None),
        'stato_residenza': normalize_patient_name(request.form.get('stato_residenza', '')),
    }
    data_nascita = request.form.get('data_nascita', '').strip()
    valori['data_nascita'] = date.fromisoformat(data_nascita) if data_nascita else None
    if valori['data_nascita'] and valori['data_nascita'] > local_today():
        raise PatientDataValidationError('La data di nascita non può essere futura.')
    limiti = {
        'provincia_nascita': 10,
        'indirizzo_residenza': 200,
        'cap_residenza': 12,
        'provincia_residenza': 10,
    }
    for campo, limite in limiti.items():
        if valori[campo] and len(valori[campo]) > limite:
            raise PatientDataValidationError(
                f'Il campo {campo.replace("_", " ")} supera il limite consentito.'
            )
    return valori


@app.route('/admin/paziente/<int:id>')
@login_required
def dettaglio_paziente_admin(id):
    paziente = Persona.query.filter(
        Persona.id == id,
        Persona.dati_anonimizzati_il.is_(None),
        Persona.stato.in_(('attiva', 'archiviata')),
    ).first()
    if paziente is None:
        abort(404)
    consensi_privacy = _patient_privacy_history(paziente)
    calendar_requested = request.args.get('calendar') == '1'
    calendar_history_state = {
        'linked': [],
        'candidates': [],
        'page': 1,
        'pages': 1,
        'candidate_total': 0,
        'unavailable': False,
        'partial': False,
    }
    if calendar_requested:
        calendar_history_state = _calendar_patient_history(
            paziente,
            request.args.get('calendar_page', 1, type=int) or 1,
        )
    return render_template(
        'admin_paziente.html',
        paziente=paziente,
        contact_reviews=PatientContactReview.query.filter_by(patient_id=paziente.id, status='pending')
            .order_by(PatientContactReview.created_at, PatientContactReview.id).all(),
        duplicati=_possibili_duplicati_persona(paziente),
        storico_persona=_storico_persona_admin(paziente),
        consensi_privacy=consensi_privacy,
        privacy_accettata=any(
            item['consent'].accettato for item in consensi_privacy
        ),
        calendar_requested=calendar_requested,
        calendar_history_state=calendar_history_state,
    )


@app.post('/admin/paziente/<int:id>/recapiti/<int:review_id>/decisione')
@login_required
def resolve_patient_contact_review(id, review_id):
    if not _csrf_admin_valido():
        abort(400)
    patient = Persona.query.filter_by(id=id, stato='attiva', dati_anonimizzati_il=None).with_for_update().first_or_404()
    review = PatientContactReview.query.filter_by(id=review_id, patient_id=id).with_for_update().first_or_404()
    action = request.form.get('action')
    if action not in {'replace', 'add', 'dismiss'}:
        abort(400)
    if review.status != 'pending':
        abort(409)
    if action == 'replace':
        _imposta_recapito_principale(patient, review.contact_type, review.proposed_value)
    elif action == 'add':
        existing = RecapitoPersona.query.filter_by(persona_id=id, tipo=review.contact_type,
                                                   valore_normalizzato=review.normalized_value).first()
        if existing:
            existing.archiviato_il = None
        else:
            db.session.add(RecapitoPersona(persona=patient, tipo=review.contact_type,
                valore=review.proposed_value, valore_normalizzato=review.normalized_value, principale=False))
    review.status = {'replace': 'accepted', 'add': 'added', 'dismiss': 'dismissed'}[action]
    review.resolved_at = utc_now()
    review.resolved_by_admin_id = current_user.id
    patient.aggiornato_il = utc_now()
    db.session.commit()
    registra_modifica('patient_contact_review_resolved', 'Persona', id,
                     {'review_id': review.id, 'contact_type': review.contact_type, 'action': action})
    flash('Verifica del recapito registrata.', 'success')
    return redirect(url_for('dettaglio_paziente_admin', id=id))


@app.route('/admin/paziente/<int:id>/calendar-decision', methods=['POST'])
@login_required
def decide_patient_calendar_event(id):
    if not _csrf_admin_valido():
        abort(400)
    patient = _persona_v2_attiva(id)
    if patient is None:
        abort(404)
    action = request.form.get('action', '').strip()
    event_id = request.form.get('google_event_id', '').strip()
    if action not in {'link', 'reject', 'unlink'} or not event_id or len(event_id) > 255:
        abort(400)

    redirect_url = (
        url_for(
            'dettaglio_paziente_admin',
            id=patient.id,
            calendar=1,
            calendar_page=max(1, request.form.get('calendar_page', 1, type=int) or 1),
        )
        + '#patient-activity'
    )
    decision = CalendarPatientDecision.query.filter_by(
        persona_id=patient.id,
        google_event_id=event_id,
    ).first()

    if action == 'unlink':
        if decision is None or decision.decision != 'linked':
            flash('Il collegamento Calendar non è più presente.', 'error')
            return redirect(redirect_url)
        db.session.delete(decision)
        db.session.commit()
        registra_modifica(
            'calendar_patient_unlinked',
            'Persona',
            patient.id,
            {'google_event_id': event_id},
        )
        flash('Evento Calendar scollegato dal paziente.', 'success')
        return redirect(redirect_url)

    try:
        event_data = _calendar_get_event(event_id)
    except CalendarReadUnavailable:
        flash('Google Calendar non è disponibile. Nessuna modifica è stata salvata.', 'error')
        return redirect(redirect_url)
    if _calendar_event_is_site_owned(event_data, _site_calendar_event_ids()):
        flash('L’evento appartiene già a un flusso del sito e non può essere collegato qui.', 'error')
        return redirect(redirect_url)
    if not _calendar_event_matches_patient(event_data, patient):
        flash('Il titolo dell’evento è cambiato: ricarica i risultati prima di decidere.', 'error')
        return redirect(redirect_url)

    if action == 'link':
        linked_elsewhere = CalendarPatientDecision.query.filter(
            CalendarPatientDecision.google_event_id == event_id,
            CalendarPatientDecision.decision == 'linked',
            CalendarPatientDecision.persona_id != patient.id,
        ).first()
        if linked_elsewhere:
            flash('Questo evento è già collegato a un’altra anagrafica.', 'error')
            return redirect(redirect_url)
    if decision is None:
        decision = CalendarPatientDecision(
            persona_id=patient.id,
            google_event_id=event_id,
        )
        db.session.add(decision)
    decision.decision = 'linked' if action == 'link' else 'rejected'
    decision.decided_at = utc_now()
    decision.admin_id = current_user.id
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash('L’evento è stato collegato altrove durante la verifica. Ricarica la pagina.', 'error')
        return redirect(redirect_url)
    registra_modifica(
        f'calendar_patient_{decision.decision}',
        'Persona',
        patient.id,
        {'google_event_id': event_id},
    )
    flash(
        'Evento Calendar collegato al paziente.'
        if action == 'link'
        else 'Evento escluso dalle proposte per questo paziente.',
        'success',
    )
    return redirect(redirect_url)


@app.route('/admin/paziente/<int:id>/modifica', methods=['POST'])
@login_required
def modifica_paziente_admin(id):
    if not _csrf_admin_valido():
        abort(400)
    paziente = _persona_v2_attiva(id)
    if paziente is None:
        abort(404)
    try:
        valori = _campi_anagrafici_persona_da_form()
        telefono = request.form.get('telefono', '').strip()
        email = request.form.get('email', '').strip()
        normalize_phone_number(telefono)
        normalize_email_address(email)
    except PatientDataValidationError as errore:
        flash(str(errore), 'error')
        return redirect(url_for('dettaglio_paziente_admin', id=id))
    except ValueError:
        flash('Controlla la data di nascita inserita.', 'error')
        return redirect(url_for('dettaglio_paziente_admin', id=id))
    if not valori['nome'] or not valori['cognome']:
        flash('Inserisci nome e cognome del paziente.', 'error')
        return redirect(url_for('dettaglio_paziente_admin', id=id))
    if valori['codice_fiscale']:
        esistente = Persona.query.filter(
            Persona.id != paziente.id,
            Persona.dati_anonimizzati_il.is_(None),
            db.func.upper(Persona.codice_fiscale) == valori['codice_fiscale'],
        ).first()
        if esistente:
            flash('Il codice fiscale appartiene già a un’altra anagrafica.', 'error')
            return redirect(url_for('dettaglio_paziente_admin', id=id))
    campi_modificati = [
        campo for campo, valore in valori.items()
        if getattr(paziente, campo) != valore
    ]
    telefono_precedente = paziente.telefono
    email_precedente = paziente.email
    for campo, valore in valori.items():
        setattr(paziente, campo, valore)
    _imposta_recapito_principale(paziente, 'telefono', telefono)
    _imposta_recapito_principale(paziente, 'email', email)
    if telefono_precedente != (telefono or None):
        campi_modificati.append('telefono')
    if email_precedente != (email or None):
        campi_modificati.append('email')
    paziente.anagrafica_da_verificare = False
    db.session.commit()
    if campi_modificati:
        registra_modifica(
            'modifica_anagrafica',
            'Persona',
            paziente.id,
            {'campi': sorted(set(campi_modificati))},
        )
    flash('Anagrafica del paziente aggiornata.', 'success')
    return redirect(url_for('dettaglio_paziente_admin', id=id))


@app.route('/admin/pratica/<tipo>/<int:entita_id>/azione', methods=['POST'])
@login_required
def azione_rapida_admin(tipo, entita_id):
    if not _csrf_admin_valido():
        abort(400)
    entita = _entita_admin(tipo, entita_id)
    if entita is None:
        abort(404)
    azione = request.form.get('azione', '')
    etichette = {
        'chiamato': 'Contatto telefonico effettuato.',
        'nessuna_risposta': 'Tentativo di contatto senza risposta.',
        'richiamare': 'Da richiamare.',
        'chiuso': 'Gestione della richiesta chiusa.',
    }
    if azione not in etichette:
        abort(400)
    db.session.add(NotaAdmin(entita_tipo=tipo, entita_id=entita_id, testo=etichette[azione]))
    scadenza = _scadenza_da_form(request.form.get('scadenza'), prossima_scadenza_lavorativa())
    if hasattr(entita, 'scadenza_gestione'):
        entita.scadenza_gestione = None if azione == 'chiuso' else scadenza
    if tipo == 'RichiestaAzienda' and azione == 'chiuso':
        entita.stato = 'Chiusa'
        entita.archiviata_il = entita.archiviata_il or utc_now()
        _sostituisci_attivita_azienda(entita)

    if azione == 'richiamare':
        db.session.add(AttivitaAdmin(
            titolo=f'Richiamare {_nome_entita_admin(tipo, entita)}',
            scadenza=scadenza,
            entita_tipo=tipo,
            entita_id=entita_id,
        ))
    db.session.commit()
    registra_modifica(azione, tipo, entita_id, {'scadenza': scadenza.isoformat() if azione != 'chiuso' else None})
    flash('Azione registrata.', 'success')
    return redirect(_url_dettaglio_admin(tipo, entita_id))


def _sostituisci_attivita_azienda(richiesta, titolo=None, scadenza=None, note=None):
    AttivitaAdmin.query.filter_by(
        entita_tipo='RichiestaAzienda',
        entita_id=richiesta.id,
        stato='Aperta',
    ).update({'stato': 'Chiusa', 'aggiornata_il': utc_now()})
    if titolo:
        db.session.add(AttivitaAdmin(
            titolo=titolo,
            scadenza=scadenza or prossima_scadenza_lavorativa(),
            entita_tipo='RichiestaAzienda',
            entita_id=richiesta.id,
            note=note,
        ))


@app.route('/admin/azienda/<int:id>/stato', methods=['POST'])
@login_required
def aggiorna_stato_richiesta_azienda(id):
    if not _csrf_admin_valido():
        abort(400)
    richiesta = db.get_or_404(RichiestaAzienda, id)
    nuovo_stato = request.form.get('stato', '').strip()
    if nuovo_stato not in STATI_RICHIESTA_AZIENDA:
        abort(400)
    scadenza = _scadenza_da_form(request.form.get('scadenza'))
    prossime_azioni = {
        'Nuova': 'Qualificare richiesta',
        'Contattata': 'Completare la qualificazione',
        'Qualificata': 'Preparare proposta',
        'Proposta inviata': 'Verificare esito proposta',
        'Confermata': 'Programmare il corso riservato',
    }
    stato_precedente = richiesta.stato
    richiesta.stato = nuovo_stato
    richiesta.scadenza_gestione = None if nuovo_stato == 'Chiusa' else scadenza
    richiesta.archiviata_il = (
        richiesta.archiviata_il or utc_now()
        if nuovo_stato == 'Chiusa'
        else None
    )
    titolo = prossime_azioni.get(nuovo_stato)
    if nuovo_stato == 'Confermata' and richiesta.corso_generato_id:
        titolo = None
    _sostituisci_attivita_azienda(
        richiesta,
        f'{titolo} · {richiesta.organizzazione}' if titolo else None,
        scadenza,
    )
    db.session.commit()
    registra_modifica('cambio_stato', 'RichiestaAzienda', richiesta.id, {'da': stato_precedente, 'a': nuovo_stato})
    flash('Stato e prossima attività aggiornati.', 'success')
    return redirect(_url_dettaglio_admin('RichiestaAzienda', richiesta.id))


@app.route('/admin/azienda/<int:id>/invia-proposta', methods=['POST'])
@login_required
def invia_proposta_azienda_admin(id):
    if not _csrf_admin_valido() or request.form.get('conferma_invio') != '1':
        abort(400)
    richiesta = db.get_or_404(RichiestaAzienda, id)
    oggetto = request.form.get('oggetto_email', '').strip()
    corpo = request.form.get('corpo_email', '').strip()
    if not oggetto or len(oggetto) > 255 or not corpo or len(corpo) > 10000:
        flash('Inserisci oggetto e testo della proposta.', 'error')
        return redirect(_url_dettaglio_admin('RichiestaAzienda', richiesta.id))
    try:
        _invia_email_tracciata(
            Message(subject=oggetto, recipients=[richiesta.email], body=corpo),
            'RichiestaAzienda',
            richiesta.id,
        )
        richiesta.stato = 'Proposta inviata'
        richiesta.scadenza_gestione = _scadenza_da_form(request.form.get('scadenza'))
        _sostituisci_attivita_azienda(
            richiesta,
            f'Verificare esito proposta · {richiesta.organizzazione}',
            richiesta.scadenza_gestione,
        )
        db.session.commit()
        registra_modifica('proposta_inviata', 'RichiestaAzienda', richiesta.id, {'oggetto': oggetto})
        flash('Proposta inviata e ricontatto programmato.', 'success')
    except Exception:
        flash('La proposta non è partita. Il testo è conservato nel registro email.', 'error')
    return redirect(_url_dettaglio_admin('RichiestaAzienda', richiesta.id))


@app.route('/admin/azienda/<int:id>/crea-corso', methods=['POST'])
@login_required
def crea_corso_da_richiesta_azienda(id):
    if not _csrf_admin_valido():
        abort(400)
    richiesta = db.get_or_404(RichiestaAzienda, id)
    if richiesta.corso_generato_id:
        flash('Questa richiesta è già collegata a un corso.', 'error')
        return redirect(_url_dettaglio_admin('RichiestaAzienda', richiesta.id))
    tipo = request.form.get('tipo', '').strip()
    titolo = request.form.get('titolo', '').strip()
    data_corso = request.form.get('data', '').strip()
    ora = request.form.get('ora', '').strip()
    luogo = request.form.get('luogo', '').strip()
    try:
        durata_ore = float(request.form.get('durata_ore', ''))
        capienza = int(request.form.get('capienza_massima', ''))
        giorno = datetime.strptime(data_corso, '%Y-%m-%d').date()
        datetime.strptime(ora, '%H:%M')
    except (TypeError, ValueError):
        durata_ore, capienza, giorno = 0, 0, None
    if tipo not in CORSI_ADMIN_TIPI or not titolo or len(titolo) > 200:
        flash('Seleziona una tipologia e inserisci un titolo valido.', 'error')
        return redirect(_url_dettaglio_admin('RichiestaAzienda', richiesta.id))
    if giorno is None or giorno < local_today() or not 0.5 <= durata_ore <= 12 or not 1 <= capienza <= 500 or not luogo:
        flash('Controlla data, ora, durata, capienza e luogo del corso.', 'error')
        return redirect(_url_dettaglio_admin('RichiestaAzienda', richiesta.id))
    corso = Corso(
        titolo=titolo,
        tipo=tipo,
        descrizione=f'Edizione riservata a {richiesta.organizzazione}.',
        data=data_corso,
        ora=ora,
        luogo=luogo,
        durata_ore=durata_ore,
        capienza_massima=capienza,
        stato='Chiuso',
    )
    db.session.add(corso)
    db.session.flush()
    richiesta.corso_generato_id = corso.id
    richiesta.stato = 'Confermata'
    richiesta.scadenza_gestione = None
    _sostituisci_attivita_azienda(richiesta)
    db.session.commit()
    calendar_ok = crea_o_aggiorna_evento_calendario_corso(corso)
    registra_modifica('conversione_in_corso', 'RichiestaAzienda', richiesta.id, {'corso_id': corso.id})
    flash(
        'Corso riservato creato e collegato.' if calendar_ok else 'Corso riservato creato; Calendar richiede verifica.',
        'success' if calendar_ok else 'error',
    )
    return redirect(_url_dettaglio_admin('Corso', corso.id))


@app.route('/admin/appuntamento/aggiungi', methods=['POST'])
@login_required
def aggiungi_appuntamento_admin():
    if not _csrf_admin_valido():
        abort(400)
    risposta_json = request.headers.get('X-Requested-With') == 'XMLHttpRequest'

    def errore_modulo(messaggio, status=422, richiede_conferma=False):
        if risposta_json:
            return jsonify({
                'ok': False,
                'message': messaggio,
                'requires_missing_contacts_confirmation': richiede_conferma,
            }), status
        flash(messaggio, 'error')
        return redirect(url_for('admin') + '#admin-agenda')

    persona_id = request.form.get('persona_id', type=int)
    persona = _persona_v2_attiva(persona_id)
    if persona_id and persona is None:
        return errore_modulo('La persona selezionata non è più disponibile.')
    nome = request.form.get('nome', '').strip() or (persona.nome_completo if persona else '')
    telefono = request.form.get('telefono', '').strip() or (persona.telefono if persona else '') or ''
    email = request.form.get('email', '').strip() or (persona.email if persona else '') or ''
    servizio = request.form.get('servizio', '').strip()
    data_str = request.form.get('data', '').strip()
    ora = request.form.get('ora', '').strip()
    if not ora:
        ora_ore = request.form.get('ora_ore', '').strip()
        ora_minuti = request.form.get('ora_minuti', '').strip()
        if re.fullmatch(r'([01]\d|2[0-3])', ora_ore) and re.fullmatch(r'[0-5]\d', ora_minuti):
            ora = f'{ora_ore}:{ora_minuti}'
    durata = parse_appointment_duration(request.form.get('duration_minutes'))
    if not nome or not servizio or not data_str or not ora or durata is None:
        return errore_modulo('Completa nome, prestazione, data, ora e durata con valori validi.')
    try:
        _intervallo_locale(data_str, ora, durata)
    except (TypeError, ValueError):
        return errore_modulo('Inserisci una data e un orario validi.')
    if telefono and not _telefono_valido(telefono):
        return errore_modulo('Il telefono inserito non è valido: correggilo oppure lascialo vuoto.')
    if email and not _email_valida(email):
        return errore_modulo('L’indirizzo email inserito non è valido: correggilo oppure lascialo vuoto.')

    tax_code = None
    if persona is None:
        try:
            tax_code = normalize_tax_code(request.form.get('codice_fiscale', ''))
            if tax_code and _persona_v2_da_codice_fiscale(tax_code):
                return errore_modulo(
                    'Esiste già una persona con questo codice fiscale. '
                    'Selezionala in Persona esistente.', status=409,
                )
        except PatientDataValidationError as error:
            return errore_modulo(str(error))

    contatti_mancanti = [
        etichetta
        for etichetta, valore in [('telefono', telefono), ('email', email)]
        if not valore
    ]
    if contatti_mancanti and request.form.get('confirm_missing_contacts') != '1':
        elenco = ' e '.join(contatti_mancanti)
        return errore_modulo(
            f'Mancano {elenco}. Conferma se vuoi creare comunque l’appuntamento.',
            status=409,
            richiede_conferma=True,
        )
    if slot_occupato_db(data_str, ora, durata, lock=True) or intervallo_occupato_da_calendario(data_str, ora, durata):
        return errore_modulo('L’intervallo scelto è occupato. Verifica agenda e Calendar.', status=409)
    try:
        billing = read_billing_details(request.form)
    except BillingError as error:
        return errore_modulo(str(error))

    # Il CF appartiene alla scheda paziente: salvala insieme all'appuntamento,
    # senza attendere la conferma e senza copiarlo in note, email o Calendar.
    if persona is None and tax_code:
        try:
            persona = _crea_persona_v2_da_snapshot(nome, telefono, email, tax_code)
        except PatientDataValidationError as error:
            db.session.rollback()
            return errore_modulo(str(error))
    appuntamento = Appuntamento(
        billing_details=billing,
        nome=nome,
        telefono=telefono,
        email=email,
        servizio=servizio,
        data=data_str,
        ora=ora,
        duration_minutes=durata,
        note=request.form.get('note', '').strip(),
        consenso_privacy=_checkbox_checked('consenso_privacy'),
        stato='In attesa',
        scadenza_gestione=_scadenza_da_form(request.form.get('scadenza_gestione')),
        creato_da_admin=True,
        sincronizzazione='non_collegato',
    )
    db.session.add(appuntamento)
    db.session.flush()
    if persona:
        appuntamento.persona_v2 = persona
        _sync_patient_privacy_consent(persona, 'Appuntamento', appuntamento)
    db.session.commit()
    registra_modifica(
        'creazione_admin',
        'Appuntamento',
        appuntamento.id,
        {'contatti_mancanti': contatti_mancanti} if contatti_mancanti else None,
    )
    flash('Appuntamento creato in attesa di conferma.', 'success')
    destinazione = _url_dettaglio_admin('Appuntamento', appuntamento.id)
    if risposta_json:
        return jsonify({'ok': True, 'redirect': destinazione})
    return redirect(destinazione)


@app.route('/admin/appuntamento/<int:id>/sposta-agenda', methods=['POST'])
@login_required
def sposta_appuntamento_agenda_admin(id):
    """Sposta un appuntamento confermato dalla griglia settimanale.

    Il database viene aggiornato soltanto dopo aver ricontrollato disponibilità
    e versione visualizzata dall'admin. Calendar viene sempre riallineato;
    l'email di spostamento parte solo se scelta esplicitamente nel dialog.
    """
    if not _csrf_admin_valido():
        return jsonify({'ok': False, 'message': 'Sessione non valida. Ricarica l’agenda e riprova.'}), 400

    appuntamento = db.get_or_404(Appuntamento, id)
    if appuntamento.archiviato_il is not None or appuntamento.stato != 'Confermato':
        return jsonify({
            'ok': False,
            'message': 'Questo appuntamento non può essere spostato dalla griglia.',
        }), 409
    if appuntamento.sincronizzazione in {'difforme', 'eliminato_esternamente'}:
        return jsonify({
            'ok': False,
            'message': 'Risolvi prima il conflitto con Google Calendar.',
        }), 409

    data_originale = request.form.get('data_originale', '').strip()
    ora_originale = request.form.get('ora_originale', '').strip()
    if data_originale != appuntamento.data or ora_originale != appuntamento.ora:
        return jsonify({
            'ok': False,
            'message': 'L’appuntamento è cambiato dopo l’apertura dell’agenda. Ricarica la pagina prima di spostarlo.',
        }), 409

    nuova_data = request.form.get('data', '').strip()
    nuova_ora = request.form.get('ora', '').strip()
    invia_email = request.form.get('invia_email') == '1'
    durata = appuntamento.duration_minutes or DURATA_SLOT_MINUTI

    try:
        _intervallo_locale(nuova_data, nuova_ora, durata)
    except (TypeError, ValueError):
        return jsonify({'ok': False, 'message': 'Data o orario non validi.'}), 422
    if nuova_data < local_today().isoformat():
        return jsonify({'ok': False, 'message': 'Non puoi spostare un appuntamento nel passato.'}), 422
    if not is_appointment_interval_bookable(nuova_data, nuova_ora, durata):
        return jsonify({
            'ok': False,
            'message': 'Il nuovo intervallo non rientra negli orari disponibili dello studio.',
        }), 422
    if invia_email and not appuntamento.email:
        return jsonify({
            'ok': False,
            'message': 'Questo paziente non ha un indirizzo email: conferma lo spostamento senza mail.',
            'requires_without_email': True,
        }), 422

    if nuova_data == appuntamento.data and nuova_ora == appuntamento.ora:
        return jsonify({
            'ok': True,
            'message': 'L’appuntamento è già in questo orario.',
            'data': appuntamento.data,
            'ora': appuntamento.ora,
            'calendar_ok': True,
            'email_sent': None,
        })

    occupato = (
        slot_occupato_db(
            nuova_data,
            nuova_ora,
            durata,
            ignore_appuntamento_id=appuntamento.id,
            lock=True,
        )
        or intervallo_occupato_da_calendario(
            nuova_data,
            nuova_ora,
            durata,
            ignore_google_event_id=appuntamento.google_event_id,
        )
    )
    if occupato:
        return jsonify({
            'ok': False,
            'message': 'Il nuovo intervallo è occupato. L’appuntamento non è stato spostato.',
        }), 409

    prima = {
        'data': appuntamento.data,
        'ora': appuntamento.ora,
        'durata_minuti': durata,
    }
    appuntamento.data = nuova_data
    appuntamento.ora = nuova_ora
    db.session.commit()

    calendar_ok = crea_o_aggiorna_evento_calendario(appuntamento)
    email_ok = invia_email_spostamento(appuntamento) if invia_email else None
    registra_modifica(
        'spostamento_drag_agenda',
        'Appuntamento',
        appuntamento.id,
        {
            'prima': prima,
            'dopo': {
                'data': nuova_data,
                'ora': nuova_ora,
                'durata_minuti': durata,
            },
            'email_richiesta': invia_email,
            'email_inviata': email_ok,
            'calendar_ok': calendar_ok,
        },
    )

    if not calendar_ok:
        messaggio = 'Spostamento salvato, ma Google Calendar richiede verifica.'
    elif invia_email and not email_ok:
        messaggio = 'Spostamento salvato e Calendar aggiornato, ma la mail non è partita.'
    elif invia_email:
        messaggio = 'Appuntamento spostato, Calendar aggiornato e mail inviata al paziente.'
    else:
        messaggio = 'Appuntamento spostato e Calendar aggiornato senza inviare mail.'

    return jsonify({
        'ok': True,
        'message': messaggio,
        'data': appuntamento.data,
        'ora': appuntamento.ora,
        'calendar_ok': calendar_ok,
        'email_sent': email_ok,
        'sincronizzazione': appuntamento.sincronizzazione,
    })



@app.route('/admin/appuntamento/<int:id>/modifica-agenda', methods=['POST'])
@login_required
def update_appointment_from_week_admin(id):
    """Modifica un appuntamento dal pannello rapido della settimana."""
    if not _csrf_admin_valido():
        return jsonify({
            'ok': False,
            'message': 'Sessione non valida. Ricarica l’agenda e riprova.',
        }), 400

    appuntamento = db.get_or_404(Appuntamento, id)
    if appuntamento.archiviato_il is not None or appuntamento.stato == 'Annullato':
        return jsonify({
            'ok': False,
            'message': 'Questo appuntamento non è più modificabile.',
        }), 409
    if appuntamento.sincronizzazione in {'difforme', 'eliminato_esternamente'}:
        return jsonify({
            'ok': False,
            'message': 'Risolvi prima il conflitto con Google Calendar.',
        }), 409

    original_duration = parse_appointment_duration(
        request.form.get('original_duration')
    )
    if (
        request.form.get('original_name', '') != appuntamento.nome
        or request.form.get('original_service', '') != appuntamento.servizio
        or request.form.get('original_date', '') != appuntamento.data
        or request.form.get('original_time', '') != appuntamento.ora
        or original_duration
        != (appuntamento.duration_minutes or DURATA_SLOT_MINUTI)
        or request.form.get('original_note', '') != (appuntamento.note or '')
    ):
        return jsonify({
            'ok': False,
            'message': (
                'L’appuntamento è cambiato dopo l’apertura dell’agenda. '
                'Ricarica la pagina prima di modificarlo.'
            ),
        }), 409

    nome = request.form.get('nome', '').strip()
    servizio = request.form.get('servizio', '').strip()
    data_str = request.form.get('data', '').strip()
    ora = request.form.get('ora', '').strip()
    durata = parse_appointment_duration(request.form.get('duration_minutes'))
    note = request.form.get('note', '').strip()

    if not nome or len(nome) > 100:
        return jsonify({'ok': False, 'message': 'Inserisci un nome valido.'}), 422
    if servizio not in SERVIZI_VALIDI:
        return jsonify({'ok': False, 'message': 'Seleziona una prestazione valida.'}), 422
    if durata is None:
        return jsonify({'ok': False, 'message': 'Inserisci una durata valida.'}), 422

    try:
        _intervallo_locale(data_str, ora, durata)
    except (TypeError, ValueError):
        return jsonify({'ok': False, 'message': 'Data o orario non validi.'}), 422

    if data_str < local_today().isoformat():
        return jsonify({
            'ok': False,
            'message': 'Non puoi spostare un appuntamento nel passato.',
        }), 422

    if not is_appointment_interval_bookable(data_str, ora, durata):
        return jsonify({
            'ok': False,
            'message': 'L’intervallo non rientra negli orari disponibili dello studio.',
        }), 422

    occupato = (
        slot_occupato_db(
            data_str,
            ora,
            durata,
            ignore_appuntamento_id=appuntamento.id,
            lock=True,
        )
        or intervallo_occupato_da_calendario(
            data_str,
            ora,
            durata,
            ignore_google_event_id=appuntamento.google_event_id,
        )
    )
    stesso_slot = (
        data_str == appuntamento.data
        and ora == appuntamento.ora
        and durata == (appuntamento.duration_minutes or DURATA_SLOT_MINUTI)
    )
    if occupato and not stesso_slot:
        return jsonify({
            'ok': False,
            'message': 'Il nuovo intervallo è occupato. Nessuna modifica salvata.',
        }), 409

    prima = {
        'nome': appuntamento.nome,
        'servizio': appuntamento.servizio,
        'data': appuntamento.data,
        'ora': appuntamento.ora,
        'durata_minuti': appuntamento.duration_minutes or DURATA_SLOT_MINUTI,
        'note': appuntamento.note,
    }

    appuntamento.nome = nome
    appuntamento.servizio = servizio
    appuntamento.data = data_str
    appuntamento.ora = ora
    appuntamento.duration_minutes = durata
    appuntamento.note = note or None
    db.session.commit()

    calendar_ok = True
    if appuntamento.stato == 'Confermato':
        calendar_ok = crea_o_aggiorna_evento_calendario(appuntamento)

    registra_modifica(
        'modifica_rapida_agenda',
        'Appuntamento',
        appuntamento.id,
        {
            'prima': prima,
            'dopo': {
                'nome': nome,
                'servizio': servizio,
                'data': data_str,
                'ora': ora,
                'durata_minuti': durata,
                'note': note or None,
            },
            'calendar_ok': calendar_ok,
        },
    )

    return jsonify({
        'ok': True,
        'message': (
            'Appuntamento aggiornato.'
            if calendar_ok
            else 'Appuntamento aggiornato; Google Calendar richiede verifica.'
        ),
        'calendar_ok': calendar_ok,
    })


@app.route('/admin/appuntamento/<int:id>/elimina-agenda', methods=['POST'])
@login_required
def cancel_appointment_from_week_admin(id):
    """Annulla dalla settimana senza cancellare lo storico della pratica."""
    if not _csrf_admin_valido():
        return jsonify({
            'ok': False,
            'message': 'Sessione non valida. Ricarica l’agenda e riprova.',
        }), 400

    appuntamento = db.get_or_404(Appuntamento, id)
    if appuntamento.archiviato_il is not None:
        return jsonify({
            'ok': False,
            'message': 'Questo appuntamento è già archiviato.',
        }), 409
    if appuntamento.stato == 'Annullato':
        return jsonify({'ok': True, 'message': 'Appuntamento già annullato.'})

    stato_precedente = appuntamento.stato
    google_event_id = appuntamento.google_event_id
    appuntamento.stato = 'Annullato'
    db.session.commit()
    calendar_ok = elimina_evento_calendario(appuntamento)
    registra_modifica(
        'eliminazione_rapida_agenda',
        'Appuntamento',
        appuntamento.id,
        {
            'stato_precedente': stato_precedente,
            'google_event_id': google_event_id,
            'email_inviata': False,
            'calendar_ok': calendar_ok,
        },
    )
    return jsonify({
        'ok': True,
        'message': (
            'Appuntamento annullato e rimosso dall’agenda.'
            if calendar_ok
            else 'Appuntamento annullato; Google Calendar richiede verifica.'
        ),
        'calendar_ok': calendar_ok,
    })


def _editable_external_calendar_event(event_id):
    """Restituisce Calendar e servizio solo per eventi non collegati al DB."""
    if not event_id or len(event_id) > 255:
        return None, None, (
            jsonify({'ok': False, 'message': 'Evento Calendar non valido.'}),
            422,
        )
    for _, modello, _, _ in _modelli_sincronizzabili():
        if modello.query.filter(modello.google_event_id == event_id).first():
            return None, None, (
                jsonify({
                    'ok': False,
                    'message': 'Questo evento è collegato a una pratica del sito: usa la relativa scheda.',
                }),
                409,
            )
    calendar_id = app.config.get('GOOGLE_CALENDAR_ID')
    servizio = _ottieni_servizio_calendario()
    if not calendar_id or servizio is None:
        return None, None, (
            jsonify({
                'ok': False,
                'message': 'Google Calendar non è disponibile in questo momento.',
            }),
            503,
        )
    return calendar_id, servizio, None


@app.route('/admin/calendar-esterno/modifica-agenda', methods=['POST'])
@login_required
def update_external_calendar_event_admin():
    """Modifica titolo, descrizione e slot di un evento esterno Calendar."""
    if not _csrf_admin_valido():
        return jsonify({
            'ok': False,
            'message': 'Sessione non valida. Ricarica l’agenda e riprova.',
        }), 400

    event_id = request.form.get('event_id', '').strip()
    calendar_id, servizio, errore = _editable_external_calendar_event(event_id)
    if errore:
        return errore

    titolo = request.form.get('titolo', '').strip()
    descrizione = request.form.get('note', '').strip()
    data_str = request.form.get('data', '').strip()
    ora = request.form.get('ora', '').strip()
    durata = parse_appointment_duration(request.form.get('duration_minutes'))

    if not titolo or len(titolo) > 300:
        return jsonify({'ok': False, 'message': 'Inserisci un titolo valido.'}), 422
    if durata is None:
        return jsonify({'ok': False, 'message': 'Inserisci una durata valida.'}), 422

    try:
        nuovo_inizio, nuovo_fine = _intervallo_locale(data_str, ora, durata)
    except (TypeError, ValueError):
        return jsonify({'ok': False, 'message': 'Data o orario non validi.'}), 422

    if data_str < local_today().isoformat():
        return jsonify({
            'ok': False,
            'message': 'Non puoi spostare un evento nel passato.',
        }), 422

    try:
        remoto = _esegui_richiesta_calendario(
            servizio.events().get(
                calendarId=calendar_id,
                eventId=event_id,
            ),
            ignora_assenza_evento=True,
        )
    except Exception:
        return jsonify({
            'ok': False,
            'message': 'Non riesco a rileggere l’evento Calendar. Riprova.',
        }), 502

    if not isinstance(remoto, dict) or remoto.get('status') == 'cancelled':
        return jsonify({
            'ok': False,
            'message': 'L’evento non è più disponibile su Google Calendar.',
        }), 409

    start_remoto = remoto.get('start') or {}
    end_remoto = remoto.get('end') or {}
    if not start_remoto.get('dateTime') or not end_remoto.get('dateTime'):
        return jsonify({
            'ok': False,
            'message': 'Gli eventi giornalieri non possono essere modificati dalla griglia oraria.',
        }), 409

    intervallo_corrente = _intervallo_da_evento_google(remoto)
    if not intervallo_corrente:
        return jsonify({
            'ok': False,
            'message': 'L’orario dell’evento Calendar non è leggibile. Ricarica l’agenda.',
        }), 409
    if (
        request.form.get('original_title', '')
        != (remoto.get('summary') or 'Impegno esterno')
        or request.form.get('original_note', '')
        != (remoto.get('description') or '')
        or request.form.get('original_date', '')
        != intervallo_corrente[0].date().isoformat()
        or request.form.get('original_time', '')
        != intervallo_corrente[0].strftime('%H:%M')
        or request.form.get('original_end', '')
        != intervallo_corrente[1].strftime('%H:%M')
    ):
        return jsonify({
            'ok': False,
            'message': (
                'L’evento è cambiato su Calendar dopo l’apertura dell’agenda. '
                'Ricarica la pagina prima di modificarlo.'
            ),
        }), 409

    if (
        slot_occupato_db(data_str, ora, durata, lock=True)
        or intervallo_occupato_da_calendario(
            data_str,
            ora,
            durata,
            ignore_google_event_id=event_id,
        )
    ):
        stesso_slot = bool(
            intervallo_corrente
            and intervallo_corrente[0].date().isoformat() == data_str
            and intervallo_corrente[0].strftime('%H:%M') == ora
            and int(
                (intervallo_corrente[1] - intervallo_corrente[0]).total_seconds()
                // 60
            ) == durata
        )
        if not stesso_slot:
            return jsonify({
                'ok': False,
                'message': 'Il nuovo intervallo è occupato. Nessuna modifica salvata.',
            }), 409

    timezone_evento = (
        start_remoto.get('timeZone')
        or end_remoto.get('timeZone')
        or getattr(FUSO_ORARIO, 'key', 'Europe/Rome')
    )
    corpo = {
        'summary': titolo,
        'description': descrizione,
        'start': {
            'dateTime': nuovo_inizio.isoformat(timespec='seconds'),
            'timeZone': timezone_evento,
        },
        'end': {
            'dateTime': nuovo_fine.isoformat(timespec='seconds'),
            'timeZone': timezone_evento,
        },
    }

    try:
        aggiornato = _esegui_richiesta_calendario(
            servizio.events().patch(
                calendarId=calendar_id,
                eventId=event_id,
                body=corpo,
                sendUpdates='none',
            )
        )
    except Exception:
        return jsonify({
            'ok': False,
            'message': 'Google Calendar non ha confermato la modifica.',
        }), 502

    if not isinstance(aggiornato, dict):
        return jsonify({
            'ok': False,
            'message': 'Google Calendar ha restituito una risposta non valida.',
        }), 502

    _invalida_cache_calendario()
    registra_evento(
        'google_calendar',
        'successo',
        'Evento esterno modificato dal pannello rapido agenda.',
        dettagli={'google_event_id': event_id},
    )
    return jsonify({
        'ok': True,
        'message': 'Evento Calendar aggiornato.',
        'calendar_ok': True,
    })


@app.route('/admin/calendar-esterno/elimina-agenda', methods=['POST'])
@login_required
def delete_external_calendar_event_admin():
    """Elimina da Calendar un evento esterno dopo conferma esplicita nel client."""
    if not _csrf_admin_valido():
        return jsonify({
            'ok': False,
            'message': 'Sessione non valida. Ricarica l’agenda e riprova.',
        }), 400

    event_id = request.form.get('event_id', '').strip()
    calendar_id, servizio, errore = _editable_external_calendar_event(event_id)
    if errore:
        return errore

    try:
        _esegui_richiesta_calendario(
            servizio.events().delete(
                calendarId=calendar_id,
                eventId=event_id,
                sendUpdates='none',
            ),
            ignora_assenza_evento=True,
        )
    except Exception:
        return jsonify({
            'ok': False,
            'message': 'Google Calendar non ha confermato l’eliminazione.',
        }), 502

    _invalida_cache_calendario()
    registra_evento(
        'google_calendar',
        'successo',
        'Evento esterno eliminato dal pannello rapido agenda.',
        dettagli={'google_event_id': event_id},
    )
    return jsonify({
        'ok': True,
        'message': 'Evento eliminato da Google Calendar.',
        'calendar_ok': True,
    })


@app.route('/admin/calendar-esterno/sposta-agenda', methods=['POST'])
@login_required
def sposta_evento_calendar_esterno_admin():
    # Sposta un evento Calendar/Arzamed non collegato a una pratica locale.
    if not _csrf_admin_valido():
        return jsonify({
            'ok': False,
            'message': 'Sessione non valida. Ricarica l’agenda e riprova.',
        }), 400

    event_id = request.form.get('event_id', '').strip()
    if not event_id or len(event_id) > 255:
        return jsonify({'ok': False, 'message': 'Evento Calendar non valido.'}), 422

    # Gli eventi già collegati al DB devono usare il flusso della pratica locale.
    for _, modello, _, _ in _modelli_sincronizzabili():
        if modello.query.filter(modello.google_event_id == event_id).first():
            return jsonify({
                'ok': False,
                'message': 'Questo evento è collegato a una pratica del sito: spostalo dalla relativa scheda.',
            }), 409

    calendar_id = app.config.get('GOOGLE_CALENDAR_ID')
    servizio = _ottieni_servizio_calendario()
    if not calendar_id or servizio is None:
        return jsonify({
            'ok': False,
            'message': 'Google Calendar non è disponibile in questo momento.',
        }), 503

    try:
        remoto = _esegui_richiesta_calendario(
            servizio.events().get(
                calendarId=calendar_id,
                eventId=event_id,
            ),
            ignora_assenza_evento=True,
        )
    except Exception as errore:
        registra_evento(
            'google_calendar',
            'errore',
            'Lettura evento esterno fallita durante uno spostamento da agenda.',
            dettagli={
                'google_event_id': event_id,
                'errore': type(errore).__name__,
            },
        )
        return jsonify({
            'ok': False,
            'message': 'Non riesco a verificare l’evento su Google Calendar. Riprova.',
        }), 502

    if not isinstance(remoto, dict) or remoto.get('status') == 'cancelled':
        return jsonify({
            'ok': False,
            'message': 'L’evento non è più disponibile su Google Calendar. Ricarica l’agenda.',
        }), 409

    start_remoto = remoto.get('start') or {}
    end_remoto = remoto.get('end') or {}
    if not start_remoto.get('dateTime') or not end_remoto.get('dateTime'):
        return jsonify({
            'ok': False,
            'message': 'Gli eventi giornalieri non possono essere spostati dalla griglia oraria.',
        }), 409

    intervallo_originale = _intervallo_da_evento_google(remoto)
    if not intervallo_originale:
        return jsonify({
            'ok': False,
            'message': 'L’orario dell’evento Calendar non è leggibile. Ricarica l’agenda.',
        }), 409

    inizio_originale, fine_originale, _ = intervallo_originale
    data_originale = request.form.get('data_originale', '').strip()
    ora_originale = request.form.get('ora_originale', '').strip()
    fine_originale_form = request.form.get('fine_originale', '').strip()
    if (
        data_originale != inizio_originale.date().isoformat()
        or ora_originale != inizio_originale.strftime('%H:%M')
        or fine_originale_form != fine_originale.strftime('%H:%M')
    ):
        return jsonify({
            'ok': False,
            'message': 'L’evento è cambiato su Calendar dopo l’apertura dell’agenda. Ricarica la pagina.',
        }), 409

    if request.form.get('invia_email') == '1':
        return jsonify({
            'ok': False,
            'message': 'L’evento arriva da Calendar/Arzamed e non ha una mail paziente collegata nel sito. Conferma senza mail.',
            'requires_without_email': True,
        }), 422

    durata = int((fine_originale - inizio_originale).total_seconds() // 60)
    if durata <= 0 or durata > (15 * 60):
        return jsonify({
            'ok': False,
            'message': 'La durata dell’evento non è compatibile con la griglia settimanale.',
        }), 422

    nuova_data = request.form.get('data', '').strip()
    nuova_ora = request.form.get('ora', '').strip()
    try:
        nuovo_inizio, nuovo_fine = _intervallo_locale(
            nuova_data,
            nuova_ora,
            durata,
        )
    except (TypeError, ValueError):
        return jsonify({'ok': False, 'message': 'Data o orario non validi.'}), 422

    if nuova_data < local_today().isoformat():
        return jsonify({
            'ok': False,
            'message': 'Non puoi spostare un evento nel passato.',
        }), 422

    limite_inizio = nuovo_inizio.replace(
        hour=7,
        minute=0,
        second=0,
        microsecond=0,
    )
    limite_fine = nuovo_inizio.replace(
        hour=22,
        minute=0,
        second=0,
        microsecond=0,
    )
    if nuovo_inizio < limite_inizio or nuovo_fine > limite_fine:
        return jsonify({
            'ok': False,
            'message': 'Sposta l’evento tra le 07:00 e le 22:00, entro la griglia visibile.',
        }), 422

    if nuova_data == data_originale and nuova_ora == ora_originale:
        return jsonify({
            'ok': True,
            'message': 'L’evento è già in questo orario.',
            'data': nuova_data,
            'ora': nuova_ora,
            'calendar_ok': True,
            'email_sent': None,
        })

    if (
        slot_occupato_db(nuova_data, nuova_ora, durata, lock=True)
        or intervallo_occupato_da_calendario(
            nuova_data,
            nuova_ora,
            durata,
            ignore_google_event_id=event_id,
        )
    ):
        return jsonify({
            'ok': False,
            'message': 'Il nuovo intervallo è occupato. L’evento non è stato spostato.',
        }), 409

    timezone_evento = (
        start_remoto.get('timeZone')
        or end_remoto.get('timeZone')
        or getattr(FUSO_ORARIO, 'key', 'Europe/Rome')
    )
    corpo = {
        'start': {
            'dateTime': nuovo_inizio.isoformat(timespec='seconds'),
            'timeZone': timezone_evento,
        },
        'end': {
            'dateTime': nuovo_fine.isoformat(timespec='seconds'),
            'timeZone': timezone_evento,
        },
    }

    try:
        aggiornato = _esegui_richiesta_calendario(
            servizio.events().patch(
                calendarId=calendar_id,
                eventId=event_id,
                body=corpo,
                sendUpdates='none',
            )
        )
    except Exception as errore:
        registra_evento(
            'google_calendar',
            'errore',
            'Spostamento evento esterno Calendar fallito.',
            dettagli={
                'google_event_id': event_id,
                'errore': type(errore).__name__,
            },
        )
        return jsonify({
            'ok': False,
            'message': 'Google Calendar non ha confermato lo spostamento. Nessun dato locale è stato modificato.',
        }), 502

    if not isinstance(aggiornato, dict):
        return jsonify({
            'ok': False,
            'message': 'Google Calendar ha restituito una risposta non valida. Ricarica l’agenda prima di riprovare.',
        }), 502

    _invalida_cache_calendario()
    registra_evento(
        'google_calendar',
        'successo',
        'Evento esterno spostato dalla griglia settimanale.',
        dettagli={
            'google_event_id': event_id,
            'prima': {
                'data': data_originale,
                'ora': ora_originale,
                'fine': fine_originale_form,
            },
            'dopo': {
                'data': nuova_data,
                'ora': nuova_ora,
                'fine': nuovo_fine.strftime('%H:%M'),
            },
        },
    )
    return jsonify({
        'ok': True,
        'message': 'Evento spostato su Google Calendar senza invio mail dal sito.',
        'data': nuova_data,
        'ora': nuova_ora,
        'calendar_ok': True,
        'email_sent': None,
        'sincronizzazione': 'esterno',
    })


@app.route('/admin/blocco/aggiungi', methods=['POST'])
@login_required
def aggiungi_blocco_admin():
    if not _csrf_admin_valido():
        abort(400)
    durata = parse_appointment_duration(request.form.get('durata_minuti'))
    blocco = BloccoAgenda(
        titolo=request.form.get('titolo', '').strip() or 'Pausa studio',
        data=request.form.get('data', '').strip(),
        ora=request.form.get('ora', '').strip(),
        durata_minuti=durata or 30,
        note=request.form.get('note', '').strip(),
    )
    try:
        _intervallo_locale(blocco.data, blocco.ora, blocco.durata_minuti)
    except (TypeError, ValueError):
        flash('Inserisci data, ora e durata valide.', 'error')
        return redirect(url_for('admin') + '#admin-agenda')
    db.session.add(blocco)
    db.session.commit()
    registra_modifica('creazione', 'BloccoAgenda', blocco.id)
    sincronizzato = crea_o_aggiorna_evento_calendario_blocco(blocco)
    flash('Blocco aggiunto all’agenda.' if sincronizzato else 'Blocco salvato; sincronizzazione Calendar da verificare.', 'success' if sincronizzato else 'error')
    return redirect(url_for('admin', data=blocco.data) + '#admin-agenda')


@app.route('/admin/blocco/<int:id>/archivia', methods=['POST'])
@login_required
def archivia_blocco_admin(id):
    if not _csrf_admin_valido():
        abort(400)
    blocco = db.get_or_404(BloccoAgenda, id)
    blocco.archiviato_il = utc_now()
    db.session.commit()
    elimina_evento_calendario_generico(blocco, 'BloccoAgenda')
    registra_modifica('archiviazione', 'BloccoAgenda', blocco.id)
    flash('Blocco archiviato.', 'success')
    return redirect(url_for('admin') + '#admin-agenda')


@app.route('/admin/attivita/aggiungi', methods=['POST'])
@login_required
def aggiungi_attivita_admin():
    if not _csrf_admin_valido():
        abort(400)
    titolo = request.form.get('titolo', '').strip()
    if not titolo:
        flash('Inserisci il titolo dell’attività.', 'error')
        return redirect(url_for('admin') + '#admin-attivita')
    attivita = AttivitaAdmin(
        titolo=titolo,
        scadenza=_scadenza_da_form(request.form.get('scadenza')),
        note=request.form.get('note', '').strip(),
    )
    db.session.add(attivita)
    db.session.commit()
    registra_modifica('creazione', 'AttivitaAdmin', attivita.id)
    return redirect(url_for('admin') + '#admin-attivita')


@app.route('/admin/attivita/<int:id>/chiudi', methods=['POST'])
@login_required
def chiudi_attivita_admin(id):
    if not _csrf_admin_valido():
        abort(400)
    attivita = db.get_or_404(AttivitaAdmin, id)
    attivita.stato = 'Chiusa'
    db.session.commit()
    registra_modifica('chiusura', 'AttivitaAdmin', attivita.id)
    return redirect(url_for('admin') + '#admin-attivita')


@app.route('/admin/errore/<int:id>/risolvi', methods=['POST'])
@login_required
def risolvi_errore_admin(id):
    if not _csrf_admin_valido():
        abort(400)
    evento = db.get_or_404(RegistroEvento, id)
    entita = _entita_admin(evento.entita_tipo, evento.entita_id)
    if (
        evento.categoria == 'riconciliazione_calendar'
        and entita is not None
        and getattr(entita, 'sincronizzazione', None) in {
            'difforme', 'eliminato_esternamente'
        }
    ):
        flash(
            'Il conflitto Calendar richiede una decisione sulla pratica e non può essere segnato come risolto.',
            'error',
        )
        return redirect(_url_dettaglio_admin(evento.entita_tipo, evento.entita_id))
    nota = request.form.get('nota_risoluzione', '').strip()
    if not nota:
        flash('La nota di risoluzione è obbligatoria.', 'error')
        return redirect(url_for('admin') + '#admin-errori')
    evento.risolto_il = utc_now()
    evento.nota_risoluzione = nota
    db.session.commit()
    registra_modifica('risoluzione_errore', 'RegistroEvento', evento.id)
    return redirect(url_for('admin') + '#admin-errori')


def _sincronizza_entita_admin(tipo, entita):
    return _sincronizza_entita_calendar(tipo, entita)


@app.route('/admin/calendar/riconcilia', methods=['POST'])
@login_required
def riconcilia_calendario_admin():
    if not _csrf_admin_valido():
        abort(400)
    risultato = riconcilia_calendario()
    _segna_riconciliazione_admin_fresca()
    if risultato['errore']:
        flash(risultato['errore'], 'error')
    else:
        flash(f"Controllati {risultato['controllati']} eventi: {risultato['difformi']} difformi, {risultato['mancanti']} mancanti.", 'success')
    return redirect(url_for('admin') + '#admin-errori')


@app.route('/admin/calendar/sincronizza', methods=['POST'])
@login_required
def sincronizza_selezionati_admin():
    if not _csrf_admin_valido():
        abort(400)
    selezionati = request.form.getlist('elementi')
    riusciti = 0
    for valore in selezionati:
        try:
            tipo, id_str = valore.split(':', 1)
            entita = _entita_admin(tipo, int(id_str))
        except (ValueError, TypeError):
            continue
        if (
            entita
            and getattr(entita, 'sincronizzazione', None) not in {
                'difforme', 'eliminato_esternamente'
            }
            and _sincronizza_entita_admin(tipo, entita)
        ):
            riusciti += 1
            registra_modifica('forza_sincronizzazione', tipo, entita.id)
    flash(f'Sincronizzati {riusciti} elementi su {len(selezionati)} selezionati.', 'success' if riusciti == len(selezionati) else 'error')
    return redirect(url_for('admin') + '#admin-errori')


@app.route('/admin/calendar/forza/<tipo>/<int:entita_id>', methods=['POST'])
@login_required
def forza_calendar_admin(tipo, entita_id):
    if not _csrf_admin_valido():
        abort(400)
    entita = _entita_admin(tipo, entita_id)
    if entita is None:
        abort(404)
    if entita.sincronizzazione == 'eliminato_esternamente':
        riuscito = _ripristina_evento_calendar(tipo, entita)
        messaggio = (
            'Evento ripristinato su Calendar senza inviare nuove comunicazioni.'
            if riuscito
            else 'Ripristino Calendar non riuscito; il dato locale resta invariato e verrà ritentato.'
        )
    else:
        riuscito = _sincronizza_entita_admin(tipo, entita)
        if riuscito:
            _chiudi_anomalie_sync(
                tipo,
                entita_id,
                'Dati del sito confermati e riscritti su Calendar.',
            )
            db.session.commit()
        registra_modifica('sovrascrittura_calendar', tipo, entita_id, {'esito': riuscito})
        messaggio = 'Dati del sito riscritti su Calendar.' if riuscito else 'Scrittura Calendar fallita.'
    flash(messaggio, 'success' if riuscito else 'error')
    return redirect(_url_dettaglio_admin(tipo, entita_id))


def _ripristina_evento_calendar(tipo, entita):
    precedente_google_event_id = entita.google_event_id
    entita.google_event_id = None
    entita.sincronizzazione = 'da_sincronizzare'
    if hasattr(entita, 'difformita_calendario'):
        entita.difformita_calendario = None
    db.session.commit()
    riuscito = _sincronizza_entita_admin(tipo, entita)
    if riuscito:
        _chiudi_anomalie_sync(
            tipo,
            entita.id,
            'Evento eliminato esternamente e ripristinato su Calendar.',
        )
        db.session.commit()
    registra_modifica(
        'ripristino_calendar',
        tipo,
        entita.id,
        {
            'esito': riuscito,
            'google_event_id_precedente': precedente_google_event_id,
            'google_event_id_nuovo': entita.google_event_id,
        },
    )
    return riuscito


def _evento_calendar_collegato(entita):
    calendar_id = app.config.get('GOOGLE_CALENDAR_ID')
    servizio = _ottieni_servizio_calendario()
    if not calendar_id or servizio is None or not entita.google_event_id:
        raise RuntimeError('Google Calendar non è disponibile.')
    return _esegui_richiesta_calendario(
        servizio.events().get(
            calendarId=calendar_id,
            eventId=entita.google_event_id,
        ),
        ignora_assenza_evento=True,
    )


@app.route('/admin/calendar/accetta/<tipo>/<int:entita_id>', methods=['POST'])
@login_required
def accetta_calendar_admin(tipo, entita_id):
    if not _csrf_admin_valido() or tipo not in {'Appuntamento', 'CallSonno'}:
        abort(400)
    entita = _entita_admin(tipo, entita_id)
    if entita is None:
        abort(404)
    if entita.sincronizzazione != 'difforme':
        flash('La pratica non presenta più una modifica Calendar da accettare.', 'error')
        return redirect(_url_dettaglio_admin(tipo, entita_id))

    try:
        remoto = _evento_calendar_collegato(entita)
    except Exception as errore:
        flash(f'Calendar non disponibile: {type(errore).__name__}. Il dato locale non è stato modificato.', 'error')
        return redirect(_url_dettaglio_admin(tipo, entita_id))
    if not isinstance(remoto, dict):
        flash('Calendar ha restituito una risposta non valida. Il dato locale non è stato modificato.', 'error')
        return redirect(_url_dettaglio_admin(tipo, entita_id))
    if remoto.get('status') == 'cancelled':
        _segna_evento_eliminato_esternamente(tipo, entita)
        flash('L’evento risulta eliminato: scegli se ripristinarlo o annullare la pratica.', 'error')
        return redirect(_url_dettaglio_admin(tipo, entita_id))

    start = remoto.get('start') or {}
    end = remoto.get('end') or {}
    if not start.get('dateTime') or not end.get('dateTime'):
        flash('Un evento senza orario preciso non può essere applicato automaticamente alla pratica.', 'error')
        return redirect(_url_dettaglio_admin(tipo, entita_id))
    intervallo = _intervallo_da_evento_google(remoto)
    if not intervallo:
        flash('Calendar non ha restituito un intervallo valido.', 'error')
        return redirect(_url_dettaglio_admin(tipo, entita_id))
    inizio, fine, _ = intervallo
    durata = int((fine - inizio).total_seconds() // 60)
    if inizio.second or fine.second or durata <= 0 or durata > 480:
        flash('L’intervallo Calendar non è compatibile con una pratica del sito.', 'error')
        return redirect(_url_dettaglio_admin(tipo, entita_id))

    nuova_data = inizio.date().isoformat()
    nuova_ora = inizio.strftime('%H:%M')
    prima = {
        'data': entita.data,
        'ora': entita.ora,
        'durata_minuti': (
            entita.duration_minutes if tipo == 'Appuntamento' else BLOCCO_CALL_SONNO_MINUTI
        ),
    }
    if tipo == 'Appuntamento':
        valido = (
            inizio.date() >= local_today()
            and is_appointment_interval_bookable(nuova_data, nuova_ora, durata)
        )
        occupato = valido and (
            slot_occupato_db(
                nuova_data,
                nuova_ora,
                durata,
                ignore_appuntamento_id=entita.id,
                lock=True,
            )
            or intervallo_occupato_da_calendario(
                nuova_data,
                nuova_ora,
                durata,
                ignore_google_event_id=entita.google_event_id,
            )
        )
    else:
        valido = (
            durata == BLOCCO_CALL_SONNO_MINUTI
            and inizio.date() >= local_today()
            and _giorno_lavorativo_call(inizio.date())
            and nuova_ora in ORARI_CALL_SONNO
        )
        occupato = valido and (
            slot_occupato_db(
                nuova_data,
                nuova_ora,
                durata,
                ignore_call_id=entita.id,
                lock=True,
            )
            or intervallo_occupato_da_calendario(
                nuova_data,
                nuova_ora,
                durata,
                ignore_google_event_id=entita.google_event_id,
            )
        )
    if not valido or occupato:
        flash('Il nuovo intervallo non rispetta disponibilità o regole operative; il dato locale non è stato modificato.', 'error')
        return redirect(_url_dettaglio_admin(tipo, entita_id))

    dopo = {'data': nuova_data, 'ora': nuova_ora, 'durata_minuti': durata}
    if prima == dopo:
        flash('Calendar non contiene una modifica di data, ora o durata applicabile al sito.', 'error')
        return redirect(_url_dettaglio_admin(tipo, entita_id))
    entita.data = nuova_data
    entita.ora = nuova_ora
    if tipo == 'Appuntamento':
        entita.duration_minutes = durata
    db.session.commit()

    calendar_ok = _sincronizza_entita_admin(tipo, entita)
    email_ok = (
        invia_email_spostamento(entita)
        if tipo == 'Appuntamento'
        else invia_email_conferma_call_sonno(entita, modificata=True)
    )
    _chiudi_anomalie_sync(
        tipo,
        entita.id,
        'Data e orario modificati su Calendar accettati esplicitamente nell’admin.',
    )
    db.session.commit()
    registra_modifica(
        'accettazione_modifica_calendar',
        tipo,
        entita.id,
        {'prima': prima, 'dopo': dopo, 'email_inviata': email_ok, 'calendar_ok': calendar_ok},
    )
    if calendar_ok and email_ok:
        flash('Modifica Calendar applicata al sito e comunicata al destinatario.', 'success')
    elif not email_ok:
        flash('Modifica applicata, ma l’email di spostamento non è partita. Controlla il registro eventi.', 'error')
    else:
        flash('Modifica applicata; il riallineamento Calendar verrà ritentato.', 'error')
    return redirect(_url_dettaglio_admin(tipo, entita_id))


@app.route('/admin/calendar/annulla/<tipo>/<int:entita_id>', methods=['POST'])
@login_required
def annulla_da_conflitto_calendar_admin(tipo, entita_id):
    if not _csrf_admin_valido() or tipo not in {'Appuntamento', 'CallSonno'}:
        abort(400)
    entita = _entita_admin(tipo, entita_id)
    if entita is None:
        abort(404)
    if entita.sincronizzazione != 'eliminato_esternamente':
        flash('La pratica non presenta più un evento eliminato da gestire.', 'error')
        return redirect(_url_dettaglio_admin(tipo, entita_id))

    if tipo == 'Appuntamento':
        entita.stato = 'Annullato'
        db.session.commit()
        email_ok = invia_email_annullamento(entita)
        calendar_ok = elimina_evento_calendario(entita)
    else:
        entita.stato = 'Annullata'
        db.session.commit()
        email_ok = invia_email_annullamento_call_sonno(entita)
        calendar_ok = elimina_evento_calendario_call_sonno(entita)
    if calendar_ok:
        entita.sincronizzazione = 'non_collegato'
    if hasattr(entita, 'difformita_calendario'):
        entita.difformita_calendario = None
    _chiudi_anomalie_sync(
        tipo,
        entita.id,
        'Evento eliminato esternamente: pratica annullata con il normale flusso amministrativo.',
    )
    db.session.commit()
    registra_modifica(
        'annullamento_da_conflitto_calendar',
        tipo,
        entita.id,
        {'email_inviata': email_ok, 'calendar_ok': calendar_ok},
    )
    if email_ok:
        flash('Pratica annullata e comunicazione inviata.', 'success')
    else:
        flash('Pratica annullata, ma l’email non è partita. Controlla il registro eventi.', 'error')
    return redirect(_url_dettaglio_admin(tipo, entita_id))


@app.route('/admin/calendar/decidi-dopo', methods=['POST'])
@login_required
def rimanda_conflitti_calendar_admin():
    if not _csrf_admin_valido():
        abort(400)
    session['conflitti_calendar_rimandati'] = [
        f"{voce['tipo']}:{voce['id']}"
        for voce in _conflitti_calendar_prioritari()
    ]
    flash('Decisione rimandata: i conflitti Calendar restano aperti e visibili.', 'error')
    return redirect(url_for('admin') + '#conflitti-calendar')


@app.route('/admin/email/<int:id>/reinvia', methods=['POST'])
@login_required
def reinvia_email_admin(id):
    if not _csrf_admin_valido():
        abort(400)
    precedente = db.get_or_404(EmailOperativa, id)
    if precedente.stato != 'fallita':
        abort(400)
    msg = Message(subject=precedente.oggetto, recipients=[precedente.destinatario], body=precedente.corpo)
    try:
        _invia_email_tracciata(msg, precedente.entita_tipo, precedente.entita_id)
        if (precedente.entita_tipo == 'IscrizioneCorso'
                and precedente.oggetto.startswith(('Posto confermato -', '[PROVA NEXI] Posto confermato -'))):
            registration = db.session.get(IscrizioneCorso, precedente.entita_id)
            if registration:
                extra = registration.extra_dict()
                if extra.get('nexi_payment', {}).get('status') == 'paid':
                    extra['nexi_payment']['email_status'] = 'sent'
                    registration.dati_extra = json.dumps(extra, ensure_ascii=False)
                    db.session.commit()
        flash('Email reinviata.', 'success')
    except Exception:
        flash('Nuovo invio fallito. Controlla il registro errori.', 'error')
    return redirect(_url_dettaglio_admin(precedente.entita_tipo, precedente.entita_id))


def slot_proposal_time_is_valid(booking, day, time, minutes):
    if minutes is None:
        return False
    try:
        start, _ = _intervallo_locale(day, time, minutes)
    except (TypeError, ValueError):
        return False
    if start <= local_now():
        return False
    if isinstance(booking, CallSonno):
        return time in ORARI_CALL_SONNO and _giorno_lavorativo_call(start.date())
    return is_appointment_interval_bookable(day, time, minutes)


def slot_booking(kind, booking_id, *, lock):
    model = {'Appuntamento': Appuntamento, 'CallSonno': CallSonno}.get(kind)
    if model is None:
        return None
    return db.session.get(model, booking_id, with_for_update=lock, populate_existing=lock)


@app.route('/admin/pratica/<tipo>/<int:entita_id>/proponi-slot', methods=['POST'])
@login_required
def proponi_slot_admin(tipo, entita_id):
    if (not _csrf_admin_valido() or tipo not in {'Appuntamento', 'CallSonno'}
            or request.form.get('conferma_invio') != '1'):
        abort(400)
    entita = slot_booking(tipo, entita_id, lock=True)
    if entita is None:
        abort(404)
    if not can_receive_slot_proposal(entita):
        flash('Questa pratica è chiusa o archiviata.', 'error')
        return redirect(_url_dettaglio_admin(tipo, entita_id))
    data_proposta = request.form.get('data_proposta', '').strip()
    ora_proposta = request.form.get('ora_proposta', '').strip()
    durata = (BLOCCO_CALL_SONNO_MINUTI if tipo == 'CallSonno'
              else parse_appointment_duration(request.form.get('durata_minuti')))
    if not slot_proposal_time_is_valid(entita, data_proposta, ora_proposta, durata):
        flash('Verifica data, ora e durata della proposta rispetto agli orari disponibili.', 'error')
        return redirect(_url_dettaglio_admin(tipo, entita_id))
    db.session.execute(pending_slot_revocation(entita))
    token = secrets.token_urlsafe(48)
    proposta = PropostaSlot(
        token=token,
        entita_tipo=tipo,
        entita_id=entita_id,
        data_proposta=data_proposta,
        ora_proposta=ora_proposta,
        durata_minuti=durata,
        scade_il=utc_now() + timedelta(hours=48),
    )
    db.session.add(proposta)
    db.session.commit()
    link = public_url(url_for('accetta_proposta_slot', token=token))
    introduzione = request.form.get('corpo_email', '').strip() or f'Buongiorno {entita.nome},'
    corpo = (
        f'{introduzione}\n\n'
        f'Orario proposto: {data_proposta} alle {ora_proposta}. '
        f'Può accettare entro 48 ore da questo link:\n{link}\n\n'
        'Studio infermieristico'
    )
    oggetto = request.form.get('oggetto_email', '').strip() or 'Proposta di nuovo orario'
    msg = Message(subject=oggetto, recipients=[entita.email], body=corpo)
    try:
        _invia_email_tracciata(msg, tipo, entita_id)
        flash('Proposta inviata. Lo slot verrà ricontrollato al momento dell’accettazione.', 'success')
    except Exception:
        flash('Proposta salvata, ma l’email non è partita.', 'error')
    registra_modifica('proposta_slot', tipo, entita_id, {'data': data_proposta, 'ora': ora_proposta, 'scade_il': proposta.scade_il.isoformat()})
    return redirect(_url_dettaglio_admin(tipo, entita_id))


@app.route('/proposta-slot/<token>', methods=['GET', 'POST'])
@limiter.limit('10 per hour', methods=['POST'])
def accetta_proposta_slot(token):
    if request.method == 'POST' and not validate_csrf_token():
        abort(400)
    proposta = PropostaSlot.query.filter_by(token=token).first_or_404()
    submitting = request.method == 'POST'
    entita = slot_booking(proposta.entita_tipo, proposta.entita_id, lock=submitting)
    if submitting:
        db.session.refresh(proposta)
    duration = BLOCCO_CALL_SONNO_MINUTI if proposta.entita_tipo == 'CallSonno' else proposta.durata_minuti
    # Multiple outstanding links can predate the single-proposal rule.
    newer = PropostaSlot.query.filter_by(
        entita_tipo=proposta.entita_tipo, entita_id=proposta.entita_id,
    ).filter(PropostaSlot.id > proposta.id).first()
    valida = (can_receive_slot_proposal(entita) and proposta.stato == 'Inviata'
              and proposta.scade_il > utc_now() and newer is None
              and slot_proposal_time_is_valid(entita, proposta.data_proposta, proposta.ora_proposta, duration))
    if submitting and valida:
        ignore_call = entita.id if proposta.entita_tipo == 'CallSonno' else None
        ignore_appuntamento = entita.id if proposta.entita_tipo == 'Appuntamento' else None
        occupato = slot_occupato_db(
            proposta.data_proposta,
            proposta.ora_proposta,
            duration,
            ignore_call_id=ignore_call,
            ignore_appuntamento_id=ignore_appuntamento,
            lock=True,
        ) or intervallo_occupato_da_calendario(
            proposta.data_proposta,
            proposta.ora_proposta,
            duration,
            ignore_google_event_id=entita.google_event_id,
        )
        if occupato:
            proposta.stato = 'Non disponibile'
            db.session.commit()
            return render_template('accetta_proposta_slot.html', proposta=proposta, entita=entita, valida=False, occupato=True)
        claimed = PropostaSlot.query.filter_by(id=proposta.id, stato='Inviata').update(
            {'stato': 'Accettata', 'accettata_il': utc_now(), 'durata_minuti': duration}
        )
        if not claimed:
            db.session.rollback()
            return render_template('accetta_proposta_slot.html', proposta=proposta, valida=False)
        db.session.execute(pending_slot_revocation(entita))
        entita.data = proposta.data_proposta
        entita.ora = proposta.ora_proposta
        if proposta.entita_tipo == 'Appuntamento':
            entita.duration_minutes = duration
            entita.stato = 'Confermato'
            patient, patient_created = _ensure_patient_for_appointment(entita)
        else:
            entita.stato = 'Confermata'
            patient, patient_created = _ensure_patient_for_sleep_call(entita)
        db.session.commit()
        _audit_automatic_patient_link(
            proposta.entita_tipo,
            entita.id,
            patient,
            patient_created,
            'creazione_anagrafica_da_conferma',
        )
        _sincronizza_entita_admin(proposta.entita_tipo, entita)
        if proposta.entita_tipo == 'Appuntamento':
            invia_email_conferma(entita)
        else:
            invia_email_conferma_call_sonno(entita)
        return render_template('accetta_proposta_slot.html', proposta=proposta, entita=entita, valida=False, accettata=True)
    return render_template('accetta_proposta_slot.html', proposta=proposta, entita=entita, valida=valida, duration=duration)


def _segnala_prossimo_lista_attesa(corso):
    limit = online_seat_limit(corso)
    if limit == 0:
        return None
    waiting = IscrizioneCorso.query.filter_by(corso_id=corso.id, stato='Lista attesa', archiviata_il=None)
    if limit is not None:
        waiting = waiting.filter(db.func.coalesce(IscrizioneCorso.posti_richiesti, 1) <= limit)
    candidato = waiting.order_by(IscrizioneCorso.creato_il, IscrizioneCorso.id).first()
    if not candidato:
        return None
    scadenza = prossima_scadenza_lavorativa()
    candidato.scadenza_gestione = scadenza
    attivita_esistente = AttivitaAdmin.query.filter_by(
        stato='Aperta',
        entita_tipo='IscrizioneCorso',
        entita_id=candidato.id,
    ).first()
    if not attivita_esistente:
        db.session.add(AttivitaAdmin(
            titolo=f'Contattare {candidato.nome}: posto disponibile in {corso.titolo}',
            scadenza=scadenza,
            entita_tipo='IscrizioneCorso',
            entita_id=candidato.id,
            note='Contatto telefonico: non inviare email alle persone in lista d’attesa.',
        ))
    db.session.commit()
    return candidato


@app.route('/lista-attesa/<token>', methods=['GET', 'POST'])
@limiter.limit('10 per hour', methods=['POST'])
def accetta_invito_lista_attesa(token):
    if request.method == 'POST' and not validate_csrf_token():
        abort(400)
    iscrizione = IscrizioneCorso.query.filter_by(token_lista_attesa=token).first_or_404()
    if iscrizione.tipo_richiesta == 'open_day':
        abort(404)
    corso = iscrizione.corso
    valida = bool(
        corso
        and iscrizione.stato == 'Invitato'
        and iscrizione.scadenza_invito_lista_attesa
        and iscrizione.scadenza_invito_lista_attesa > utc_now()
        and _corso_accetta_prenotazione_online(corso, iscrizione.posti_richiesti or 1)
    )
    if request.method == 'POST' and valida:
        iscrizione.stato = 'Nuova'
        iscrizione.posti = iscrizione.posti_richiesti or 1
        iscrizione.scadenza_gestione = prossima_scadenza_lavorativa()
        db.session.commit()
        invia_email_alert_nuova_iscrizione(iscrizione)
        return render_template('accetta_lista_attesa.html', iscrizione=iscrizione, corso=corso, valida=False, accettata=True)
    return render_template('accetta_lista_attesa.html', iscrizione=iscrizione, corso=corso, valida=valida)


@app.route('/admin/call-sonno/<int:id>/conferma', methods=['POST'])
@login_required
def conferma_call_sonno_admin(id):
    if not _csrf_admin_valido():
        abort(400)
    call = db.get_or_404(CallSonno, id)
    if call.stato == 'Annullata':
        abort(400)
    call.stato = 'Confermata'
    patient, patient_created = _ensure_patient_for_sleep_call(call)
    db.session.commit()
    _audit_automatic_patient_link(
        'CallSonno',
        call.id,
        patient,
        patient_created,
        'creazione_anagrafica_da_conferma',
    )
    email_inviata = invia_email_conferma_call_sonno(call)
    calendar_aggiornato = crea_o_aggiorna_evento_calendario_call_sonno(call)
    if not email_inviata and not calendar_aggiornato:
        flash(
            'Call confermata, ma email e Calendar non sono stati aggiornati. '
            'Controlla il registro eventi.',
            'error',
        )
    elif not calendar_aggiornato:
        flash('Call confermata, ma Calendar non è stato aggiornato. Controlla il registro eventi.', 'error')
    elif not email_inviata:
        flash(
            'Call confermata e Calendar aggiornato, ma l’email non è partita. '
            'Controlla il registro eventi.',
            'error',
        )
    else:
        flash('Call confermata e comunicazione inviata.', 'success')
    return redirect(url_for('admin') + '#admin-call-sonno')


@app.route('/admin/call-sonno/<int:id>/annulla', methods=['POST'])
@login_required
def annulla_call_sonno_admin(id):
    if not _csrf_admin_valido():
        abort(400)
    call = db.get_or_404(CallSonno, id)
    call.stato = 'Annullata'
    db.session.commit()
    email_inviata = invia_email_annullamento_call_sonno(call)
    calendar_aggiornato = elimina_evento_calendario_call_sonno(call)
    if not email_inviata and not calendar_aggiornato:
        flash(
            'Call annullata, ma email e Calendar non sono stati aggiornati. '
            'Controlla il registro eventi.',
            'error',
        )
    elif not calendar_aggiornato:
        flash('Call annullata, ma il blocco Calendar non è stato rimosso.', 'error')
    elif not email_inviata:
        flash(
            'Call annullata e Calendar aggiornato, ma l’email non è partita. '
            'Controlla il registro eventi.',
            'error',
        )
    else:
        flash('Call annullata.', 'success')
    return redirect(url_for('admin') + '#admin-call-sonno')


@app.route('/admin/call-sonno/<int:id>/modifica', methods=['GET', 'POST'])
@login_required
def modifica_call_sonno_admin(id):
    call = db.get_or_404(CallSonno, id)
    if request.method == 'POST':
        token = session.pop('_csrf_token', None)
        if not token or token != request.form.get('_csrf_token'):
            flash('Richiesta non valida. Riprova.', 'error')
            return render_template('modifica_call_sonno.html', call=call, orari_call=ORARI_CALL_SONNO)
        nuova_data = request.form.get('data', '').strip()
        nuova_ora = request.form.get('ora', '').strip()
        try:
            giorno = datetime.strptime(nuova_data, '%Y-%m-%d').date()
        except ValueError:
            giorno = None
        valido = (
            giorno is not None and giorno >= local_today() and _giorno_lavorativo_call(giorno)
            and nuova_ora in ORARI_CALL_SONNO
        )
        occupato = valido and (
            slot_occupato_db(
                nuova_data,
                nuova_ora,
                BLOCCO_CALL_SONNO_MINUTI,
                call.id,
                lock=True,
            )
            or intervallo_occupato_da_calendario(
                nuova_data,
                nuova_ora,
                BLOCCO_CALL_SONNO_MINUTI,
                call.google_event_id,
            )
        )
        if not valido or occupato:
            flash('Data o orario non disponibile. Verifica gli impegni e riprova.', 'error')
            return render_template('modifica_call_sonno.html', call=call, orari_call=ORARI_CALL_SONNO)
        call.data = nuova_data
        call.ora = nuova_ora
        call.stato = 'Confermata'
        patient, patient_created = _ensure_patient_for_sleep_call(call)
        db.session.commit()
        _audit_automatic_patient_link(
            'CallSonno',
            call.id,
            patient,
            patient_created,
            'creazione_anagrafica_da_conferma',
        )
        email_inviata = invia_email_conferma_call_sonno(call, modificata=True)
        calendar_aggiornato = crea_o_aggiorna_evento_calendario_call_sonno(call)
        if not email_inviata and not calendar_aggiornato:
            flash(
                'Nuovo orario salvato, ma email e Calendar non sono stati aggiornati. '
                'Controlla il registro eventi.',
                'error',
            )
        elif not calendar_aggiornato:
            flash('Nuovo orario salvato, ma Calendar non è stato aggiornato.', 'error')
        elif not email_inviata:
            flash(
                'Nuovo orario salvato e Calendar aggiornato, ma l’email non è partita. '
                'Controlla il registro eventi.',
                'error',
            )
        else:
            flash('Nuovo orario confermato e comunicato alla famiglia.', 'success')
        return redirect(url_for('admin') + '#admin-call-sonno')
    return render_template('modifica_call_sonno.html', call=call, orari_call=ORARI_CALL_SONNO)


@app.route('/admin/call-sonno/<int:id>/questionario', methods=['GET'])
@login_required
def visualizza_questionario_sonno_admin(id):
    call = db.get_or_404(CallSonno, id)
    if not call.questionario:
        abort(404)
    risposte = call.questionario.risposte_dict()
    risposte_ordinate = [
        (etichetta, risposte.get(campo, ''))
        for campo, etichetta in QUESTIONARIO_SONNO_LABELS.items()
        if risposte.get(campo)
    ]
    return render_template(
        'admin_questionario_sonno.html',
        call=call,
        risposte=risposte_ordinate,
        formula=FORMULE_SONNO.get(call.formula_scelta, call.formula_scelta),
    )


@app.route('/admin/call-sonno/<int:id>/questionario', methods=['POST'])
@login_required
def invia_questionario_sonno_admin(id):
    if not _csrf_admin_valido():
        abort(400)
    call = db.get_or_404(CallSonno, id)
    if not call.pagamento_confermato_il or not call.token_questionario:
        flash('Conferma prima il pagamento della consulenza.', 'error')
        return redirect(_url_dettaglio_admin('CallSonno', call.id))
    call.questionario_inviato_il = utc_now()
    db.session.commit()
    if invia_email_questionario_sonno(call):
        flash('Riepilogo, condizioni e questionario reinviati.', 'success')
    else:
        flash('La pratica è salva, ma l’email non è partita. Controlla il registro eventi.', 'error')
    return redirect(_url_dettaglio_admin('CallSonno', call.id))


@app.route('/admin/call-sonno/<int:id>/offerta', methods=['POST'])
@login_required
def gestisci_offerta_sonno_admin(id):
    if not _csrf_admin_valido():
        abort(400)
    call = db.get_or_404(CallSonno, id)
    action = request.form.get('azione', '').strip()
    detail_url = _url_dettaglio_admin('CallSonno', call.id)

    if call.pagamento_confermato_il:
        flash('Non puoi modificare la proposta dopo la conferma del pagamento.', 'error')
        return redirect(detail_url)

    if action == 'revoca':
        if not call.proposta_token or call.proposta_revocata_il:
            flash('Non esiste una proposta attiva da revocare.', 'error')
            return redirect(detail_url)
        call.proposta_revocata_il = utc_now()
        db.session.commit()
        registra_modifica('revoca_offerta_sonno', 'CallSonno', call.id)
        registra_evento(
            'offerta_sonno', 'successo', 'Proposta sonno revocata.',
            'CallSonno', call.id,
        )
        flash('Proposta revocata. Il collegamento non è più utilizzabile.', 'success')
        return redirect(detail_url)

    if action == 'reinvia':
        if not _proposta_sonno_valida(call):
            flash('La proposta non è più valida: rigenerala prima di reinviarla.', 'error')
            return redirect(detail_url)
        call.proposta_inviata_il = utc_now()
        db.session.commit()
        registra_modifica('reinvio_offerta_sonno', 'CallSonno', call.id)
        if invia_email_offerta_sonno(call):
            flash('Proposta reinviata.', 'success')
        else:
            flash('La proposta resta valida, ma l’email non è partita. Controlla il registro eventi.', 'error')
        return redirect(detail_url)

    if action not in {'crea', 'rigenera'}:
        abort(400)
    proposal_type = request.form.get('proposta_tipo', '').strip()
    if proposal_type not in TIPI_PROPOSTA_SONNO:
        flash('Seleziona il tipo di proposta concordato.', 'error')
        return redirect(detail_url)

    now = utc_now()
    call.proposta_tipo = proposal_type
    call.proposta_token = secrets.token_urlsafe(48)
    call.proposta_scade_il = now + timedelta(days=GIORNI_VALIDITA_PROPOSTA_SONNO)
    call.proposta_inviata_il = now
    call.proposta_revocata_il = None
    call.formula_scelta = None
    call.prezzo_centesimi = None
    call.metodo_pagamento = None
    call.stato_pagamento = 'Non avviato'
    call.riferimento_pagamento = None
    call.condizioni_versione = None
    call.condizioni_accettate_il = None
    call.avvio_anticipato = False
    call.avvio_anticipato_accettato_il = None
    call.fase_percorso = 'non_avviato'
    call.supporto_whatsapp_attivato_il = None
    call.stato = 'Conclusa'
    db.session.commit()
    registra_modifica(
        'generazione_offerta_sonno', 'CallSonno', call.id,
        {'tipo': proposal_type, 'validita_giorni': GIORNI_VALIDITA_PROPOSTA_SONNO},
    )
    if invia_email_offerta_sonno(call):
        flash('Proposta privata generata e inviata. È valida per 7 giorni.', 'success')
    else:
        flash('Proposta generata e salvata, ma l’email non è partita. Puoi reinviarla.', 'error')
    return redirect(detail_url)


@app.route('/admin/call-sonno/<int:id>/conferma-pagamento', methods=['POST'])
@login_required
def conferma_pagamento_sonno_admin(id):
    if not _csrf_admin_valido():
        abort(400)
    call = db.get_or_404(CallSonno, id)
    detail_url = _url_dettaglio_admin('CallSonno', call.id)
    if call.metodo_pagamento == 'nexi':
        flash('Il pagamento Nexi deve essere verificato dal gateway; la conferma manuale non è disponibile.', 'error')
        return redirect(detail_url)
    reference = request.form.get('riferimento_pagamento', '').strip()
    if call.pagamento_confermato_il:
        flash('Il pagamento risulta già confermato.', 'error')
        return redirect(detail_url)
    if (
        call.stato_pagamento != 'In attesa'
        or call.formula_scelta not in FORMULE_SONNO
        or not call.condizioni_accettate_il
        or not call.condizioni_versione
    ):
        flash('Manca un acquisto accettato da confermare.', 'error')
        return redirect(detail_url)
    if not reference or len(reference) > 120:
        flash('Inserisci un riferimento di pagamento valido (massimo 120 caratteri).', 'error')
        return redirect(detail_url)

    confirmed_at = utc_now()
    call.stato_pagamento = 'Confermato'
    call.riferimento_pagamento = reference
    call.pagamento_confermato_il = confirmed_at
    call.token_questionario = call.token_questionario or secrets.token_urlsafe(48)
    call.questionario_inviato_il = confirmed_at
    db.session.commit()
    registra_modifica(
        'conferma_pagamento_sonno', 'CallSonno', call.id,
        {
            'formula': call.formula_scelta,
            'prezzo_centesimi': call.prezzo_centesimi,
            'metodo': call.metodo_pagamento,
            'riferimento': reference,
        },
    )
    if invia_email_questionario_sonno(call):
        flash('Pagamento confermato. Riepilogo, condizioni e questionario inviati.', 'success')
    else:
        flash('Pagamento e questionario sono salvati, ma l’email non è partita. Puoi reinviarla.', 'error')
    return redirect(detail_url)


@app.route('/admin/call-sonno/<int:id>/percorso', methods=['POST'])
@login_required
def aggiorna_percorso_sonno_admin(id):
    if not _csrf_admin_valido():
        abort(400)
    call = db.get_or_404(CallSonno, id)
    detail_url = _url_dettaglio_admin('CallSonno', call.id)
    if not call.pagamento_confermato_il or call.formula_scelta not in {'percorso', 'affiancamento'}:
        flash('Il percorso deve avere un pagamento confermato.', 'error')
        return redirect(detail_url)

    phase = request.form.get('fase_percorso', '').strip()
    payment_status = request.form.get('stato_pagamento', '').strip()
    if phase not in FASI_PERCORSO_SONNO:
        flash('Seleziona una fase valida del percorso.', 'error')
        return redirect(detail_url)
    if payment_status not in {'Confermato', 'Rimborsato parziale', 'Rimborsato'}:
        flash('Seleziona uno stato di pagamento valido.', 'error')
        return redirect(detail_url)

    whatsapp_date = request.form.get('supporto_whatsapp_attivato_il', '').strip()
    whatsapp_started_at = None
    if call.formula_scelta == 'affiancamento' and whatsapp_date:
        try:
            local_date = datetime.strptime(whatsapp_date, '%Y-%m-%d').date()
            whatsapp_started_at = datetime.combine(
                local_date, datetime_time(hour=12), tzinfo=FUSO_ORARIO,
            ).astimezone(UTC_TIMEZONE).replace(tzinfo=None)
        except ValueError:
            flash('La data di attivazione WhatsApp non è valida.', 'error')
            return redirect(detail_url)

    avvio_lavoro = _data_avvio_lavoro_sonno(call)
    lavoro_richiesto = phase != 'non_avviato' or whatsapp_started_at is not None
    if lavoro_richiesto and (not avvio_lavoro or utc_now() < avvio_lavoro):
        flash(
            'Il lavoro professionale non può iniziare prima della compilazione '
            'del questionario e della data di avvio prevista.',
            'error',
        )
        return redirect(detail_url)
    if whatsapp_started_at and whatsapp_started_at.date() < avvio_lavoro.date():
        flash('L’affiancamento WhatsApp non può risultare attivo prima dell’avvio del lavoro.', 'error')
        return redirect(detail_url)

    call.fase_percorso = phase
    call.stato_pagamento = payment_status
    call.supporto_whatsapp_attivato_il = whatsapp_started_at
    db.session.commit()
    registra_modifica(
        'aggiornamento_percorso_sonno', 'CallSonno', call.id,
        {
            'fase': phase,
            'stato_pagamento': payment_status,
            'supporto_whatsapp_attivato_il': whatsapp_date or None,
        },
    )
    flash('Stato del percorso aggiornato.', 'success')
    return redirect(detail_url)


@app.route('/admin/aggiorna/<int:id>/<stato>', methods=['POST'])
@login_required
def aggiorna_stato(id, stato):
    if stato not in STATI_APPUNTAMENTO_ADMIN:
        abort(400)
    # Il token resta riutilizzabile nella stessa pagina admin, dove sono
    # disponibili più azioni POST prima del successivo caricamento.
    token = request.form.get('_csrf_token')
    if not token or token != session.get('_csrf_token'):
        flash('Richiesta non valida. Riprova.', 'error')
        return redirect(url_for('admin', filtro=request.form.get('filtro', 'in_attesa')))
    appuntamento = db.get_or_404(Appuntamento, id)

    if stato == 'Confermato':
        duration_minutes = parse_appointment_duration(
            request.form.get('duration_minutes')
        )
        if duration_minutes is None:
            flash(
                'Indica una durata valida, da 1 a 480 minuti.',
                'error',
            )
            return redirect(url_for('admin', filtro=request.form.get('filtro', 'in_attesa')))
        if not is_appointment_interval_bookable(
            appuntamento.data,
            appuntamento.ora,
            duration_minutes,
        ):
            flash(
                'La durata scelta supera l’orario di apertura dello studio.',
                'error',
            )
            return redirect(url_for('admin', filtro=request.form.get('filtro', 'in_attesa')))
        unavailable_in_database = slot_occupato_db(
            appuntamento.data,
            appuntamento.ora,
            duration_minutes,
            ignore_appuntamento_id=appuntamento.id,
            lock=True,
        )
        unavailable_in_calendar = intervallo_occupato_da_calendario(
            appuntamento.data,
            appuntamento.ora,
            duration_minutes,
            ignore_google_event_id=appuntamento.google_event_id,
        )
        if unavailable_in_database or unavailable_in_calendar:
            flash(
                'La durata scelta si sovrappone a un altro impegno. '
                'Modifica l’appuntamento prima di confermarlo.',
                'error',
            )
            return redirect(url_for('admin', filtro=request.form.get('filtro', 'in_attesa')))
        appuntamento.duration_minutes = duration_minutes

    patient = None
    patient_created = False
    appuntamento.stato = stato
    if stato == 'Confermato':
        patient, patient_created = _ensure_patient_for_appointment(appuntamento)
    db.session.commit()
    registra_modifica('cambio_stato', 'Appuntamento', appuntamento.id, {'stato': stato})
    if patient:
        _audit_automatic_patient_link(
            'Appuntamento',
            appuntamento.id,
            patient,
            patient_created,
            'creazione_anagrafica_da_conferma',
        )
    if stato == 'Confermato':
        email_inviata = invia_email_conferma(appuntamento)
        calendar_aggiornato = crea_o_aggiorna_evento_calendario(appuntamento)
        if not email_inviata and not calendar_aggiornato:
            flash(
                'Appuntamento confermato, ma email e Google Calendar non sono stati aggiornati. '
                'Controlla il registro eventi.',
                'error',
            )
        elif not calendar_aggiornato:
            flash('Appuntamento confermato, ma Google Calendar non è stato aggiornato. Controlla il registro eventi.', 'error')
        elif not email_inviata:
            flash(
                'Appuntamento confermato e Google Calendar aggiornato, ma l’email non è partita. '
                'Controlla il registro eventi.',
                'error',
            )
    elif stato == 'Annullato':
        email_inviata = invia_email_annullamento(appuntamento)
        calendar_aggiornato = elimina_evento_calendario(appuntamento)
        if not email_inviata and not calendar_aggiornato:
            flash(
                'Appuntamento annullato, ma email e Google Calendar non sono stati aggiornati. '
                'Controlla il registro eventi.',
                'error',
            )
        elif not calendar_aggiornato:
            flash('Appuntamento annullato, ma Google Calendar non è stato aggiornato. Controlla il registro eventi.', 'error')
        elif not email_inviata:
            flash(
                'Appuntamento annullato e Google Calendar aggiornato, ma l’email non è partita. '
                'Controlla il registro eventi.',
                'error',
            )
    return redirect(url_for('admin', filtro=request.form.get('filtro', 'in_attesa')))


@app.route('/admin/modifica/<int:id>', methods=['GET', 'POST'])
@login_required
def modifica_appuntamento(id):
    appuntamento = db.get_or_404(Appuntamento, id)
    if request.method == 'POST':
        # Protezione CSRF
        token = session.pop('_csrf_token', None)
        if not token or token != request.form.get('_csrf_token'):
            flash('Richiesta non valida. Riprova.', 'error')
            return render_template('modifica_appuntamento.html', a=appuntamento)

        nuova_data = request.form.get('data', '').strip()
        nuova_ora = request.form.get('ora', '').strip()
        duration_minutes = parse_appointment_duration(
            request.form.get('duration_minutes')
        )
        oggi = local_today().strftime('%Y-%m-%d')

        if not nuova_data or not nuova_ora or duration_minutes is None:
            flash(
                'Data, ora e una durata valida da 1 a 480 minuti sono obbligatorie.',
                'error',
            )
            return render_template('modifica_appuntamento.html', a=appuntamento)
        if nuova_data < oggi:
            flash('Non puoi spostare un appuntamento a una data nel passato.', 'error')
            return render_template('modifica_appuntamento.html', a=appuntamento)
        if not is_appointment_interval_bookable(
            nuova_data,
            nuova_ora,
            duration_minutes,
        ):
            flash(
                'Lo studio è chiuso durante l’intervallo selezionato. '
                'Scegli un altro orario o una durata diversa.',
                'error',
            )
            return render_template('modifica_appuntamento.html', a=appuntamento)

        gia_occupato_db = slot_occupato_db(
            nuova_data,
            nuova_ora,
            duration_minutes,
            ignore_appuntamento_id=appuntamento.id,
            lock=True,
        )
        gia_occupato_calendario = intervallo_occupato_da_calendario(
            nuova_data,
            nuova_ora,
            duration_minutes,
            ignore_google_event_id=appuntamento.google_event_id,
        )
        if gia_occupato_db or gia_occupato_calendario:
            flash(
                'L’intervallo selezionato non è più disponibile. '
                'Scegli un altro orario o una durata diversa.',
                'error',
            )
            return render_template('modifica_appuntamento.html', a=appuntamento)

        was_pending = appuntamento.stato == 'In attesa'
        appuntamento.data = nuova_data
        appuntamento.ora = nuova_ora
        appuntamento.duration_minutes = duration_minutes
        appuntamento.stato = 'Confermato'
        patient, patient_created = _ensure_patient_for_appointment(appuntamento)
        db.session.commit()
        _audit_automatic_patient_link(
            'Appuntamento',
            appuntamento.id,
            patient,
            patient_created,
            'creazione_anagrafica_da_conferma',
        )
        if was_pending:
            email_inviata = invia_email_conferma(appuntamento)
        else:
            email_inviata = invia_email_spostamento(appuntamento)
        calendar_aggiornato = crea_o_aggiorna_evento_calendario(appuntamento)
        if not email_inviata and not calendar_aggiornato:
            flash(
                'Appuntamento modificato, ma email e Google Calendar non sono stati aggiornati. '
                'Controlla il registro eventi.',
                'error',
            )
        elif not calendar_aggiornato:
            flash('Appuntamento modificato, ma Google Calendar non è stato aggiornato. Controlla il registro eventi.', 'error')
        elif not email_inviata:
            flash(
                'Appuntamento modificato e Google Calendar aggiornato, ma l’email non è partita. '
                'Controlla il registro eventi.',
                'error',
            )
        return redirect(url_for('admin', filtro='in_attesa'))
    return render_template('modifica_appuntamento.html', a=appuntamento)


def callback_course_matches(callback, course):
    return course.tipo == callback.corso_tipo and (
        callback.extra_dict().get('tematica_interesse') != 'svezzamento' or course.weaning)


def matching_callback_registrations(callback):
    contacts = [IscrizioneCorso.telefono == callback.telefono] if callback.telefono else []
    if callback.email:
        contacts.append(db.func.lower(IscrizioneCorso.email) == callback.email.lower())
    query = IscrizioneCorso.query.join(Corso).filter(
        Corso.tipo == callback.corso_tipo, IscrizioneCorso.stato == 'Confermato',
        IscrizioneCorso.tipo_richiesta != 'ricontatto', IscrizioneCorso.archiviata_il.is_(None),
        IscrizioneCorso.dati_anonimizzati_il.is_(None), Corso.archiviato_il.is_(None),
        Corso.stato.notin_(['Annullato', 'Concluso']), Corso.data >= local_today().isoformat(),
        db.or_(sql_false(), *contacts))
    if callback.extra_dict().get('tematica_interesse') == 'svezzamento':
        query = query.filter(Corso.weaning.is_(True))
    return query


def locked_callback(id):
    item = IscrizioneCorso.query.filter_by(id=id, tipo_richiesta='ricontatto', archiviata_il=None,
                                          dati_anonimizzati_il=None).with_for_update().first_or_404()
    if showcase_enabled() or item.stato in ('Gestito', 'Annullato'):
        abort(409)
    return item


def record_callback(item, action, **details):
    extra = item.extra_dict()
    extra.setdefault('callback_history', []).append(dict(action=action, at=local_now().isoformat(), **details))
    if action in ('Non più interessata', 'Iscritto', 'Conferma interesse per altra data'):
        item.stato = 'Altra data' if action == 'Conferma interesse per altra data' else 'Gestito'
        item.scadenza_gestione = None
        if item.stato == 'Gestito':
            item.archiviata_il = utc_now()
    item.dati_extra = json.dumps(extra, ensure_ascii=False)


@app.post('/admin/ricontatto/<int:id>')
@login_required
def manage_callback(id):
    if not validate_csrf_token():
        abort(400)
    item = locked_callback(id)
    action = request.form.get('action')
    details = {}
    if action == 'Iscritto':
        if request.form.get('series_id'):
            if item.corso_tipo != 'accompagnamento-nascita':
                abort(400)
            series = PercorsoAccompagnamento.query.filter_by(id=request.form.get('series_id', type=int)).with_for_update().first_or_404()
            email = (item.email or request.form.get('email', '')).strip().lower()
            if series.reminder_emails is None or not any(m.data >= local_today().isoformat() for m in _incontri_percorso(series)) or not _email_valida(email):
                flash('Verifica l’edizione e l’indirizzo email per i promemoria.', 'error')
                return redirect(url_for('dettaglio_admin', tipo='IscrizioneCorso', entita_id=id))
            item.email = email
            series.reminder_emails = list(dict.fromkeys([*series.reminder_emails, email]))
            details['series_id'] = series.id
        else:
            registration = matching_callback_registrations(item).filter(IscrizioneCorso.id == request.form.get('registration_id', type=int)).first_or_404()
            details['registration_id'] = registration.id
    elif action == 'Laboratorio di svezzamento':
        if item.corso_tipo != 'laboratorio-infanzia':
            abort(400)
        extra = item.extra_dict()
        extra['tematica_interesse'] = 'svezzamento'
        item.dati_extra = json.dumps(extra, ensure_ascii=False)
        item.corso_titolo = action
    elif action not in ('Tentativo senza risposta', 'Non più interessata', 'Conferma interesse per altra data'):
        abort(400)
    record_callback(item, action, **details)
    db.session.commit()
    flash('Ricontatto aggiornato.', 'success')
    return redirect(url_for('dettaglio_admin', tipo='IscrizioneCorso', entita_id=id))


@app.post('/admin/open-day/<int:id>/esito')
@login_required
def update_open_day_outcome(id):
    from birth_course_operations import ATTENDANCE, OUTCOMES, evidence, store, eligible_series
    if not validate_csrf_token() or showcase_enabled():
        abort(400)
    item, _ = lock_course_registration(id)
    if (item.tipo_richiesta != 'open_day' or item.archiviata_il or item.dati_anonimizzati_il
            or item.stato != 'Confermato'):
        abort(409)
    attendance = request.form.get('attendance', '')
    outcome = request.form.get('outcome', '')
    if (attendance not in ATTENDANCE or outcome not in OUTCOMES
            or request.form.get('delivery', 'calendar') not in ('calendar', 'associate')):
        abort(400)
    state = evidence(item)
    series_id = request.form.get('series_id', type=int)
    series = None
    if series_id:
        if outcome != 'iscritta':
            abort(400)
        series = PercorsoAccompagnamento.query.filter_by(id=series_id).populate_existing().with_for_update().first_or_404()
        if not eligible_series(series, _incontri_percorso(series), local_today().isoformat()):
            abort(409)
        if state.get('series_id') and state['series_id'] != series_id:
            abort(409, description='Famiglia già associata a un altro percorso.')
    if outcome == 'iscritta' and not _email_valida(item.email or ''):
        abort(400)
    if state.get('enrolled_at') and outcome != 'iscritta':
        abort(409, description='Adesione già registrata: conservare lo storico del percorso.')
    state.update(attendance=attendance, outcome=outcome, updated_at=utc_now().isoformat(),
                 updated_by=current_user.id)
    if outcome == 'iscritta':
        state.setdefault('enrolled_at', utc_now().isoformat())
        if series:
            state['series_id'] = series.id
            state['status'] = 'associated'
            email = item.email.strip().lower()
            series.reminder_emails = list(dict.fromkeys([address.lower() for address in series.reminder_emails] + [email]))
            if request.form.get('delivery', 'calendar') == 'calendar':
                state.setdefault('calendar_email', 'pending')
        elif not state.get('series_id'):
            state['status'] = 'waiting_calendar'
            state.setdefault('enrollment_email', 'pending')
    store(item, state)
    db.session.commit()
    # Persist the enrollment first, then serialize each delivery with the shared registration lock.
    failed = False
    for kind in ('enrollment_email', 'calendar_email'):
        item, _ = lock_course_registration(id)
        state = evidence(item)
        if state.get(kind) != 'pending':
            db.session.rollback()
            continue
        body = 'La tua adesione al percorso nascita è confermata. Le date saranno comunicate appena disponibili.'
        if kind == 'calendar_email':
            series = PercorsoAccompagnamento.query.filter_by(id=state['series_id']).populate_existing().with_for_update().first()
            if (not series or not eligible_series(series, _incontri_percorso(series), local_today().isoformat())
                    or item.email.strip().lower() not in [address.lower() for address in series.reminder_emails or []]):
                db.session.rollback()
                failed = True
                continue
            body = 'La tua adesione al percorso nascita è confermata.\n' + '\n'.join(
                f'{meeting.numero}. {meeting.data} {meeting.ora or ""} · {meeting.tema} · {meeting.luogo or ""}'
                for meeting in _incontri_percorso(series))
        state[kind] = 'sent'
        store(item, state)
        try:
            _invia_email_tracciata(Message(subject='Conferma adesione percorso nascita',
                recipients=[item.email], body=body + '\n\n' + _firma_email_studio()),
                'IscrizioneCorso', id, commit_before_send=False)
        except Exception:
            db.session.rollback()
            registra_evento('email', 'errore', 'Adesione salvata; comunicazione percorso nascita da reinviare.', 'IscrizioneCorso', id)
            failed = True
    flash('Adesione salvata; email da reinviare ripetendo il salvataggio.' if failed else 'Presenza ed esito salvati.',
          'warning' if failed else 'success')
    return redirect(url_for('admin', course_section='open-days', _anchor='admin-corsi'))


@app.post('/admin/iscrizione/<int:id>/allergie')
@login_required
def update_workshop_allergies(id):
    if not validate_csrf_token() or showcase_enabled():
        abort(400)
    item = IscrizioneCorso.query.filter_by(id=id, archiviata_il=None, dati_anonimizzati_il=None).with_for_update().first_or_404()
    extra = item.extra_dict()
    if not extra.get('weaning'):
        abort(404)
    answer = request.form.get('allergies')
    foods = request.form.get('foods', '').strip() if answer == 'Sì' else ''
    if answer not in ('Sì', 'No') or (answer == 'Sì' and not foods) or len(foods) > 500:
        flash('Indica se ci sono allergie note e specifica gli alimenti in caso affermativo.', 'error')
    else:
        update = dict(allergies=answer, foods=foods, updated_at=local_now().isoformat())
        if extra.get('weaning_family'):
            child_id = request.form.get('child_id', default=1, type=int)
            if child_id not in extra['weaning_family']['child_ids']:
                abort(409)
            extra.setdefault('current_child_allergies', {})[str(child_id)] = update
        else:
            extra['current_allergies'] = update
        item.dati_extra = json.dumps(extra, ensure_ascii=False)
        db.session.commit()
        flash('Allergie aggiornate.', 'success')
    return redirect(url_for('dettaglio_admin', tipo='Corso', entita_id=item.corso_id, _anchor='partecipanti-corso'))


def read_academy_type():
    choice = request.form.get('academy_type')
    if choice in ACADEMY_CHECKBOXES:
        return choice
    other = request.form.get('academy_other', '').strip()
    if choice == 'Altro' and 0 < len(other) <= 100:
        return other
    raise ValueError('Indica la tipologia Academy da stampare sul modulo.')


def read_reminder_emails():
    emails = list(dict.fromkeys(address.lower() for address in
                                re.split(r'[\s,;]+', request.form.get('reminder_emails', '').strip()) if address))
    if any(len(address) > 254 or not _email_valida(address) for address in emails):
        raise ValueError('Verifica gli indirizzi email dei partecipanti.')
    return emails


def validate_meeting(day, start, end, place):
    try:
        date.fromisoformat(day)
        if (not re.fullmatch(r'\d{2}:\d{2}', start) or not re.fullmatch(r'\d{2}:\d{2}', end)
                or datetime_time.fromisoformat(end) <= datetime_time.fromisoformat(start)):
            raise ValueError
    except (ValueError, TypeError):
        raise ValueError('Verifica data e orari: la fine deve seguire l’inizio.') from None
    if not place.strip() or len(place) > 200:
        raise ValueError('Indica il luogo di ciascun incontro.')


def create_birth_series():
    title = request.form.get('titolo', '').strip()
    try:
        if not title or len(title) > 200:
            raise ValueError('Indica il titolo del percorso.')
        series = PercorsoAccompagnamento(titolo=title, slug=_slug_unico_percorso(title),
                                         reminder_emails=read_reminder_emails())
        rows = list(zip(*(request.form.getlist(key) for key in
                        ('meeting_date', 'meeting_start', 'meeting_end', 'meeting_place', 'meeting_topic')), strict=True))
        if not 1 <= len(rows) <= 10:
            raise ValueError('Inserisci da uno a dieci appuntamenti.')
        meetings = []
        for number, (day, start, end, place, topic) in enumerate(rows, start=1):
            validate_meeting(day, start, end, place)
            if len(topic) > 200:
                raise ValueError('Il titolo dell’incontro supera 200 caratteri.')
            meetings.append(IncontroAccompagnamento(
                percorso=series, numero=number, data=day, ora=start, end_time=end, luogo=place.strip(),
                professionista='', tema=topic.strip() or f'Incontro {number}'))
    except ValueError as error:
        flash(str(error), 'error')
        return redirect(url_for('admin') + '#admin-nuovo-corso')
    db.session.add(series)
    db.session.commit()
    synced = [crea_o_aggiorna_evento_calendario_incontro(meeting) for meeting in meetings]
    if not all(synced):
        flash('Percorso salvato. Controlla nel registro la sincronizzazione degli incontri.', 'error')
    else:
        flash('Percorso e appuntamenti salvati.', 'success')
    return redirect(url_for('admin') + '#admin-percorsi-accompagnamento')


@app.post('/admin/percorso-accompagnamento/<int:id>/destinatari')
@login_required
def update_series_emails(id):
    if not validate_csrf_token():
        abort(400)
    series = PercorsoAccompagnamento.query.filter_by(id=id).populate_existing().with_for_update().first_or_404()
    if showcase_enabled() or series.reminder_emails is None:
        abort(404)
    try:
        snapshot = json.loads(request.form.get('recipients_snapshot', 'null'))
    except (ValueError, TypeError):
        abort(400)
    if snapshot != series.reminder_emails:
        abort(409, description='I destinatari sono cambiati. Ricarica prima di modificare l’elenco.')
    try:
        series.reminder_emails = read_reminder_emails()
    except ValueError as error:
        flash(str(error), 'error')
    else:
        db.session.commit()
        flash('Elenco destinatari aggiornato.', 'success')
    return redirect(url_for('admin') + '#admin-percorsi-accompagnamento')


@app.post('/admin/iscrizione/<int:id>/fototessera')
@login_required
def upload_academy_photo(id):
    request.max_content_length = 9 * 1024 * 1024
    if not validate_csrf_token():
        abort(400)
    registration = db.get_or_404(IscrizioneCorso, id)
    if showcase_enabled() or registration.corso_tipo != 'bls-d' or registration.dati_anonimizzati_il:
        abort(404)
    photo = request.files.get('portrait')
    try:
        if not photo:
            raise ValueError('Seleziona la fototessera del partecipante.')
        registration.academy_photo = portrait_bytes(photo.stream)
        db.session.commit()
        flash('Fototessera salvata.', 'success')
    except ValueError as error:
        flash(str(error), 'error')
    return redirect(url_for('dettaglio_admin', tipo='Corso', entita_id=registration.corso_id))


@app.post('/admin/iscrizione/<int:id>/dati-academy')
@login_required
def update_academy_details(id):
    if not validate_csrf_token():
        abort(400)
    registration = db.get_or_404(IscrizioneCorso, id)
    if showcase_enabled() or registration.corso_tipo != 'bls-d' or registration.dati_anonimizzati_il:
        abort(404)
    try:
        details = participant_details(request.form)
    except ValueError as error:
        flash(str(error), 'error')
    else:
        extra = registration.extra_dict()
        extra['academy'] = details
        registration.dati_extra = json.dumps(extra, ensure_ascii=False)
        db.session.commit()
        flash('Dati del modulo Academy aggiornati.', 'success')
    return redirect(url_for('dettaglio_admin', tipo='IscrizioneCorso', entita_id=id))


@app.get('/admin/corso/<int:id>/academy.pdf')
@app.get('/admin/corso/<int:id>/iscritto/<int:registration_id>/academy.pdf')
@login_required
def download_academy_pdf(id, registration_id=None):
    course = db.get_or_404(Corso, id)
    if showcase_enabled() or course.tipo != 'bls-d':
        abort(404)
    registrations = IscrizioneCorso.query.filter_by(corso_id=id, dati_anonimizzati_il=None, archiviata_il=None)
    if registration_id is not None:
        records = [registrations.filter_by(id=registration_id).first_or_404()]
    else:
        records = registrations.filter_by(stato='Confermato').order_by(IscrizioneCorso.nome, IscrizioneCorso.id).all()
    if not records or not course.academy_type:
        flash('Imposta la tipologia Academy e verifica gli iscritti da stampare.', 'error')
        return redirect(url_for('dettaglio_admin', tipo='Corso', entita_id=id))
    return Response(academy_pdf(course, records), mimetype='application/pdf', headers={
        'Cache-Control': 'private, no-store',
        'Content-Disposition': f'attachment; filename="BLS-D-{id}-{registration_id or "iscritti"}.pdf"',
    })


@app.route('/admin/corso/aggiungi', methods=['POST'])
@login_required
def aggiungi_corso():
    # Protezione CSRF
    token = session.pop('_csrf_token', None)
    if not token or token != request.form.get('_csrf_token'):
        flash('Richiesta non valida. Riprova.', 'error')
        return redirect(url_for('admin') + '#admin-nuovo-corso')
    tipo_corso = request.form.get('tipo', '').strip()
    if tipo_corso == 'birth-series' and not showcase_enabled():
        return create_birth_series()
    if showcase_enabled() and tipo_corso in ('baby-first-aid', 'incontro-sonno'):
        abort(404)
    weaning = tipo_corso == 'weaning' and not showcase_enabled()
    if weaning:
        tipo_corso = 'laboratorio-infanzia'
    if tipo_corso not in CORSI_ADMIN_TIPI:
        flash('Seleziona un tipo di corso valido.', 'error')
        return redirect(url_for('admin') + '#admin-nuovo-corso')
    try:
        deadline = read_questionnaire_deadline(request.form, request.form['data']) if tipo_corso == 'incontro-sonno' else None
        academy_type = read_academy_type() if tipo_corso == 'bls-d' and not showcase_enabled() else None
        price, percent = read_edition_pricing(request.form)
    except ValueError as error:
        flash(str(error), 'error')
        return redirect(url_for('admin') + '#admin-nuovo-corso')
    capacity = request.form.get('capienza_massima', type=int)
    if not showcase_enabled() and tipo_corso == 'accompagnamento-nascita' and (not capacity or capacity < 1):
        flash('Indica la capienza dell’open day in posti famiglia.', 'error')
        return redirect(url_for('admin') + '#admin-nuovo-corso')
    corso = Corso(
        academy_type=academy_type, weaning=weaning, questionnaire_deadline=deadline,
        payment_price_cents=price, payment_due_percent=percent,
        titolo=request.form['titolo'],
        tipo=tipo_corso,
        descrizione=request.form.get('descrizione', ''),
        data=request.form['data'],
        ora=request.form.get('ora', ''),
        luogo=request.form.get('luogo', ''),
        durata_ore=_durata_corso_da_form(request.form.get('durata_ore', ''), tipo_corso),
        capienza_massima=catalog.CAPACITY.get('svezzamento' if weaning else tipo_corso, request.form.get('capienza_massima', type=int)) if not showcase_enabled() else request.form.get('capienza_massima', type=int),
        stato=request.form.get('stato', 'Aperto') if request.form.get('stato') in STATI_CORSO_VALIDI else 'Aperto',
    )
    db.session.add(corso)
    db.session.commit()
    if not crea_o_aggiorna_evento_calendario_corso(corso):
        flash('Corso salvato, ma Google Calendar non è stato aggiornato. Controlla il registro eventi.', 'error')
    if not showcase_enabled():
        return redirect(url_for('course_recovery_admin'))
    return redirect(url_for('admin') + '#admin-corsi')


@app.route('/admin/percorso-accompagnamento/aggiungi', methods=['POST'])
@login_required
def aggiungi_percorso_accompagnamento():
    token = session.pop('_csrf_token', None)
    if not token or token != request.form.get('_csrf_token'):
        flash('Richiesta non valida. Riprova.', 'error')
        return redirect(url_for('admin') + '#admin-percorsi-accompagnamento')

    titolo = request.form.get('titolo', '').strip() or 'Iscrizione al corso'
    slug_richiesto = request.form.get('slug', '').strip() or titolo
    stato = request.form.get('stato', 'Aperto').strip()
    if stato not in STATI_PERCORSO_ACCOMPAGNAMENTO_VALIDI:
        stato = 'Aperto'

    capienza_coppie = request.form.get('capienza_coppie', type=int)
    if capienza_coppie is not None and capienza_coppie < 1:
        capienza_coppie = None

    try:
        price, percent = read_edition_pricing(request.form)
    except ValueError as error:
        flash(str(error), 'error')
        return redirect(url_for('admin') + '#admin-percorsi-accompagnamento')
    percorso = PercorsoAccompagnamento(
        payment_price_cents=price, payment_due_percent=percent,
        titolo=titolo,
        slug=_slug_unico_percorso(slug_richiesto),
        descrizione=request.form.get('descrizione', '').strip(),
        capienza_coppie=capienza_coppie,
        luogo='Studio infermieristico',
        contatti=request.form.get('contatti', '').strip() or '3806317175',
        stato=stato,
    )
    db.session.add(percorso)
    db.session.commit()
    flash('Edizione privata del percorso creata.', 'success')
    return redirect(url_for('admin') + '#admin-percorsi-accompagnamento')


@app.route('/admin/percorso-accompagnamento/<int:id>/pagamento', methods=['POST'])
@login_required
def update_birth_course_pricing(id):
    if not validate_csrf_token():
        abort(400)
    percorso = db.get_or_404(PercorsoAccompagnamento, id)
    try:
        price, percent = read_edition_pricing(request.form)
    except ValueError as error:
        flash(str(error), 'error')
        return redirect(url_for('admin') + '#admin-percorsi-accompagnamento')
    percorso.payment_price_cents, percorso.payment_due_percent = price, percent
    db.session.commit()
    registra_modifica('modifica_prezzo', 'PercorsoAccompagnamento', percorso.id)
    flash('Quota aggiornata. Le iscrizioni già avviate conservano il proprio importo.', 'success')
    return redirect(url_for('admin') + '#admin-percorsi-accompagnamento')


@app.route('/admin/percorso-accompagnamento/<int:id>/incontro/aggiungi', methods=['POST'])
@login_required
def aggiungi_incontro_accompagnamento(id):
    token = session.pop('_csrf_token', None)
    if not token or token != request.form.get('_csrf_token'):
        flash('Richiesta non valida. Riprova.', 'error')
        return redirect(url_for('admin') + '#admin-percorsi-accompagnamento')

    percorso = db.get_or_404(PercorsoAccompagnamento, id)
    numero = request.form.get('numero', type=int)
    data = request.form.get('data', '').strip()
    professionista = request.form.get('professionista', '').strip()
    tema = request.form.get('tema', '').strip()
    maximum = 10 if percorso.reminder_emails is not None else 9
    if not numero or numero < 1 or numero > maximum:
        flash(f'Inserisci un numero incontro da 1 a {maximum}.', 'error')
        return redirect(url_for('admin') + '#admin-percorsi-accompagnamento')
    is_series = percorso.reminder_emails is not None
    if is_series:
        try:
            validate_meeting(data, request.form.get('ora', ''), request.form.get('end_time', ''), request.form.get('luogo', ''))
        except ValueError as error:
            flash(str(error), 'error')
            return redirect(url_for('admin') + '#admin-percorsi-accompagnamento')
    if not data or (not is_series and not professionista) or not tema:
        flash('Data, professionista e tema sono obbligatori.', 'error')
        return redirect(url_for('admin') + '#admin-percorsi-accompagnamento')
    incontro_esistente = IncontroAccompagnamento.query.filter_by(
        percorso_id=percorso.id,
        numero=numero
    ).first()
    if incontro_esistente:
        flash('Esiste già un incontro con questo numero per il percorso selezionato.', 'error')
        return redirect(url_for('admin') + '#admin-percorsi-accompagnamento')

    incontro = IncontroAccompagnamento(
        percorso=percorso,
        numero=numero,
        data=data,
        ora=request.form.get('ora', '').strip(),
        professionista=professionista,
        tema=tema, end_time=request.form.get('end_time') if is_series else None,
        luogo=request.form.get('luogo') if is_series else 'Studio infermieristico',
        note=request.form.get('note', '').strip(),
    )
    db.session.add(incontro)
    db.session.flush()
    for iscrizione in _iscrizioni_percorso(percorso):
        db.session.add(PresenzaAccompagnamento(iscrizione=iscrizione, incontro=incontro))
    db.session.commit()
    sincronizzato = crea_o_aggiorna_evento_calendario_incontro(incontro)
    registra_modifica('creazione', 'IncontroAccompagnamento', incontro.id)
    flash('Incontro aggiunto e sincronizzato.' if sincronizzato else 'Incontro aggiunto; sincronizzazione Calendar da verificare.', 'success' if sincronizzato else 'error')
    return redirect(url_for('admin') + '#admin-percorsi-accompagnamento')


@app.route('/admin/incontro-accompagnamento/<int:id>/modifica', methods=['POST'])
@login_required
def modifica_incontro_accompagnamento(id):
    if not _csrf_admin_valido():
        abort(400)
    incontro = db.get_or_404(IncontroAccompagnamento, id)
    destinatari = [i for i in _iscrizioni_percorso(incontro.percorso) if i.email]
    if destinatari and request.form.get('conferma_notifiche') != '1':
        flash(f'Conferma l’invio dell’aggiornamento ai {len(destinatari)} partecipanti.', 'error')
        return redirect(url_for('admin') + '#admin-percorsi-accompagnamento')
    precedente = {'data': incontro.data, 'ora': incontro.ora, 'tema': incontro.tema, 'professionista': incontro.professionista}
    incontro.data = request.form.get('data', '').strip()
    incontro.ora = request.form.get('ora', '').strip()
    incontro.tema = request.form.get('tema', '').strip()
    incontro.professionista = request.form.get('professionista', '').strip()
    incontro.note = request.form.get('note', '').strip()
    if incontro.percorso.reminder_emails is not None:
        incontro.end_time = request.form.get('end_time', '')
        incontro.luogo = request.form.get('luogo', '').strip()
        try:
            validate_meeting(incontro.data, incontro.ora, incontro.end_time, incontro.luogo)
        except ValueError as error:
            db.session.rollback()
            flash(str(error), 'error')
            return redirect(url_for('admin') + '#admin-percorsi-accompagnamento')
    if not incontro.data or not incontro.tema or (incontro.percorso.reminder_emails is None and not incontro.professionista):
        db.session.rollback()
        flash('Data, tema e professionista sono obbligatori.', 'error')
        return redirect(url_for('admin') + '#admin-percorsi-accompagnamento')
    db.session.commit()
    crea_o_aggiorna_evento_calendario_incontro(incontro)
    registra_modifica('modifica', 'IncontroAccompagnamento', incontro.id, {'prima': precedente, 'dopo': {'data': incontro.data, 'ora': incontro.ora, 'tema': incontro.tema, 'professionista': incontro.professionista}})
    if incontro.percorso.reminder_emails is not None and request.form.get('notify') == 'yes':
        failed = 0
        for email in incontro.percorso.reminder_emails:
            msg = Message(subject=f'Aggiornamento incontro · {incontro.percorso.titolo}', recipients=[email],
                          body=f'{incontro.tema} · {_formatta_data_corso(incontro.data)} · {incontro.ora}–{incontro.end_time} · {incontro.luogo}')
            try:
                _invia_email_tracciata(msg, 'IncontroAccompagnamento', incontro.id)
            except Exception:
                failed += 1
                registra_evento('email', 'errore', 'Avviso modifica incontro non inviato.', 'IncontroAccompagnamento', incontro.id)
        if failed:
            flash(f'Incontro salvato. Avvisi non inviati: {failed}.', 'error')
    if destinatari:
        for iscrizione in destinatari:
            msg = Message(
                subject=f'Aggiornamento incontro · {incontro.percorso.titolo}',
                recipients=[iscrizione.email],
                body=(f'Buongiorno {iscrizione.nome},\n\nl’incontro {incontro.numero} è stato aggiornato: '
                      f'{incontro.data} alle {incontro.ora or "orario da definire"}, tema “{incontro.tema}”.\n\nStudio infermieristico'),
            )
            try:
                _invia_email_tracciata(msg, 'IscrizioneCorso', iscrizione.id)
            except Exception:
                registra_evento('email', 'errore', 'Aggiornamento incontro non inviato a un partecipante.', 'IscrizioneCorso', iscrizione.id)
    flash('Incontro aggiornato.', 'success')
    return redirect(url_for('admin') + '#admin-percorsi-accompagnamento')


@app.route('/admin/incontro-accompagnamento/<int:id>/archivia', methods=['POST'])
@login_required
def archivia_incontro_accompagnamento(id):
    if not _csrf_admin_valido():
        abort(400)
    incontro = db.get_or_404(IncontroAccompagnamento, id)
    incontro.archiviato_il = utc_now()
    db.session.commit()
    elimina_evento_calendario_generico(incontro, 'IncontroAccompagnamento')
    registra_modifica('archiviazione', 'IncontroAccompagnamento', incontro.id)
    flash('Incontro archiviato; lo storico delle presenze resta conservato.', 'success')
    return redirect(url_for('admin') + '#admin-percorsi-accompagnamento')


@app.route('/admin/percorso-accompagnamento/<int:id>/presenze', methods=['POST'])
@login_required
def aggiorna_presenze_accompagnamento(id):
    token = session.pop('_csrf_token', None)
    if not token or token != request.form.get('_csrf_token'):
        flash('Richiesta non valida. Riprova.', 'error')
        return redirect(url_for('admin') + '#admin-percorsi-accompagnamento')

    percorso = db.get_or_404(PercorsoAccompagnamento, id)
    iscrizioni = _iscrizioni_percorso(percorso)
    incontri = _incontri_percorso(percorso)
    presenze = _presenze_per_percorso(percorso, iscrizioni, incontri)

    for iscrizione in iscrizioni:
        for incontro in incontri:
            campo = f'presenza_{iscrizione.id}_{incontro.id}'
            valore = request.form.get(campo, '').strip()
            presenza = presenze.get((iscrizione.id, incontro.id))
            if not presenza:
                presenza = PresenzaAccompagnamento(iscrizione=iscrizione, incontro=incontro)
                db.session.add(presenza)
            if valore == 'presente':
                presenza.presente = True
            elif valore == 'assente':
                presenza.presente = False
            else:
                presenza.presente = None
    db.session.commit()
    flash('Registro presenze aggiornato.', 'success')
    return redirect(url_for('admin') + '#admin-percorsi-accompagnamento')


@app.route('/admin/percorso-accompagnamento/<int:id>/export-pdf')
@login_required
def esporta_percorso_accompagnamento_pdf(id):
    percorso = db.get_or_404(PercorsoAccompagnamento, id)
    iscrizioni = _iscrizioni_percorso(percorso)
    incontri = _incontri_percorso(percorso)
    presenze = _presenze_per_percorso(percorso, iscrizioni, incontri)

    righe = [
        f'Percorso: {percorso.titolo}',
        f'Stato: {percorso.stato}',
        f'Capienza coppie: {percorso.capienza_coppie or "non impostata"}',
        f'Iscrizioni confermate/attive: {len(iscrizioni)}',
        '',
        'Calendario incontri:',
    ]
    righe.extend(_riepilogo_date_percorso(percorso) or ['Date non ancora inserite.'])
    righe.extend(['', 'Iscritti:'])
    for iscrizione in iscrizioni:
        extra = iscrizione.extra_dict()
        consenso_immagini = (
            f'{len(iscrizione.autorizzazioni_immagini_attive)} autorizzazioni attive'
            if iscrizione.autorizzazioni_immagini_attive
            else 'Nessuna autorizzazione attiva'
        )
        righe.append(
            f'- {iscrizione.nome} | Tel {iscrizione.telefono} | Email {iscrizione.email or "non indicata"} | '
            f'DPP {extra.get("data_presunta_parto", "non indicata")} | Partner {extra.get("partner_presente", "non indicato")} | '
            f'Immagini {consenso_immagini}'
        )
        if incontri:
            stati = []
            for incontro in incontri:
                presenza = presenze.get((iscrizione.id, incontro.id))
                if not presenza or presenza.presente is None:
                    valore = '-'
                else:
                    valore = 'P' if presenza.presente else 'A'
                stati.append(f'{incontro.numero}:{valore}')
            righe.append(f'  Presenze: {" ".join(stati)}')

    pdf = _crea_pdf_testuale(f'Iscritti - {percorso.titolo}', righe)
    filename = f'{percorso.slug}-iscritti.pdf'
    return Response(
        pdf,
        mimetype='application/pdf',
        headers={'Content-Disposition': f'attachment; filename="{filename}"'}
    )


@app.route('/admin/iscrizione-corso/aggiungi', methods=['POST'])
@login_required
def aggiungi_iscrizione_corso_manuale():
    if not _csrf_admin_valido():
        flash('Richiesta non valida. Riprova.', 'error')
        return redirect(url_for('admin') + '#admin-corsi')

    corso_id = request.form.get('corso_id', type=int)
    corso = Corso.query.filter_by(id=corso_id).with_for_update().first() if corso_id else None
    if not corso or corso.archiviato_il or corso.stato in {'Annullato', 'Concluso'}:
        flash('Seleziona un corso o laboratorio valido.', 'error')
        return redirect(url_for('admin') + '#admin-corsi')
    callback = None
    if 'callback_id' in request.form:
        callback = locked_callback(request.form.get('callback_id', type=int))
        if not callback_course_matches(callback, corso):
            abort(400)
        if matching_callback_registrations(callback).filter(IscrizioneCorso.corso_id == corso.id,
                db.func.lower(IscrizioneCorso.nome) == callback.nome.lower()).first():
            flash('Esiste già un’iscrizione con questi recapiti. Verifica il nominativo e collegala.', 'error')
            return redirect(url_for('dettaglio_admin', tipo='IscrizioneCorso', entita_id=callback.id))
    tipo_richiesta = request.form.get('tipo_richiesta', 'iscrizione_effettiva').strip()
    if callback:
        tipo_richiesta = 'open_day' if corso.tipo == 'accompagnamento-nascita' else 'iscrizione_effettiva'
    if tipo_richiesta not in TIPI_RICHIESTA_CORSO:
        tipo_richiesta = 'iscrizione_effettiva'
    if tipo_richiesta == 'open_day' and corso.tipo != 'accompagnamento-nascita':
        flash('Il flusso open day è disponibile soltanto per il corso di accompagnamento alla nascita.', 'error')
        return redirect(url_for('admin', corso_id=corso.id) + '#admin-corsi')

    persona_id = request.form.get('persona_id', type=int)
    persona = _persona_v2_attiva(persona_id)
    if persona_id and persona is None:
        flash('La persona selezionata non è più disponibile.', 'error')
        return redirect(url_for('admin') + '#admin-corsi')

    nome = request.form.get('nome', '').strip()
    telefono = request.form.get('telefono', '').strip()
    email = request.form.get('email', '').strip()
    codice_fiscale = request.form.get('codice_fiscale', '').strip()
    nome_bambino = request.form.get('nome_bambino', '').strip()
    eta_bambino = request.form.get('eta_bambino', '').strip()
    extras = {}
    payment = request.form.get('manual_payment')
    individual_entry = (not showcase_enabled() and tipo_richiesta != 'ricontatto'
                        and corso.tipo in ('bls-d', 'baby-first-aid'))
    if individual_entry and 'posti' in request.form and request.form.get('posti', type=int) != 1:
        flash('Aggiungi un adulto alla volta, con una scheda per partecipante.', 'error')
        return redirect(url_for('dettaglio_admin', tipo='Corso', entita_id=corso.id))
    if corso.tipo == 'accompagnamento-nascita' and tipo_richiesta != 'ricontatto':
        tipo_richiesta = 'open_day'
    if tipo_richiesta not in ('open_day', 'ricontatto') and not showcase_enabled():
        try:
            if payment is not None or tipo_richiesta == 'iscrizione_effettiva':
                if payment not in MANUAL_PAYMENTS:
                    raise ValueError('Seleziona la modalità di pagamento.')
                extras['manual_payment'] = payment
            if corso.weaning:
                extras['weaning'] = weaning_details(request.form, utc_now())
            if corso.tipo == 'bls-d':
                extras['academy'] = participant_details(request.form)
                nome = extras['academy']['first_name'] + ' ' + extras['academy']['last_name']
        except ValueError as error:
            flash(str(error), 'error')
            return redirect(url_for('dettaglio_admin', tipo='Corso', entita_id=corso.id))
    if persona:
        try:
            _aggiorna_persona_v2_da_snapshot(
                persona,
                nome=nome,
                telefono=telefono,
                email=email,
                codice_fiscale=codice_fiscale,
            )
        except PatientDataValidationError as errore:
            flash(str(errore), 'error')
            return redirect(url_for('admin') + '#admin-corsi')
    else:
        if not nome or len(nome) > 100:
            flash('Inserisci nome e cognome della persona.', 'error')
            return redirect(url_for('admin') + '#admin-corsi')
        if not telefono or not _telefono_valido(telefono):
            flash('Inserisci un numero di telefono valido.', 'error')
            return redirect(url_for('admin') + '#admin-corsi')
        try:
            persona = _persona_v2_da_codice_fiscale(codice_fiscale)
            if persona:
                _aggiorna_persona_v2_da_snapshot(
                    persona,
                    nome=nome,
                    telefono=telefono,
                    email=email,
                    codice_fiscale=codice_fiscale,
                )
            else:
                persona = _crea_persona_v2_da_snapshot(
                    nome,
                    telefono,
                    email,
                    codice_fiscale,
                )
        except PatientDataValidationError as errore:
            flash(str(errore), 'error')
            return redirect(url_for('admin') + '#admin-corsi')

    nome = nome or persona.nome_completo
    telefono = telefono or persona.telefono
    email = email or persona.email or ''
    codice_fiscale = codice_fiscale or persona.codice_fiscale or ''

    if not nome or len(nome) > 100:
        flash('Inserisci nome e cognome della persona.', 'error')
        return redirect(url_for('admin') + '#admin-corsi')
    if not telefono or not _telefono_valido(telefono):
        flash('Inserisci un numero di telefono valido.', 'error')
        return redirect(url_for('admin') + '#admin-corsi')
    if extras.get('manual_payment') and not email:
        flash('Indica l’email del partecipante per la conferma e il promemoria.', 'error')
        return redirect(url_for('dettaglio_admin', tipo='Corso', entita_id=corso.id))
    if email and not _email_valida(email):
        flash('Inserisci un indirizzo email valido.', 'error')
        return redirect(url_for('admin') + '#admin-corsi')
    if len(codice_fiscale) > 32:
        flash('Il codice fiscale è troppo lungo.', 'error')
        return redirect(url_for('admin') + '#admin-corsi')
    if len(nome_bambino) > 100:
        flash('Il nome del bambino è troppo lungo.', 'error')
        return redirect(url_for('admin') + '#admin-corsi')
    if len(eta_bambino) > 40:
        flash('L\'età del bambino è troppo lunga.', 'error')
        return redirect(url_for('admin') + '#admin-corsi')

    stato = request.form.get('stato', 'Confermato').strip()
    if extras.get('manual_payment'):
        stato = 'Confermato'
    if stato not in STATI_ISCRIZIONE_VALIDI:
        stato = 'Confermato'

    partecipazione = request.form.get('partecipazione', '').strip() or 'Inserimento manuale'
    if individual_entry:
        partecipazione = 'Iscrizione individuale'
    participant_count = 1
    kind = catalog.edition_key(corso)
    counted_participation = kind in {'disostruzione-pediatrica', 'incontro-sonno'} and tipo_richiesta != 'ricontatto'
    if counted_participation:
        raw_count = request.form.get('participant_count', str(_posti_iscrizione_da_partecipazione(partecipazione)))
        if raw_count not in {'1', '2'}:
            db.session.rollback()
            flash('Scegli uno o due partecipanti.', 'error')
            return redirect(url_for('dettaglio_admin', tipo='Corso', entita_id=corso.id))
        participant_count = int(raw_count)
        quote = catalog.catalog_quote(kind, participant_count)
        participation_label = 'Coppia' if participant_count == 2 else 'Singolo'
        partecipazione = f'{participation_label} {quote["total_cents"] // 100} euro'
    posti = request.form.get('posti', type=int)
    if posti is None or posti < 0:
        posti = _posti_iscrizione_da_partecipazione(partecipazione)
    if counted_participation:
        posti = participant_count if kind == 'disostruzione-pediatrica' else 1
    if tipo_richiesta == 'open_day':
        partecipazione = 'Un posto famiglia'
        posti = 0 if stato in NON_OCCUPYING_REGISTRATION_STATUSES else 1
    if tipo_richiesta == 'ricontatto':
        posti = 0
    elif extras.get('weaning'):
        posti = extras['weaning']['child_count']
    if extras.get('manual_payment'):
        if not posti:
            flash('Indica almeno un posto per l’iscrizione confermata.', 'error')
            return redirect(url_for('dettaglio_admin', tipo='Corso', entita_id=corso.id))
        adults = request.form.get('weaning_adults', default=1, type=int) if kind == 'svezzamento' else participant_count
        quote = quote_for_edition(corso, partecipazione, adults,
                                  children=extras['weaning']['child_count'] if kind == 'svezzamento' else 1)
        if quote:
            extras['offer_quote'] = quote
            if kind == 'svezzamento':
                extras['weaning_family'] = new_family(extras['weaning'], quote, payment)
                terms = current_course_document('svezzamento')
                extras['condizioni_corso_versione'] = terms['version']
                extras['condizioni_corso_testo'] = '\n\n'.join(
                    [terms['title'], *(heading + '\n' + '\n'.join(lines) for heading, lines in terms['sections'])])
            if payment == 'Pagamento già effettuato':
                extras['balance_cents'] = 0
            elif payment == 'Pagamento il giorno del corso':
                extras['balance_cents'] = quote['total_cents']
            elif quote['balance_cents']:
                extras['balance_cents'] = quote['balance_cents']

    if (tipo_richiesta == 'open_day' and stato not in NON_OCCUPYING_REGISTRATION_STATUSES
            and not _corso_accetta_prenotazione_online(corso, 1)):
        db.session.rollback()
        abort(409)
    if stato not in NON_OCCUPYING_REGISTRATION_STATUSES:
        capacity_response = confirm_admin_course_capacity(corso, posti,
            url_for('dettaglio_admin', tipo='Corso', entita_id=corso.id))
        if capacity_response is not None:
            return capacity_response
    motivo_superamento = request.form.get('superamento_capienza_motivo', '').strip()
    if request.form.get('confirm_capacity') == '1':
        motivo_superamento = motivo_superamento or 'Superamento della capienza confermato dall’amministratore.'

    try:
        billing = None if tipo_richiesta in {'ricontatto', 'open_day'} else read_billing_details(request.form)
    except BillingError as error:
        db.session.rollback()
        flash(str(error), 'error')
        return redirect(url_for('admin', corso_id=corso.id) + '#admin-corsi')

    extra = {
        **extras,
        'inserimento_admin': True,
        'nome_bambino': nome_bambino,
        'eta_bambino': eta_bambino,
    }
    extra = {chiave: valore for chiave, valore in extra.items() if valore not in ['', None]}

    iscrizione = IscrizioneCorso(
        billing_details=billing,
        corso_id=corso.id,
        persona_v2=persona,
        corso_tipo=corso.tipo or '',
        corso_titolo=corso.titolo,
        nome=nome,
        telefono=telefono,
        email=email,
        codice_fiscale=codice_fiscale,
        data_corso=_etichetta_data_corso(corso),
        partecipazione=partecipazione,
        note=request.form.get('note', '').strip(),
        dati_extra=json.dumps(extra, ensure_ascii=False),
        tipo_richiesta=tipo_richiesta,
        posti=posti,
        consenso_privacy=_checkbox_checked('consenso_privacy'),
        consenso_immagini=False,
        stato=stato,
        posti_richiesti=1 if tipo_richiesta == 'open_day' else posti,
        scadenza_gestione=prossima_scadenza_lavorativa() if stato in {'Nuova', 'Contattato'} else None,
        superamento_capienza_motivo=motivo_superamento or None,
    )
    db.session.add(iscrizione)
    db.session.flush()
    if callback:
        if stato != 'Confermato':
            abort(400)
        record_callback(callback, 'Iscritto', registration_id=iscrizione.id)
    _sync_patient_privacy_consent(persona, 'IscrizioneCorso', iscrizione)
    db.session.commit()
    if stato == 'Confermato' and tipo_richiesta != 'ricontatto':
        email_inviata = invia_email_conferma_iscrizione_corso(iscrizione)
        if email_inviata is True:
            flash('Iscritto aggiunto, salvato in rubrica ed email di conferma inviata.', 'success')
        elif email_inviata is None:
            flash('Iscritto aggiunto e confermato, ma l’email è mancante: contattalo manualmente.', 'error')
        else:
            flash('Iscritto aggiunto e confermato, ma l’email non è partita. Controlla il registro eventi.', 'error')
    else:
        flash('Iscritto aggiunto al corso e salvato in rubrica.', 'success')
    return redirect(url_for('dettaglio_admin', tipo='Corso', entita_id=corso.id, _anchor='partecipanti-corso'))


@app.route('/admin/corso/elimina/<int:id>', methods=['POST'])
@login_required
def elimina_corso(id):
    token = request.form.get('_csrf_token')
    if not token or token != session.get('_csrf_token'):
        flash('Richiesta non valida. Riprova.', 'error')
        return redirect(url_for('admin'))

    corso = db.get_or_404(Corso, id)

    if corso.archiviato_il is not None:
        flash('Edizione già archiviata; nessuna nuova email inviata.', 'success')
        return redirect(url_for('admin') + '#admin-corsi')

    # Salva i dati dell'edizione prima dell'archiviazione.
    etichetta_edizione = _etichetta_data_corso(corso)

    # L'annullamento del corso deve essere salvato anche se Calendar
    # o l'invio delle email dovessero successivamente fallire.
    corso.archiviato_il = utc_now()
    corso.stato = 'Annullato'
    db.session.commit()

    calendar_ok = elimina_evento_calendario_corso(corso)

    registra_modifica(
        'archiviazione',
        'Corso',
        corso.id,
        {'stato': 'Annullato'}
    )

    esito_email = _invia_annullamento_corso_ai_confermati(corso, etichetta_edizione)
    _flash_annullamento_corso('Edizione archiviata', esito_email, calendar_ok)

    return redirect(url_for('admin') + '#admin-corsi')


@app.route('/admin/corso/<int:id>/modifica', methods=['POST'])
@login_required
def modifica_corso_admin(id):
    if not _csrf_admin_valido():
        abort(400)
    corso = db.get_or_404(Corso, id)
    if corso.tipo == 'bls-d' and 'academy_type' in request.form and not showcase_enabled():
        try:
            corso.academy_type = read_academy_type()
        except ValueError as error:
            flash(str(error), 'error')
            return redirect(url_for('dettaglio_admin', tipo='Corso', entita_id=id))
    if 'payment_price' in request.form or 'payment_due_percent' in request.form:
        try:
            corso.payment_price_cents, corso.payment_due_percent = read_edition_pricing(request.form)
        except ValueError as error:
            db.session.rollback()
            flash(str(error), 'error')
            return redirect(url_for('admin') + '#admin-corsi')
    if corso.tipo == 'incontro-sonno' and 'questionnaire_deadline' in request.form:
        try:
            corso.questionnaire_deadline = read_questionnaire_deadline(request.form, request.form.get('data', ''))
        except ValueError:
            db.session.rollback()
            flash('Verifica la scadenza del questionario.', 'error')
            return redirect(_url_dettaglio_admin('Corso', corso.id))
    archiviato_precedente = corso.archiviato_il
    precedente = {campo: getattr(corso, campo) for campo in ['titolo', 'data', 'ora', 'luogo', 'durata_ore', 'capienza_massima', 'stato']}
    corso.titolo = request.form.get('titolo', '').strip()
    corso.data = request.form.get('data', '').strip()
    corso.ora = request.form.get('ora', '').strip()
    corso.luogo = request.form.get('luogo', '').strip()
    corso.descrizione = request.form.get('descrizione', '').strip()
    corso.durata_ore = _durata_corso_da_form(request.form.get('durata_ore', ''), corso.tipo)
    capienza = request.form.get('capienza_massima', type=int)
    if not showcase_enabled():
        capienza = catalog.CAPACITY.get(catalog.edition_key(corso), capienza)
    if not showcase_enabled() and corso.tipo == 'accompagnamento-nascita' and (not capienza or capienza < 1):
        db.session.rollback()
        flash('Indica la capienza dell’open day in posti famiglia.', 'error')
        return redirect(url_for('dettaglio_admin', tipo='Corso', entita_id=corso.id))
    corso.capienza_massima = capienza if capienza and capienza > 0 else None
    stato = request.form.get('stato', corso.stato)
    corso.stato = stato if stato in STATI_CORSO_VALIDI else corso.stato
    if not corso.titolo or not corso.data:
        db.session.rollback()
        flash('Titolo e data del corso sono obbligatori.', 'error')
        return redirect(url_for('admin') + '#admin-corsi')
    annullamento_edizione = corso.stato == 'Annullato' and (
        precedente['stato'] != 'Annullato' or archiviato_precedente is None
    )
    if corso.stato == 'Annullato' and corso.archiviato_il is None:
        corso.archiviato_il = utc_now()
    elif precedente['stato'] == 'Annullato' and corso.stato != 'Annullato':
        corso.archiviato_il = None
    dopo = {campo: getattr(corso, campo) for campo in precedente}
    etichetta_edizione = _etichetta_data_corso(corso)
    modifiche_organizzative = any(precedente[campo] != dopo[campo] for campo in ['titolo', 'data', 'ora', 'luogo'])
    destinatari = IscrizioneCorso.query.filter(
        IscrizioneCorso.corso_id == corso.id,
        IscrizioneCorso.stato.notin_(NON_OCCUPYING_REGISTRATION_STATUSES),
        IscrizioneCorso.email != '',
        IscrizioneCorso.archiviata_il.is_(None),
    ).all()
    invia_aggiornamento = (
        not annullamento_edizione
        and corso.stato != 'Annullato'
        and modifiche_organizzative
        and bool(destinatari)
        and request.form.get('conferma_notifiche') == '1'
    )
    db.session.commit()
    calendar_ok = (
        elimina_evento_calendario_corso(corso)
        if corso.stato == 'Annullato'
        else crea_o_aggiorna_evento_calendario_corso(corso)
    )
    registra_modifica('modifica', 'Corso', corso.id, {'prima': precedente, 'dopo': dopo})
    if annullamento_edizione:
        esito_email = _invia_annullamento_corso_ai_confermati(corso, etichetta_edizione)
        _flash_annullamento_corso('Corso annullato', esito_email, calendar_ok)
        return redirect(url_for('admin') + '#admin-corsi')
    if invia_aggiornamento:
        for iscrizione in destinatari:
            msg = Message(
                subject=f'Aggiornamento · {corso.titolo}',
                recipients=[iscrizione.email],
                body=(
                    f'Buongiorno {iscrizione.nome},\n\n'
                    f'sono stati aggiornati i dettagli dell’edizione di {corso.titolo}.\n\n'
                    f'Data e luogo: {_etichetta_data_corso(corso)}\n\n'
                    'Per chiarimenti o per comunicare una variazione, puoi contattare '
                    'lo studio ai seguenti recapiti:\n\n'
                    f'{_firma_email_studio()}'
                ),
            )
            try:
                _invia_email_tracciata(msg, 'IscrizioneCorso', iscrizione.id)
            except Exception:
                registra_evento('email', 'errore', 'Aggiornamento corso non inviato a un partecipante.', 'IscrizioneCorso', iscrizione.id)
    if modifiche_organizzative and destinatari and not invia_aggiornamento:
        messaggio = 'Corso aggiornato; nessuna email inviata ai partecipanti.'
    else:
        messaggio = 'Corso aggiornato.'
    if not calendar_ok:
        messaggio += ' Sincronizzazione Calendar da verificare.'
    flash(messaggio, 'success' if calendar_ok else 'error')
    return redirect(url_for('admin') + '#admin-corsi')


@app.route('/admin/corso/<int:id>/duplica', methods=['POST'])
@login_required
def duplica_corso_admin(id):
    if not _csrf_admin_valido():
        abort(400)
    origine = db.get_or_404(Corso, id)
    nuova_data = request.form.get('data', '').strip()
    if not nuova_data:
        flash('Indica la data della nuova edizione.', 'error')
        return redirect(url_for('admin') + '#admin-corsi')
    duplicato = Corso(
        academy_type=origine.academy_type, weaning=origine.weaning,
        payment_price_cents=origine.payment_price_cents,
        payment_due_percent=origine.payment_due_percent,
        titolo=origine.titolo,
        tipo=origine.tipo,
        descrizione=origine.descrizione,
        data=nuova_data,
        ora=request.form.get('ora', '').strip() or origine.ora,
        luogo=origine.luogo,
        durata_ore=origine.durata_ore,
        capienza_massima=origine.capienza_massima,
        stato='Aperto',
    )
    db.session.add(duplicato)
    db.session.commit()
    crea_o_aggiorna_evento_calendario_corso(duplicato)
    registra_modifica('duplicazione', 'Corso', duplicato.id, {'origine_id': origine.id})
    flash('Nuova edizione duplicata senza iscritti.', 'success')
    return redirect(url_for('admin', corso_id=duplicato.id) + '#admin-corsi')


@app.route('/admin/corso/<int:id>/unisci', methods=['POST'])
@login_required
def unisci_corso_admin(id):
    if not _csrf_admin_valido():
        abort(400)
    destination_id = request.form.get('corso_destinazione_id', type=int)
    courses = Corso.query.filter(Corso.id.in_([id, destination_id])).order_by(Corso.id).with_for_update().all()
    origine = next((course for course in courses if course.id == id), None)
    destinazione = next((course for course in courses if course.id == destination_id), None)
    if origine is None:
        abort(404)
    if not destinazione or destinazione.id == origine.id:
        flash('Seleziona un’edizione di destinazione diversa.', 'error')
        return redirect(url_for('admin') + '#admin-corsi')
    if (not same_course_activity(origine, destinazione) or origine.archiviato_il or destinazione.archiviato_il
            or destinazione.stato not in {'Aperto', 'Completo'}):
        abort(409)
    # A D159 cancellation is autonomous evidence, including after its invite is consumed.
    source_registrations = (IscrizioneCorso.query.filter_by(corso_id=origine.id)
        .order_by(IscrizioneCorso.id).populate_existing().with_for_update().all())
    if any(item.stato == 'Annullato' and course_recovery.applies(item.extra_dict())
           and item.extra_dict().get('full_cancel_d159') for item in source_registrations):
        abort(409, description='Questa edizione contiene rinunce D-159: conserva le pratiche originarie e gestisci separatamente gli spostamenti.')
    capacity_response = confirm_admin_course_capacity(destinazione, _posti_attivi_corso(origine.id),
        url_for('dettaglio_admin', tipo='Corso', entita_id=origine.id))
    if capacity_response is not None:
        return capacity_response
    iscrizioni = IscrizioneCorso.query.filter_by(corso_id=origine.id).all()
    for iscrizione in iscrizioni:
        iscrizione.corso = destinazione
        iscrizione.corso_tipo = destinazione.tipo or iscrizione.corso_tipo
        iscrizione.corso_titolo = destinazione.titolo
        iscrizione.data_corso = _etichetta_data_corso(destinazione)
    origine.archiviato_il = utc_now()
    origine.stato = 'Annullato'
    db.session.commit()
    elimina_evento_calendario_corso(origine)
    registra_modifica('fusione_edizioni', 'Corso', destinazione.id, {'origine_id': origine.id, 'iscrizioni_spostate': len(iscrizioni)})
    flash(f'Edizioni unite: spostate {len(iscrizioni)} iscrizioni.', 'success')
    return redirect(url_for('admin', corso_id=destinazione.id) + '#admin-corsi')


def next_weaning_edition(origin):
    return Corso.query.filter(
        Corso.weaning.is_(True), Corso.tipo == origin.tipo, Corso.stato != 'Annullato',
        tuple_(Corso.data, db.func.coalesce(Corso.ora, ''), Corso.id) >
        (origin.data, origin.ora or '', origin.id),
    ).order_by(Corso.data, Corso.ora, Corso.id).first()


def weaning_credit_options(item):
    options = []
    for index, record in enumerate(item.extra_dict().get('weaning_reductions', [])):
        if record.get('credit_status') != 'pending':
            continue
        origin = db.session.get(Corso, record['origin_course_id'])
        following = next_weaning_edition(origin) if origin else None
        candidates = []
        if (following and not following.archiviato_il and following.stato in {'Aperto', 'Completo'}
                and following.data >= local_today().isoformat() and item.persona_v2_id):
            candidates = IscrizioneCorso.query.filter_by(
                corso_id=following.id, persona_v2_id=item.persona_v2_id,
                stato='Confermato', archiviata_il=None, dati_anonimizzati_il=None,
            ).all()
        options.append(dict(index=index, record=record, edition=following, candidates=candidates))
    return options


app.jinja_env.globals['weaning_credit_options'] = weaning_credit_options


import course_receipts


def course_receipt_history(item):
    return CourseReceipt.query.filter_by(registration_id=item.id).order_by(CourseReceipt.id).all()


app.jinja_env.globals.update(course_receipt_positions=course_receipts.positions,
                            course_receipt_history=course_receipt_history)


@app.post('/admin/iscrizione-corso/<int:id>/incasso')
@login_required
def course_receipt_action(id):
    if showcase_enabled() or not validate_csrf_token():
        abort(400)
    item, _ = lock_course_registration(id)
    if item.archiviata_il or item.dati_anonimizzati_il:
        abort(404)
    if not item.corso or not catalog.uses_catalog_fees(item.extra_dict()):
        abort(409)
    action = request.form.get('action')
    try:
        if action == 'correct':
            reason = request.form.get('reason', '').strip()
            original = db.session.get(CourseReceipt, request.form.get('operation_id', type=int))
            if (not reason or not original or original.registration_id != id
                    or original.action == 'correct'
                    or CourseReceipt.query.filter_by(corrects_id=original.id).first()):
                abort(409)
            before = course_receipts.financial_guard(item, item.extra_dict())
            if before != original.after:
                abort(409, description='La posizione economica è cambiata: impossibile correggere automaticamente.')
            occupied = item.posti if item.stato == 'Confermato' else 0
            restored = original.before['seats'] if original.before['state'] == 'Confermato' else 0
            capacity_response = confirm_admin_course_capacity(
                item.corso, max(0, restored - occupied), _url_dettaglio_admin('IscrizioneCorso', id))
            if capacity_response is not None:
                return capacity_response
            extra = course_receipts.restore(item, original)
            member, amount, method = original.member, -original.amount_cents, original.method
        elif action in ('settle', 'no_show'):
            if any(key in request.form for key in ('amount', 'amount_cents', 'balance_cents')):
                abort(400)
            member = request.form.get('member', 'all')
            method = request.form.get('method') if action == 'settle' else None
            extra, amount, before = course_receipts.apply(item, action, member, method)
        else:
            abort(400)
    except ValueError as error:
        abort(409, description=str(error))
    item.dati_extra = json.dumps(extra, ensure_ascii=False)
    db.session.add(CourseReceipt(registration_id=id, action=action, member=member,
        amount_cents=amount, method=method, actor=str(current_user.id), before=before,
        after=course_receipts.financial_guard(item, extra),
        corrects_id=original.id if action == 'correct' else None,
        reason=reason if action == 'correct' else None))
    db.session.commit()
    flash('Operazione registrata nello storico.', 'success')
    return redirect(_url_dettaglio_admin('IscrizioneCorso', id))


@app.post('/admin/iscrizione-corso/<int:id>/gestione-quota')
@login_required
def manage_course_fee(id):
    if showcase_enabled() or not validate_csrf_token():
        abort(400)
    action = request.form.get('action')
    target_id = request.form.get('target_id', type=int) if action == 'apply_weaning_credit' else None
    target_course_id = db.session.scalar(db.select(IscrizioneCorso.corso_id).where(IscrizioneCorso.id == target_id)) if target_id else None
    if action == 'decline_recovery':
        item, courses = course_recovery_service['lock_for_decline'](id)
    else:
        item, courses = lock_course_registration(id, target_course_id)
    if item.archiviata_il or item.dati_anonimizzati_il:
        abort(404)
    if item.tipo_richiesta == 'ricontatto' or not item.corso or catalog.edition_key(item.corso) not in catalog.NAMES:
        abort(400)
    extra = item.extra_dict()
    if not catalog.uses_catalog_fees(extra):
        abort(409)
    result = item
    if action == 'reduce_weaning':
        if (catalog.edition_key(item.corso) != 'svezzamento' or item.stato != 'Confermato'
                or request.form.get('notice') not in ('yes', 'no') or extra.get('recovery_pending')):
            abort(409)
        try:
            extra = reduce_family(extra, int(request.form.get('adults', '')),
                [int(value) for value in request.form.getlist('children')], request.form['notice'] == 'yes',
                utc_now().isoformat(), item.corso_id)
        except (ValueError, TypeError) as error:
            abort(409, description=str(error))
        item.posti = item.posti_richiesti = len(extra['weaning_family']['child_ids'])
    elif action in {'apply_weaning_credit', 'decline_weaning_credit'}:
        index = request.form.get('credit_index', type=int)
        records = extra.get('weaning_reductions', [])
        if index is None or index < 0 or index >= len(records) or records[index].get('credit_status') != 'pending':
            abort(409)
        record = records[index]
        if action == 'decline_weaning_credit':
            record.update(credit_status='forfeited', resolved_at=utc_now().isoformat())
        else:
            target = IscrizioneCorso.query.filter_by(id=target_id).populate_existing().with_for_update().first()
            origin = db.session.get(Corso, record['origin_course_id'])
            following = next_weaning_edition(origin) if origin else None
            if (not target or target.id == item.id or target.corso_id not in courses
                    or not following or target.corso_id != following.id
                    or following.archiviato_il or following.stato not in {'Aperto', 'Completo'}
                    or following.data < local_today().isoformat() or target.stato != 'Confermato'
                    or target.archiviata_il or target.dati_anonimizzati_il
                    or not item.persona_v2_id or target.persona_v2_id != item.persona_v2_id):
                abort(409)
            target_extra = target.extra_dict()
            family = target_extra.get('weaning_family')
            balance = target_extra.get('balance_cents', (family or {}).get('quote', {}).get('balance_cents', 0))
            if not family or balance < record['credit_cents'] or target_extra.get('recovery_pending'):
                abort(409)
            target_extra['balance_cents'] = balance - record['credit_cents']
            family['paid_cents'] += record['credit_cents']
            target_extra.setdefault('weaning_credits_received', []).append(dict(
                source_id=item.id, credit_index=index, amount_cents=record['credit_cents'], at=utc_now().isoformat()))
            target.dati_extra = json.dumps(target_extra, ensure_ascii=False)
            record.update(credit_status='used', target_id=target.id, resolved_at=utc_now().isoformat())
    elif action == 'refund':
        if extra.get('refund_status') != 'Da rimborsare':
            abort(409)
        extra['refund_status'] = 'Rimborsato'
    elif action == 'decline_recovery':
        if not extra.get('recovery_pending'):
            abort(409)
        course_recovery_service['release_declined_hold'](item)
        extra.update(recovery_pending=False, recovery_used=True, balance_cents=0)
    elif action == 'questionnaire':
        if item.corso_tipo != 'incontro-sonno' or item.stato != 'Confermato' or extra.get('questionnaire_received'):
            abort(409)
        received = local_now_naive()
        extra['questionnaire_received'] = received.isoformat()
        extra['questionnaire_on_time'] = received <= questionnaire_deadline(item.corso)
    elif action == 'cancel':
        if extra.get('receipt_positions') and (request.form.get('member', 'all') != 'all' or 'No show' in extra['receipt_positions'].values()):
            abort(409, description='Correggi prima le operazioni individuali nello storico incassi.')
        if item.stato != 'Confermato' or request.form.get('notice') not in ('yes', 'no'):
            abort(409)
        timely = request.form['notice'] == 'yes'
        subject = request.form.get('member', 'all')
        if subject not in ('all', 'first', 'second'):
            abort(400)
        if subject != 'all':
            if item.corso_tipo != 'disostruzione-pediatrica' or item.posti != 2:
                abort(409)
            name = extra.get('nome_secondo_partecipante')
            if not name:
                abort(409)
            guest = dict(name=name, email=extra.pop('second_email', '') or item.email,
                         tax_code=extra.pop('codice_fiscale_secondo_partecipante', ''))
            extra.pop('nome_secondo_partecipante', None)
            extra['guests'] = [guest]
            second, = confirm_group_members(item, extra)
            db.session.flush()
            second_info = second.extra_dict()
            balance = 1900 if timely else 1500
            split_quote = dict(total_cents=1500 + balance, due_cents=1500, balance_cents=balance, due_percent=None)
            for person, info in ((item, extra), (second, second_info)):
                person.partecipazione = 'Iscrizione individuale'
                info.update(offer_quote=split_quote, balance_cents=balance)
                person.dati_extra = json.dumps(info, ensure_ascii=False)
            if subject == 'second':
                item, extra = second, second_info
            result = item
        item.stato = 'Annullato'
        item.posti = 0
        extra['notice_respected'] = timely
        if course_recovery.applies(extra) and subject == 'all':
            extra['full_cancel_d159'] = True
        entitled = timely and not extra.get('recovery_used') and not extra.get('questionnaire_on_time')
        if item.corso_tipo == 'baby-first-aid':
            if entitled and extra.get('manual_payment') != 'Pagamento il giorno del corso':
                extra['refund_status'] = 'Da rimborsare'
        elif entitled:
            extra['recovery_pending'] = True
        if not extra.get('recovery_pending'):
            extra['balance_cents'] = 0
    else:
        abort(400)
    item.dati_extra = json.dumps(extra, ensure_ascii=False)
    db.session.commit()
    if action == 'cancel' and course_recovery.applies(extra):
        body = 'La rinuncia è registrata.'
        if extra.get('recovery_pending'):
            body += ' Seguirà un invito personale alla prima edizione successiva disponibile, senza nuova iscrizione automatica.'
        _invia_email_partecipante_corso(item, 'Conferma della disdetta', body + '\n' + _firma_email_studio(), 'Conferma disdetta non inviata.')
    if action in {'cancel', 'reduce_weaning'}:
        _segnala_prossimo_lista_attesa(item.corso)
    if action in {'reduce_weaning', 'apply_weaning_credit', 'decline_weaning_credit'}:
        registra_modifica(action, 'IscrizioneCorso', item.id, {'target_id': target_id})
    if action == 'cancel' and extra.get('full_cancel_d159') and extra.get('recovery_pending'):
        return redirect(url_for('course_recovery_admin'))
    flash('Posizione del partecipante aggiornata.', 'success')
    return redirect(_url_dettaglio_admin('IscrizioneCorso', result.id))


@app.route('/admin/iscrizione-corso/<int:id>/sposta', methods=['POST'])
@login_required
def sposta_iscrizione_corso_admin(id):
    if not _csrf_admin_valido():
        abort(400)
    destination_id = request.form.get('corso_destinazione_id', type=int)
    iscrizione, courses = lock_course_registration(id, destination_id)
    destinazione = courses.get(destination_id)
    if not destinazione:
        abort(400)
    if (not same_course_activity(iscrizione.corso, destinazione) or destinazione.archiviato_il
            or destinazione.stato not in {'Aperto', 'Completo'}):
        abort(409)
    details = iscrizione.extra_dict()
    if course_recovery.applies(details) and details.get('full_cancel_d159') and details.get('recovery_pending'):
        abort(409, description='Usa l’invito personale: la pratica originaria deve restare invariata.')
    if details.get('offer_quote') or details.get('recovery_pending'):
        if (not iscrizione.corso or catalog.edition_key(destinazione) != catalog.edition_key(iscrizione.corso)
                or destinazione.id == iscrizione.corso_id or destinazione.archiviato_il
                or destinazione.stato not in ('Aperto', 'Completo') or destinazione.data < local_today().isoformat()
                or (iscrizione.stato == 'Annullato' and not details.get('recovery_pending'))):
            abort(409)
        if details.get('recovery_pending'):
            origin = iscrizione.corso
            next_edition = Corso.query.filter(Corso.tipo == origin.tipo, Corso.weaning == origin.weaning,
                db.or_(Corso.data > origin.data, db.and_(Corso.data == origin.data, Corso.ora > (origin.ora or ''))),
                Corso.archiviato_il.is_(None), Corso.stato != 'Annullato'
            ).order_by(Corso.data, Corso.ora, Corso.id).first()
            if not next_edition or next_edition.id != destinazione.id:
                flash('Scegli l’edizione immediatamente successiva per il recupero.', 'error')
                return redirect(_url_dettaglio_admin('IscrizioneCorso', iscrizione.id))
            details = course_recovery.without_received_credit(details)
            details.update(recovery_pending=False, recovery_used=True)
            details.pop('questionnaire_reminder', None)
            details.pop('questionnaire_received', None)
            details.pop('questionnaire_on_time', None)
            iscrizione.stato = 'Confermato'
            iscrizione.posti = iscrizione.posti_richiesti
            iscrizione.dati_extra = json.dumps(details, ensure_ascii=False)
    if destinazione.id != iscrizione.corso_id and (iscrizione.stato not in NON_OCCUPYING_REGISTRATION_STATUSES):
        capacity_response = confirm_admin_course_capacity(destinazione, iscrizione.posti or iscrizione.posti_richiesti or 1,
            _url_dettaglio_admin('IscrizioneCorso', iscrizione.id))
        if capacity_response is not None:
            return capacity_response
    origine_id = iscrizione.corso_id
    edizione_precedente = iscrizione.data_corso
    iscrizione.corso = destinazione
    iscrizione.corso_tipo = destinazione.tipo or iscrizione.corso_tipo
    iscrizione.corso_titolo = destinazione.titolo
    iscrizione.data_corso = _etichetta_data_corso(destinazione)
    db.session.commit()
    registra_modifica('spostamento_edizione', 'IscrizioneCorso', iscrizione.id, {'origine_id': origine_id, 'destinazione_id': destinazione.id})
    if origine_id:
        origine = db.session.get(Corso, origine_id)
        if origine:
            _segnala_prossimo_lista_attesa(origine)
    if request.form.get('send_email') == 'no':
        flash('Partecipante spostato.', 'success')
        return redirect(_url_dettaglio_admin('IscrizioneCorso', iscrizione.id))
    in_lista_attesa = iscrizione.stato in STATI_LISTA_ATTESA
    email_inviata = None if in_lista_attesa else invia_email_spostamento_iscrizione_corso(
        iscrizione,
        edizione_precedente,
    )
    if in_lista_attesa:
        flash('Persona spostata; nessuna email inviata perché è in lista d’attesa. Contattala telefonicamente.', 'success')
    elif email_inviata is True:
        flash('Partecipante spostato; email inviata con la nuova edizione.', 'success')
    elif email_inviata is None:
        flash('Partecipante spostato, ma l’email è mancante: contattalo manualmente.', 'error')
    else:
        flash('Partecipante spostato, ma l’email non è partita. Controlla il registro eventi.', 'error')
    return redirect(_url_dettaglio_admin('IscrizioneCorso', iscrizione.id))


@app.route('/admin/corso/<int:id>/export.csv')
@login_required
def esporta_corso_csv(id):
    corso = db.get_or_404(Corso, id)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(['nome', 'telefono', 'email', 'codice_fiscale', 'partecipazione', 'posti', 'stato', 'note'])
    for iscrizione in IscrizioneCorso.query.filter_by(corso_id=corso.id).order_by(IscrizioneCorso.nome):
        writer.writerow([iscrizione.nome, iscrizione.telefono, iscrizione.email, iscrizione.codice_fiscale, iscrizione.partecipazione, iscrizione.posti, iscrizione.stato, iscrizione.note])
    return Response(buffer.getvalue(), mimetype='text/csv; charset=utf-8', headers={'Content-Disposition': f'attachment; filename="corso-{corso.id}-iscritti.csv"'})


@app.route('/admin/corso/<int:id>/export.pdf')
@login_required
def esporta_corso_pdf(id):
    corso = db.get_or_404(Corso, id)
    iscrizioni = IscrizioneCorso.query.filter_by(corso_id=corso.id).order_by(IscrizioneCorso.nome).all()
    righe = [f'Corso: {corso.titolo}', f'Data: {_etichetta_data_corso(corso)}', f'Capienza nominale: {corso.capienza_massima or "non impostata"}', '', 'Partecipanti:']
    righe.extend([f'- {i.nome} | {i.telefono} | {i.email or "email non indicata"} | posti {i.posti} | {i.stato}' for i in iscrizioni] or ['Nessuna iscrizione.'])
    pdf = _crea_pdf_testuale(f'Iscritti - {corso.titolo}', righe)
    return Response(pdf, mimetype='application/pdf', headers={'Content-Disposition': f'attachment; filename="corso-{corso.id}-iscritti.pdf"'})


@app.route('/admin/iscrizione-corso/<int:id>/lab-updates/revoke', methods=['POST'])
@login_required
def revoke_course_lab_updates(id):
    if not _csrf_admin_valido():
        abort(400)
    registration = db.get_or_404(IscrizioneCorso, id)
    if registration.corso_tipo != 'disostruzione-pediatrica':
        abort(400)
    extra = registration.extra_dict()
    consent = extra.get('lab_updates_consent', {})
    if consent.get('accepted'):
        consent['accepted'] = False
        consent['revoked_at'] = utc_now().isoformat()
        extra['lab_updates_consent'] = consent
        extra.pop('eta_bambino', None)
        registration.dati_extra = json.dumps(extra, ensure_ascii=False)
        db.session.commit()
        registra_modifica('revoca_proposte_laboratori', 'IscrizioneCorso', registration.id)
    flash('Consenso per le proposte di laboratori revocato; età del bambino rimossa.', 'success')
    return redirect(_url_dettaglio_admin('IscrizioneCorso', registration.id))


@app.route('/admin/iscrizione-corso/<int:id>/<stato>', methods=['POST'])
@login_required
def aggiorna_stato_iscrizione_corso(id, stato):
    if stato not in STATI_ISCRIZIONE_VALIDI:
        abort(400)
    token = request.form.get('_csrf_token')
    if not token or token != session.get('_csrf_token'):
        flash('Richiesta non valida. Riprova.', 'error')
        return redirect(url_for('admin'))
    iscrizione, courses = lock_course_registration(id)
    extra = iscrizione.extra_dict()
    if extra.get('receipt_positions') and stato != iscrizione.stato:
        flash('Usa Correggi nello storico incassi con una motivazione prima di cambiare stato.', 'error')
        return redirect(_url_dettaglio_admin('IscrizioneCorso', iscrizione.id))
    if ((extra.get('offer_quote') and iscrizione.stato == 'Confermato' and stato == 'Annullato')
            or (iscrizione.stato == 'Annullato' and 'notice_respected' in extra)):
        flash('Gestisci la disdetta o il recupero dal dettaglio della quota.', 'error')
        return redirect(_url_dettaglio_admin('IscrizioneCorso', iscrizione.id))
    if (stato == 'Confermato' and (extra.get('nexi_deposit') or extra.get('nexi_quote'))
            and extra.get('nexi_payment', {}).get('status') != 'paid'):
        flash('Per questa iscrizione il posto si conferma soltanto dopo l’acconto Nexi verificato.', 'error')
        return redirect(_url_dettaglio_admin('IscrizioneCorso', iscrizione.id))
    stato_precedente = iscrizione.stato
    patient = None
    patient_created = False
    if stato == stato_precedente and stato in STATI_LISTA_ATTESA and not iscrizione.persona_v2:
        try:
            patient, patient_created = _ensure_patient_for_course_registration(iscrizione)
        except AmbiguousPatientMatchError as errore:
            db.session.rollback()
            flash(str(errore), 'error')
            return redirect(_url_dettaglio_admin('IscrizioneCorso', iscrizione.id))
        db.session.commit()
        _audit_automatic_course_patient_link(
            iscrizione,
            patient,
            patient_created,
            'creazione_anagrafica_da_lista_attesa',
        )
        flash('Stato invariato; scheda paziente collegata alla lista d’attesa.', 'success')
        return redirect(url_for('admin'))
    if stato == stato_precedente:
        flash('Stato invariato; nessuna nuova email inviata.', 'success')
        return redirect(url_for('admin'))
    if (
        stato == 'Confermato'
        and iscrizione.tipo_richiesta == 'ricontatto'
        and not iscrizione.corso
        and not iscrizione.percorso_accompagnamento
    ):
        flash('Collega prima la richiesta di interesse a un’edizione: il posto non può ancora essere confermato.', 'error')
        return redirect(url_for('admin'))
    if iscrizione.corso_id:
        course = courses[iscrizione.corso_id]
        was_blocking = (stato_precedente not in NON_OCCUPYING_REGISTRATION_STATUSES
                        and not iscrizione.archiviata_il)
        additional = 0
        if not was_blocking or iscrizione.posti == 0:
            additional = iscrizione.posti or iscrizione.posti_richiesti or 1
        if (iscrizione.tipo_richiesta == 'open_day' and stato == 'Confermato'
                and (course.archiviato_il or course.stato not in {'Aperto', 'Completo'}
                     or course.data < local_today().isoformat()
                     or (additional and not _corso_accetta_prenotazione_online(course, 1)))):
            abort(409)
        if stato not in NON_OCCUPYING_REGISTRATION_STATUSES:
            capacity_response = confirm_admin_course_capacity(course, additional,
                _url_dettaglio_admin('IscrizioneCorso', iscrizione.id))
            if capacity_response is not None:
                return capacity_response
            if additional and request.form.get('confirm_capacity') == '1':
                iscrizione.superamento_capienza_motivo = 'Superamento della capienza confermato dall’amministratore.'
    iscrizione.stato = stato
    if stato == 'Annullato':
        iscrizione.archiviata_il = iscrizione.archiviata_il or utc_now()
    elif stato_precedente == 'Annullato':
        iscrizione.archiviata_il = None
    if stato not in {'Lista attesa', 'Invitato'} and iscrizione.posti == 0:
        iscrizione.posti = iscrizione.posti_richiesti or 1
    if stato == 'Confermato' or stato in STATI_LISTA_ATTESA:
        try:
            patient, patient_created = _ensure_patient_for_course_registration(iscrizione)
        except AmbiguousPatientMatchError as errore:
            db.session.rollback()
            flash(str(errore), 'error')
            return redirect(_url_dettaglio_admin('IscrizioneCorso', iscrizione.id))
    group_members = []
    if stato == 'Confermato' and extra.get('guests'):
        group_members = confirm_group_members(iscrizione, extra)
        iscrizione.dati_extra = json.dumps(extra, ensure_ascii=False)
    db.session.commit()
    registra_modifica('cambio_stato', 'IscrizioneCorso', iscrizione.id, {'da': stato_precedente, 'a': stato})
    if patient:
        _audit_automatic_course_patient_link(
            iscrizione,
            patient,
            patient_created,
            (
                'creazione_anagrafica_da_conferma'
                if stato == 'Confermato'
                else 'creazione_anagrafica_da_lista_attesa'
            ),
        )
    email_inviata = None
    if stato == 'Confermato':
        email_inviata = invia_email_conferma_iscrizione_corso(iscrizione)
        for member in group_members:
            if member.corso_tipo == 'bls-d':
                invia_email_conferma_iscrizione_corso(member)
    elif stato == 'Annullato' and stato_precedente not in STATI_LISTA_ATTESA:
        email_inviata = invia_email_annullamento_iscrizione_corso(
            iscrizione,
            stato_precedente,
        )
    if stato == 'Annullato' and iscrizione.corso:
        _segnala_prossimo_lista_attesa(iscrizione.corso)
    if stato in {'Confermato', 'Annullato'}:
        azione = 'confermata' if stato == 'Confermato' else 'annullata'
        if stato == 'Annullato' and stato_precedente in STATI_LISTA_ATTESA:
            flash('Iscrizione annullata; nessuna email inviata perché era in lista d’attesa.', 'success')
        elif email_inviata is True:
            flash(f'Iscrizione {azione}; email inviata al partecipante.', 'success')
        elif email_inviata is None:
            flash(f'Iscrizione {azione}, ma l’email è mancante: contatta il partecipante manualmente.', 'error')
        else:
            flash(f'Iscrizione {azione}, ma l’email non è partita. Controlla il registro eventi.', 'error')
    else:
        flash('Stato iscrizione aggiornato.', 'success')
    return redirect(url_for('admin'))


@app.route('/api/orari-occupati/<data>')
def orari_occupati(data):
    # Restituisce la lista degli orari occupati per la data specificata (YYYY-MM-DD)
    ignore_id = request.args.get('ignore_id', type=int) if current_user.is_authenticated else None
    ignored_appointment = db.session.get(Appuntamento, ignore_id) if ignore_id else None
    ignored_event_id = (
        ignored_appointment.google_event_id
        if ignored_appointment and ignored_appointment.data == data
        else None
    )
    orari = {
        ora for ora in ORARI_DISPONIBILI
        if slot_occupato_db(
            data,
            ora,
            DURATA_SLOT_MINUTI,
            ignore_appuntamento_id=ignore_id,
        )
    }
    # Aggiungi chiusure ricorrenti dello studio: domeniche, festivi e sabato pomeriggio
    orari |= orari_non_prenotabili_per_chiusura(data)
    # Aggiungi gli orari occupati su Arzamed/Google Calendar (appuntamenti e chiusure studio)
    orari |= orari_occupati_da_calendario(data, ignored_event_id)
    return jsonify(sorted(orari))


import course_recovery
course_recovery_service = course_recovery.install(app, globals())


# ─── AVVIO ───

if __name__ == '__main__':
    app.run(debug=True)
