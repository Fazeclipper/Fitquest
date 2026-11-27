Run all tests with:   python -m pytest -v

pytest "fixtures" are reusable set-up pieces. A test asks for one just by
naming it as an argument, e.g.  def test_x(trainer_client): ...

Every test gets a brand-new temporary database, so tests never affect each
other or your real data.
"""
import re

import pytest

from fitquest import create_app
from fitquest.config import TestConfig
from fitquest.db import get_db, init_db

PASSWORD = "Passw0rd!"


@pytest.fixture
def app(tmp_path):
    app = create_app(TestConfig, {"DATABASE": str(tmp_path / "test.sqlite")})
    with app.app_context():
        init_db()
    return app


def csrf(client, url="/login"):
    """Load a page and read the hidden CSRF token from its HTML."""
    html = client.get(url).get_data(as_text=True)
    return re.search(r'name="csrf-token" content="([^"]+)"', html).group(1)


def post(client, url, data=None, **kw):
    data = dict(data or {})
    data["csrf_token"] = csrf(client)
    return client.post(url, data=data, **kw)


def login(client, email, password=PASSWORD):
    return post(client, "/login", {"email": email, "password": password})


def make_trainer(client, name="Tina Trainer", email="tina@example.com"):
    post(client, "/register", {"name": name, "email": email, "password": PASSWORD})
    return client


@pytest.fixture
def trainer_client(app):
    """A browser that is logged in as a trainer."""
    return make_trainer(app.test_client())


@pytest.fixture
def client_id(app, trainer_client):
    """The trainer creates a client; returns the new client's id."""
    post(trainer_client, "/trainer/clients/new",
         {"name": "Carl Client", "email": "carl@example.com", "password": PASSWORD, "goal": "Get fit"})
    with app.app_context():
        return get_db().execute("SELECT id FROM users WHERE email = 'carl@example.com'").fetchone()[0]


@pytest.fixture
def exercise_ids(app):
    with app.app_context():
        rows = get_db().execute("SELECT id, name FROM exercises").fetchall()
        return {r["name"]: r["id"] for r in rows}


@pytest.fixture
def client_browser(app, client_id):
    """A browser logged in as the client."""
    c = app.test_client()
    login(c, "carl@example.com")
    return c
