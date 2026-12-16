"""Per-application extension construction; no scheduler starts on import."""

from dataclasses import dataclass
from typing import Any

from apscheduler.schedulers.background import BackgroundScheduler
from flask import Flask, request, current_app
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_login import LoginManager
from flask_mail import Mail
from flask_sqlalchemy import SQLAlchemy
from flask_talisman import Talisman

try:
    from flask_migrate import Migrate
except ImportError:  # Retain the local-development compatibility contract.
    Migrate = None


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


@dataclass(frozen=True)
class ApplicationExtensions:
    db: SQLAlchemy
    mail: Mail
    migrate: Any
    scheduler: BackgroundScheduler
    login_manager: LoginManager
    limiter: Limiter
    talisman: Talisman


def exempt_from_application_limit() -> bool:
    return request.endpoint in {'static', 'healthz'}


def content_security_policy() -> dict:
    """Return a fresh policy; extensions may mutate their configuration."""
    return {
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
    }


def initialize_extensions(
    app: Flask, profile: str, *, database: SQLAlchemy | None = None,
) -> ApplicationExtensions:
    """Bind exactly one set of extensions to a configured Flask core."""
    if 'studio_extensions' in app.extensions:
        raise RuntimeError('Le estensioni applicative sono già inizializzate.')

    limiter = Limiter(
        get_remote_address,
        application_limits=['10000 per day', '1000 per hour'],
        application_limits_exempt_when=exempt_from_application_limit,
        headers_enabled=True,
        storage_uri='memory://',
    )
    limiter.init_app(app)

    db = database if database is not None else SQLAlchemy()
    db.init_app(app)
    mail = MailWithRecipientOverride()
    mail.init_app(app)
    migrate = Migrate() if Migrate is not None else None
    if migrate is not None:
        migrate.init_app(app, db)

    scheduler = BackgroundScheduler()
    login_manager = LoginManager()
    login_manager.login_view = 'login'
    login_manager.session_protection = 'basic'
    login_manager.init_app(app)

    talisman = Talisman()
    talisman.init_app(
        app,
        content_security_policy=content_security_policy(),
        force_https=profile == 'production',
        session_cookie_secure=profile == 'production',
        session_cookie_http_only=True,
        session_cookie_samesite='Lax',
        referrer_policy='no-referrer',
    )
    result = ApplicationExtensions(
        db=db, mail=mail, migrate=migrate, scheduler=scheduler,
        login_manager=login_manager, limiter=limiter, talisman=talisman,
    )
    app.extensions['studio_extensions'] = result
    return result
