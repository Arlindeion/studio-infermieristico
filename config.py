import os
import secrets
from datetime import timedelta

basedir = os.path.abspath(os.path.dirname(__file__))


def normalize_database_url(database_url):
    """Normalizza gli URL PostgreSQL forniti dagli hosting moderni."""
    if not database_url:
        return None
    if database_url.startswith('postgres://'):
        return database_url.replace('postgres://', 'postgresql+psycopg://', 1)
    if database_url.startswith('postgresql://'):
        return database_url.replace('postgresql://', 'postgresql+psycopg://', 1)
    return database_url


class Config:
    """Configurazione di base."""
    SECRET_KEY = os.environ.get('SECRET_KEY') or secrets.token_hex(32)
    SECRET_KEY_IS_EPHEMERAL = not bool(os.environ.get('SECRET_KEY'))
    SQLALCHEMY_DATABASE_URI = normalize_database_url(os.environ.get('DATABASE_URL')) or \
        'sqlite:///' + os.path.join(basedir, 'appuntamenti.db')
    DATABASE_URL_IS_EXPLICIT = bool(os.environ.get('DATABASE_URL'))
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_pre_ping': True,
    }
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # Impostazioni email
    MAIL_SERVER = os.environ.get('MAIL_SERVER')
    MAIL_PORT = int(os.environ.get('MAIL_PORT') or 587)
    MAIL_USE_TLS = os.environ.get('MAIL_USE_TLS', 'true').lower() in ['true', 'on', '1']
    MAIL_USE_SSL = os.environ.get('MAIL_USE_SSL', 'false').lower() in ['true', 'on', '1']
    MAIL_SUPPRESS_SEND = os.environ.get('MAIL_SUPPRESS_SEND', 'false').lower() in ['true', 'on', '1']
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD')
    MAIL_DEFAULT_SENDER = os.environ.get('MAIL_DEFAULT_SENDER')
    MAIL_ADMIN_RECIPIENT = os.environ.get('MAIL_ADMIN_RECIPIENT')
    MAIL_RECIPIENT_OVERRIDE = os.environ.get('MAIL_RECIPIENT_OVERRIDE')
    # Impostazioni sessione
    SESSION_COOKIE_SAMESITE = 'Lax'
    SESSION_COOKIE_HTTPONLY = True
    PERMANENT_SESSION_LIFETIME = timedelta(minutes=60)
    # CSRF
    WTF_CSRF_ENABLED = False  # gestiamo CSRF manualmente per ora
    # Per quanti secondi tenere in cache gli eventi letti tramite Google
    # Calendar API, per non interrogare Google ad ogni richiesta del sito.
    CALENDARIO_CACHE_SECONDI = int(os.environ.get('CALENDARIO_CACHE_SECONDI') or 300)
    # In caso di errore, una copia già letta resta utilizzabile per un tempo
    # limitato e il circuito evita raffiche di richieste verso Google.
    CALENDARIO_CACHE_STALE_SECONDI = int(
        os.environ.get('CALENDARIO_CACHE_STALE_SECONDI') or 900
    )
    CALENDARIO_CACHE_ERRORE_SECONDI = int(
        os.environ.get('CALENDARIO_CACHE_ERRORE_SECONDI') or 30
    )
    GOOGLE_CALENDAR_TIMEOUT_SECONDI = int(
        os.environ.get('GOOGLE_CALENDAR_TIMEOUT_SECONDI') or 5
    )
    # L'ingresso nell'admin può anticipare la riconciliazione oraria, ma una
    # finestra breve evita una chiamata a Google a ogni caricamento pagina.
    CALENDARIO_RICONCILIAZIONE_ADMIN_SECONDI = int(
        os.environ.get('CALENDARIO_RICONCILIAZIONE_ADMIN_SECONDI') or 180
    )
    # Lettura e scrittura Google Calendar usano lo stesso account di servizio
    # condiviso sul calendario operativo sincronizzato con Arzamed.
    GOOGLE_SERVICE_ACCOUNT_FILE = os.environ.get('GOOGLE_SERVICE_ACCOUNT_FILE')
    GOOGLE_CALENDAR_ID = os.environ.get('GOOGLE_CALENDAR_ID')
    GOOGLE_ANALYTICS_ID = os.environ.get('GOOGLE_ANALYTICS_ID')
    # Origine pubblica usata per canonical, Open Graph, dati strutturati e
    # collegamenti assoluti nelle email. In produzione deve essere esplicita,
    # così il sottodominio Render non può diventare accidentalmente canonico.
    PUBLIC_BASE_URL = os.environ.get('PUBLIC_BASE_URL')
    # Link predefinito legacy per i follow-up sonno. Le call gratuite hanno
    # un link Meet distinto generato dall'evento Google Calendar.
    SONNO_CALL_URL = os.environ.get('SONNO_CALL_URL')
    # D-123: PayPal sospeso fino a nuovo ordine. I link legacy non lo attivano;
    # la ripresa richiede una modifica esplicita e un collaudo dedicato.
    SONNO_PAYPAL_ENABLED = False
    PAYPAL_LINK_SONNO_MIRATA = os.environ.get('PAYPAL_LINK_SONNO_MIRATA')
    PAYPAL_LINK_SONNO_PERCORSO = os.environ.get('PAYPAL_LINK_SONNO_PERCORSO')
    PAYPAL_LINK_SONNO_AFFIANCAMENTO = os.environ.get('PAYPAL_LINK_SONNO_AFFIANCAMENTO')
    BONIFICO_INTESTATARIO = os.environ.get('BONIFICO_INTESTATARIO')
    BONIFICO_IBAN = os.environ.get('BONIFICO_IBAN')
    NEXI_SANDBOX_ENABLED = False
    # Prepared checkout remains unavailable until credentials and explicit activation.
    NEXI_ONLY = True
    NEXI_ENABLED = os.environ.get('NEXI_ENABLED', 'false').lower() in ['true', 'on', '1']
    NEXI_ENVIRONMENT = os.environ.get('NEXI_ENVIRONMENT', 'sandbox')
    NEXI_API_KEY = os.environ.get('NEXI_API_KEY')
    NEXI_PROBE_ID = os.environ.get('NEXI_PROBE_ID', '').strip()
    NEXI_SANDBOX_API_KEY = None
    NEXI_SANDBOX_ISOLATED = False
    PAYPAL_SANDBOX_ENABLED = False
    PAYPAL_SANDBOX_ISOLATED = False
    PAYPAL_SANDBOX_CLIENT_ID = None
    PAYPAL_SANDBOX_CLIENT_SECRET = None
    NEXI_COURSE_SANDBOX_ENABLED = os.environ.get(
        'NEXI_COURSE_SANDBOX_ENABLED', 'false'
    ).lower() in ['true', 'on', '1']
    NEXI_COURSE_SANDBOX_API_KEY = os.environ.get('NEXI_COURSE_SANDBOX_API_KEY')
    # Ambiente operativo distinto dalla configurazione Flask: development,
    # staging o production. Lo staging pubblico richiede autenticazione HTTP.
    APP_ENV = os.environ.get('APP_ENV') or 'development'
    PUBLIC_SITE_MODE = os.environ.get('PUBLIC_SITE_MODE', 'full')
    APP_BUILD_REVISION = os.environ.get('APP_BUILD_REVISION') or os.environ.get('RENDER_GIT_COMMIT')
    PAZ_A2_PLAN_TTL_SECONDS = int(os.environ.get('PAZ_A2_PLAN_TTL_SECONDS') or 3600)
    # Opt-in separato per collaudare integrazioni reali in uno staging pagato,
    # che resta comunque protetto da Basic Auth e noindex.
    STAGING_LIVE_INTEGRATIONS = os.environ.get(
        'STAGING_LIVE_INTEGRATIONS', 'false'
    ).lower() in ['true', 'on', '1']
    STAGING_LIVE_EMAILS = os.environ.get(
        'STAGING_LIVE_EMAILS', 'false'
    ).lower() in ['true', 'on', '1']
    STAGING_AUTH_USERNAME = os.environ.get('STAGING_AUTH_USERNAME')
    STAGING_AUTH_PASSWORD = os.environ.get('STAGING_AUTH_PASSWORD')
    # Usate soltanto per creare il primo amministratore su un database vuoto.
    # Dopo il bootstrap in produzione vanno rimosse dal gestore dei segreti.
    ADMIN_BOOTSTRAP_USERNAME = os.environ.get('ADMIN_BOOTSTRAP_USERNAME')
    ADMIN_BOOTSTRAP_PASSWORD = os.environ.get('ADMIN_BOOTSTRAP_PASSWORD')

class DevelopmentConfig(Config):
    """Configurazione di sviluppo."""
    DEBUG = True
    # In sviluppo, i cookie possono essere inviati anche su HTTP
    SESSION_COOKIE_SECURE = False

class ProductionConfig(Config):
    """Configurazione di produzione."""
    DEBUG = False
    PUBLIC_SITE_MODE = os.environ.get('PUBLIC_SITE_MODE', 'showcase')
    # In produzione, i cookie devono essere inviati solo su HTTPS
    SESSION_COOKIE_SECURE = True
    PREFERRED_URL_SCHEME = 'https'

class TestingConfig(Config):
    """Configurazione di test applicativa, sempre isolata su SQLite in-memory."""
    TESTING = True
    # Legacy regression fixtures opt into the new checkout in dedicated tests.
    NEXI_ONLY = False
    NEXI_ENABLED = False
    NEXI_API_KEY = None
    NEXI_PROBE_ID = ''
    NEXI_ENVIRONMENT = 'sandbox'
    PUBLIC_SITE_MODE = 'full'
    NEXI_COURSE_SANDBOX_ENABLED = False
    NEXI_COURSE_SANDBOX_API_KEY = None
    # Sicurezza: la suite applicativa non deve mai ereditare DATABASE_URL da
    # shell/.env. Le fixture usano create_all()/drop_all(), quindi qualunque
    # database esterno sarebbe distruttivo.
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    DATABASE_URL_IS_EXPLICIT = False
    # Disabilita CSRF durante i test
    WTF_CSRF_ENABLED = False
    # Disabilita il rate limiting durante i test: altrimenti, siccome i
    # contatori di Flask-Limiter restano in memoria per tutta la durata del
    # processo pytest (non si resettano da un test all'altro), una suite con
    # più login/prenotazioni ravvicinate rischia di far scattare i limiti a
    # metà test, causando fallimenti intermittenti indipendenti dal codice.
    RATELIMIT_ENABLED = False
    # Email non inviate realmente durante i test
    MAIL_SUPPRESS_SEND = True
    # Durante i test non contattiamo mai Google Calendar
    GOOGLE_SERVICE_ACCOUNT_FILE = None
    GOOGLE_CALENDAR_ID = None
    GOOGLE_ANALYTICS_ID = None
    PUBLIC_BASE_URL = None
    SONNO_CALL_URL = None
    PAYPAL_LINK_SONNO_MIRATA = None
    PAYPAL_LINK_SONNO_PERCORSO = None
    PAYPAL_LINK_SONNO_AFFIANCAMENTO = None
    BONIFICO_INTESTATARIO = None
    BONIFICO_IBAN = None
    APP_ENV = 'testing'
    STAGING_LIVE_INTEGRATIONS = False
    STAGING_LIVE_EMAILS = False
    STAGING_AUTH_USERNAME = None
    STAGING_AUTH_PASSWORD = None


class PazA2PostgresTestingConfig(TestingConfig):
    """Configurazione test-only per il gate PostgreSQL PAZ-A2.

    Viene selezionata soltanto dai subprocess della suite opt-in e usa
    esclusivamente PAZ_A2_TEST_DATABASE_URL: il generico DATABASE_URL non viene
    mai considerato. L'app verifica inoltre che l'URL dedicato sia presente e
    PostgreSQL prima di inizializzare il database.
    """
    SQLALCHEMY_DATABASE_URI = normalize_database_url(
        os.environ.get('PAZ_A2_TEST_DATABASE_URL')
    ) or 'sqlite:///:memory:'
    DATABASE_URL_IS_EXPLICIT = bool(os.environ.get('PAZ_A2_TEST_DATABASE_URL'))
    PAZ_A2_POSTGRES_TEST_URL_IS_EXPLICIT = bool(
        os.environ.get('PAZ_A2_TEST_DATABASE_URL')
    )

class PaymentSandboxConfig(TestingConfig):
    """Disposable payment demo; never inherits a real database or integrations."""
    TESTING = False
    APP_ENV = 'payment_sandbox'
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    NEXI_SANDBOX_ENABLED = True
    NEXI_SANDBOX_ISOLATED = True
    NEXI_SANDBOX_API_KEY = os.environ.get('NEXI_SANDBOX_API_KEY')
    PUBLIC_BASE_URL = os.environ.get('NEXI_SANDBOX_PUBLIC_BASE_URL')
    SECRET_KEY = secrets.token_hex(32)
    MAIL_SERVER = None
    MAIL_USERNAME = None
    MAIL_PASSWORD = None
    MAIL_DEFAULT_SENDER = 'sandbox@example.invalid'
    MAIL_ADMIN_RECIPIENT = None


class PayPalSandboxConfig(TestingConfig):
    """Local Pay Later experiment, with no real database, email or Calendar."""
    TESTING = False
    APP_ENV = 'paypal_sandbox'
    PUBLIC_SITE_MODE = 'full'
    PAYPAL_SANDBOX_ENABLED = True
    PAYPAL_SANDBOX_ISOLATED = True
    SECRET_KEY = secrets.token_hex(32)
    MAIL_SERVER = None
    MAIL_USERNAME = None
    MAIL_PASSWORD = None
    MAIL_DEFAULT_SENDER = 'sandbox@example.invalid'
    MAIL_ADMIN_RECIPIENT = None


config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'paz_a2_postgres_testing': PazA2PostgresTestingConfig,
    'payment_sandbox': PaymentSandboxConfig,
    'paypal_sandbox': PayPalSandboxConfig,
    'default': DevelopmentConfig
}
