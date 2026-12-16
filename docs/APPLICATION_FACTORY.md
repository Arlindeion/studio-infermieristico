# Application factory — tranche 1 (patch 0008)

## Boundary and contracts

The existing entry point `app:app` is still the complete application. Its
models, route decorators, request hooks, CLI commands and integrations are
registered exactly once by `app.py`. The `db`, `mail`, `migrate`, `scheduler`,
`login_manager`, `limiter` and `talisman` names remain available for existing
imports, tests and Alembic. No dependency or schema changes are required.

`application_factory.create_core_app(import_name, profile, config_object)`
constructs an independent Flask core and binds a fresh set of extensions via
`application_extensions.initialize_extensions`. It does **not** load the legacy
models, routes or CLI; do not use it as a new Gunicorn entry point. Production
runtime validation still runs in `app.py` before serving requests or starting
jobs. The factory checks environment/profile compatibility and the dedicated
PostgreSQL test URL before initializing extensions, but it does not replace the
full production validation. It does not create tables, contact Calendar or send
mail. Configuration remains sourced by `config.py` after `load_dotenv()` in the
legacy composition root. The logging setup stays there, not in the factory.

The Flask import name is passed through unchanged, preserving the original
static/template resource resolution. The CSP, rate limits, secure-cookie and
ProxyFix behavior are retained. The secure-cookie switch now uses the same
explicit profile that selects HTTPS enforcement. Running `python app.py` no
longer forces debug mode when the selected configuration disables it.

## Scheduler

`scheduler_lifecycle.py` holds seven job definitions, including the questionnaire cron schedule (including the
five-minute completion job from patch 0007). Job registration and startup now
occur at the end of `app.py`, after all routes and hooks have been registered.
The factory itself never starts the scheduler. Existing callbacks still own
their application contexts. Tests, the development reloader parent and
`DISABLE_SCHEDULER=1/true/yes` suppress job startup as before. Sequential calls
on the same running scheduler do not register or start jobs again. Coalescing
and one simultaneous instance per job are explicit, not distributed guarantees.

Keep the current single Gunicorn worker; this patch does not implement a
separate scheduler worker or a distributed job lease. CLI processes importing
`app.py` must set `DISABLE_SCHEDULER=true` when they must not run background
jobs. Do not enable multiple web workers on the strength of this patch.

## Verification on the local repository

Apply after patches 0001–0007. Run with the existing isolated test environment:

```sh
python -m pytest -q tests/test_scheduler_lifecycle.py tests/test_application_factory.py
python -m pytest -q
node --test tests/js/*.test.js
git diff --check
```

Before any rollout verify the full Flask test suite, route and CLI contracts,
HTTPS/cookie headers, the existing migration commands, and scheduler behavior
in isolated staging. Never use live Calendar, SMTP, payment credentials or the
production database for these checks. No change to deployment configuration is
part of this patch.

## Remaining architecture work

The ORM registry is now shared and the two public Blueprints have explicit
registration functions. The remaining controllers and callbacks still depend
on the legacy module. The core factory alone cannot serve the full site.
