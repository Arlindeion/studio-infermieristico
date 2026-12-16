"""First factory boundary: configured Flask core, not the legacy route registry."""

from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from werkzeug.middleware.proxy_fix import ProxyFix

from application_extensions import ApplicationExtensions, initialize_extensions
from auth_security import validate_runtime_profile


def create_core_app(
    import_name: str,
    profile: str,
    config_object: object,
    *,
    database: SQLAlchemy | None = None,
) -> tuple[Flask, ApplicationExtensions]:
    """Construct an isolated core without importing app.py or starting jobs.

    The caller owns registration of models, routes, CLI and application hooks.
    The existing full runtime validation remains in the legacy composition root.
    No environment variables are modified and no database schema is created.
    """
    app = Flask(import_name)
    app.config.from_object(config_object)
    validate_runtime_profile(profile, app.config.get('APP_ENV'))
    if profile == 'paz_a2_postgres_testing':
        dedicated_url = app.config.get('SQLALCHEMY_DATABASE_URI')
        if (
            not app.config.get('PAZ_A2_POSTGRES_TEST_URL_IS_EXPLICIT')
            or not isinstance(dedicated_url, str)
            or not dedicated_url.startswith('postgresql')
        ):
            raise RuntimeError(
                'PAZ-A2 PostgreSQL test config richiede PAZ_A2_TEST_DATABASE_URL esplicito.'
            )
    if profile == 'production':
        app.config["SESSION_COOKIE_SECURE"] = True
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    return app, initialize_extensions(app, profile, database=database)
