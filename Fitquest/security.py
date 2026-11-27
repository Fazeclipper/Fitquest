import secrets
from functools import wraps

from flask import abort, g, redirect, request, session, url_for


# ----Login / role check

def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.get("user") is None:
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def role_required(role):
    """Only let users with this role in. Others get a 403 Forbidden page."""
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if g.user["role"] != role:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


# ---- CSRF

def generate_csrf_token():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_hex(16)
    return session["_csrf"]


def check_csrf():
    """Called before every POST request (see auth.py)."""
    if request.method != "POST":
        return
    sent = request.form.get("csrf_token") or request.headers.get("X-CSRFToken")
    expected = session.get("_csrf")
    if not expected or not sent or not secrets.compare_digest(sent, expected):
        abort(400, description="Security token missing or wrong. Refresh the page and try again.")


# -----input helpers

def to_int(value, default=None, lo=None, hi=None):
    """Turn form text into an int safely. Returns default if empty/invalid/out of range."""
    try:
        n = int(str(value).strip())
    except (TypeError, ValueError):
        return default
    if (lo is not None and n < lo) or (hi is not None and n > hi):
        return default
    return n


def to_float(value, default=None, lo=None, hi=None):
    try:
        n = float(str(value).strip())
    except (TypeError, ValueError):
        return default
    if (lo is not None and n < lo) or (hi is not None and n > hi):
        return default
    return round(n, 2)
