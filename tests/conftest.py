import os

# IMPORTANTE: va impostato prima che qualsiasi test importi `app`, così
# configurazione, scheduler e integrazioni esterne restano in modalità test.
os.environ['FLASK_ENV'] = 'testing'


import pytest
from sqlalchemy import event


@pytest.fixture
def database_writes(app):
    """Observe ORM/SQL writes without collecting statements or parameter values."""
    from app import db

    writes = []

    def capture(_conn, _cursor, statement, _params, _context, _many):
        verb = statement.lstrip().split(None, 1)[0].upper()
        if verb in {'INSERT', 'UPDATE', 'DELETE', 'REPLACE'}:
            writes.append(verb)

    engine = db.engine
    event.listen(engine, 'before_cursor_execute', capture)
    try:
        yield writes
    finally:
        event.remove(engine, 'before_cursor_execute', capture)
