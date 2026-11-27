import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    SECRET_KEY = os.environ.get("FITQUEST_SECRET_KEY", "dev-change-me-before-deploying")
    DATABASE = os.environ.get(
        "FITQUEST_DATABASE", os.path.join(BASE_DIR, "..", "instance", "fitquest.sqlite")
    )
    # Cookies: not readable by JavaScript, and only sent from our own site.
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    TESTING = False


class TestConfig(Config):
    """Used by the automated tests: a fresh temporary database each time."""
    TESTING = True
    SECRET_KEY = "test-key"
