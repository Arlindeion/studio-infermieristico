"""Register native GET blueprints and build-only legacy URL aliases."""

from collections.abc import Callable, Mapping

from flask import Blueprint, Flask

from endpoint_contract import BLUEPRINT_ROUTES, legacy_endpoint


def register_read_routes(
    app: Flask, blueprint_name: str, import_name: str,
    views: Mapping[str, Callable],
) -> None:
    routes = BLUEPRINT_ROUTES[blueprint_name]
    if set(views) != {name for name, _ in routes}:
        raise ValueError('Route Blueprint incomplete o inattese.')
    if any(not callable(view) for view in views.values()):
        raise TypeError('View Blueprint non valida.')
    if blueprint_name in app.blueprints:
        raise RuntimeError('Blueprint già registrato.')
    existing = {rule.endpoint for rule in app.url_map.iter_rules()}
    if any(name in existing or f'{blueprint_name}.{name}' in existing for name, _ in routes):
        raise RuntimeError('Endpoint già registrato: rimuovere la route precedente.')
    blueprint = Blueprint(blueprint_name, import_name)
    for name, path in routes:
        blueprint.add_url_rule(path, endpoint=name, view_func=views[name], methods=['GET'])
    app.register_blueprint(blueprint)

    # Old templates, redirects and emails can still call url_for('homepage').
    # These rules build URLs only and cannot dispatch requests or bypass hooks.
    for name, path in routes:
        rule, = app.url_map.iter_rules(f'{blueprint_name}.{name}')
        app.add_url_rule(
            path, endpoint=name, methods=sorted(rule.methods or ()),
            build_only=True, provide_automatic_options=False,
        )
    app.jinja_env.globals['legacy_endpoint'] = legacy_endpoint
