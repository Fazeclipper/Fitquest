from conftest import PASSWORD, login, make_trainer, post
from Fitquest.db import get_db


def test_add_client(trainer_client, client_id):
    r = trainer_client.get("/trainer/clients")
    assert "Carl Client" in r.get_data(as_text=True)


def test_client_cannot_open_trainer_pages(client_browser):
    assert client_browser.get("/trainer/").status_code == 403


def test_trainer_cannot_see_another_trainers_client(app, client_id):
    other = make_trainer(app.test_client(), name="Other", email="other@example.com")
    assert other.get(f"/trainer/clients/{client_id}").status_code == 404
    r = post(other, f"/trainer/clients/{client_id}/plan/add", {"day": 0, "exercise_id": 1})
    assert r.status_code == 404


def add(trainer_client, client_id, ex_id, day=0):
    return post(trainer_client, f"/trainer/clients/{client_id}/plan/add", {"day": day, "exercise_id": ex_id})


def test_plan_add_update_delete(app, trainer_client, client_id, exercise_ids):
    add(trainer_client, client_id, exercise_ids["Push-Up"])
    with app.app_context():
        item = get_db().execute("SELECT * FROM plan_items").fetchone()
    assert item["day_of_week"] == 0 and item["reps"] == 10

    post(trainer_client, f"/trainer/clients/{client_id}/plan/{item['id']}/update",
         {"sets": 4, "reps": 12, "duration_seconds": "", "rest_seconds": 90, "weight_kg": "", "notes": "Chest to floor"})
    with app.app_context():
        item = get_db().execute("SELECT * FROM plan_items").fetchone()
    assert (item["sets"], item["reps"], item["rest_seconds"], item["notes"]) == (4, 12, 90, "Chest to floor")

    post(trainer_client, f"/trainer/clients/{client_id}/plan/{item['id']}/delete")
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM plan_items").fetchone()[0] == 0


def test_plan_update_rejects_bad_numbers(app, trainer_client, client_id, exercise_ids):
    add(trainer_client, client_id, exercise_ids["Push-Up"])
    with app.app_context():
        item_id = get_db().execute("SELECT id FROM plan_items").fetchone()[0]
    r = post(trainer_client, f"/trainer/clients/{client_id}/plan/{item_id}/update",
             {"sets": 99, "reps": 10, "rest_seconds": 60}, follow_redirects=True)
    assert "Please give sets" in r.get_data(as_text=True)
    with app.app_context():
        assert get_db().execute("SELECT sets FROM plan_items").fetchone()[0] == 3   # unchanged


def test_plank_is_timed_by_default(app, trainer_client, client_id, exercise_ids):
    add(trainer_client, client_id, exercise_ids["Plank"])
    with app.app_context():
        item = get_db().execute("SELECT reps, duration_seconds FROM plan_items").fetchone()
    assert item["reps"] is None and item["duration_seconds"] == 30


def test_copy_day(app, trainer_client, client_id, exercise_ids):
    add(trainer_client, client_id, exercise_ids["Push-Up"], day=0)
    add(trainer_client, client_id, exercise_ids["Plank"], day=0)
    post(trainer_client, f"/trainer/clients/{client_id}/plan/copy", {"from_day": 0, "to_day": 3})
    with app.app_context():
        n = get_db().execute("SELECT COUNT(*) FROM plan_items WHERE day_of_week = 3").fetchone()[0]
    assert n == 2


def test_measurement_saved_and_shown(app, trainer_client, client_id):
    post(trainer_client, f"/trainer/clients/{client_id}/measurements",
         {"recorded_on": "2026-01-05", "weight_kg": "82.5", "waist_cm": "90"})
    with app.app_context():
        m = get_db().execute("SELECT * FROM measurements").fetchone()
    assert m["weight_kg"] == 82.5 and m["waist_cm"] == 90


def test_unrealistic_measurement_rejected(app, trainer_client, client_id):
    r = post(trainer_client, f"/trainer/clients/{client_id}/measurements",
             {"recorded_on": "2026-01-05", "weight_kg": "9999"}, follow_redirects=True)
    assert "at least one measurement" in r.get_data(as_text=True)


def test_delete_client_removes_their_data(app, trainer_client, client_id, exercise_ids):
    add(trainer_client, client_id, exercise_ids["Push-Up"])
    post(trainer_client, f"/trainer/clients/{client_id}/delete")
    with app.app_context():
        db = get_db()
        assert db.execute("SELECT COUNT(*) FROM users WHERE role='client'").fetchone()[0] == 0
        assert db.execute("SELECT COUNT(*) FROM plan_items").fetchone()[0] == 0
