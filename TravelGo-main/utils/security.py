"""Security utilities: CSRF helpers and request validation."""
from datetime import datetime, timezone, timedelta
from secrets import token_urlsafe
from flask import session, request


CSRF_SESSION_KEY = 'csrf_token'
CSRF_ISSUED_AT_KEY = 'csrf_issued_at'


def issue_csrf_token(ttl_seconds=7200):
    """Issue or rotate CSRF token and store it in session."""
    now = datetime.now(timezone.utc)
    token = session.get(CSRF_SESSION_KEY)
    issued_at = session.get(CSRF_ISSUED_AT_KEY)

    if token and issued_at:
        try:
            issued = datetime.fromisoformat(issued_at)
            if issued.tzinfo is None:
                issued = issued.replace(tzinfo=timezone.utc)
            if now - issued < timedelta(seconds=ttl_seconds):
                return token
        except ValueError:
            pass

    token = token_urlsafe(32)
    session[CSRF_SESSION_KEY] = token
    session[CSRF_ISSUED_AT_KEY] = now.isoformat()
    return token


def get_submitted_csrf_token():
    """Read token from header or form body."""
    return (
        request.headers.get('X-CSRF-Token')
        or request.form.get('csrf_token')
        or request.headers.get('X-CSRFToken')
    )


def validate_csrf_token(submitted_token):
    """Validate submitted token against session."""
    if not submitted_token:
        return False
    expected = session.get(CSRF_SESSION_KEY)
    return bool(expected and submitted_token == expected)
