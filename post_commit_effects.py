"""Independent best-effort effects after a successful domain commit.

This is not a durable outbox. An ambiguous external failure is never retried
here; an operator must reconcile it before resending a notification.
"""

from collections.abc import Callable


def run_post_commit_effect(
    session, effect: Callable[[], bool], report_failure: Callable[[str], None],
) -> bool:
    """Isolate unexpected secondary failures without undoing committed data.

    Existing integration helpers already record their own False outcomes;
    report_failure is used only for exceptions escaping those helpers.
    The caller must not have unrelated pending writes when invoking this.
    """
    if session.new or session.dirty or session.deleted:
        raise RuntimeError('Post-commit effect requires a clean unit of work.')
    try:
        return bool(effect())
    except Exception as error:
        session.rollback()
        try:
            report_failure(type(error).__name__)
        except Exception:
            session.rollback()
            # The reporter itself can fail (for example during a DB outage).
            # The application reporter must log a safe diagnostic before writing.
        return False
