from conftest import PASSWORD, csrf, login, make_trainer, post


def test_pages_need_login(app):
    c = app.test_client()
    r = c.get("/trainer/")
    assert r.status_code == 302 and "/login" in r.location


def test_register_trainer_and_land_on_dashboard(app):
    c = app.test_client()
    r = post(c, "/register", {"name": "Tina", "email": "t@example.com", "password": PASSWORD}, follow_redirects=True)
    assert r.status_code == 200
    assert "Trainer dashboard" in r.get_data(as_text=True)


def test_weak_password_rejected(app):
    c = app.test_client()
    r = post(c, "/register", {"name": "Tina", "email": "t@example.com", "password": "short"}, follow_redirects=True)
    assert "at least 8 characters" in r.get_data(as_text=True)


def test_duplicate_email_rejected(app):
    make_trainer(app.test_client(), email="dup@example.com")
    c = app.test_client()
    r = post(c, "/register", {"name": "Other", "email": "dup@example.com", "password": PASSWORD}, follow_redirects=True)
    assert "already exists" in r.get_data(as_text=True)


def test_wrong_password_gives_generic_error(app):
    make_trainer(app.test_client(), email="t@example.com")
    c = app.test_client()
    r = login(c, "t@example.com", "WrongPass99")
    assert r.status_code == 200
    assert "Email or password is incorrect" in r.get_data(as_text=True)


def test_password_is_hashed_not_stored(app):
    make_trainer(app.test_client(), email="t@example.com")
    from fitquest.db import get_db
    with app.app_context():
        stored = get_db().execute("SELECT password_hash FROM users").fetchone()[0]
    assert PASSWORD not in stored


def test_post_without_csrf_token_is_blocked(app):
    c = app.test_client()
    csrf(c)  # start a session
    r = c.post("/login", data={"email": "x@example.com", "password": "whatever1"})
    assert r.status_code == 400


def test_logout(trainer_client):
    r = post(trainer_client, "/logout")
    assert r.status_code == 302
    assert trainer_client.get("/trainer/").status_code == 302   # back to login


def test_open_redirect_blocked(app):
    make_trainer(app.test_client(), email="t@example.com")
    c = app.test_client()
    data = {"email": "t@example.com", "password": PASSWORD, "csrf_token": csrf(c)}
    r = c.post("/login?next=//evil.example.com", data=data)
    assert "evil" not in r.location
