from datetime import date

from conftest import csrf, post
from Fitquest.db import get_db

TODAY = date.today().weekday()


def build_plan(app, trainer_client, client_id, exercise_ids):
    """Push-Up 3x10 and Plank 3x30s on today's weekday."""
    for name in ("Push-Up", "Plank"):
        post(trainer_client, f"/trainer/clients/{client_id}/plan/add",
             {"day": TODAY, "exercise_id": exercise_ids[name]})
    with app.app_context():
        return [r["id"] for r in get_db().execute("SELECT id FROM plan_items ORDER BY position")]


def save(browser, payload):
    token = csrf(browser, "/client/")
    return browser.post("/client/api/sessions", json=payload, headers={"X-CSRFToken": token})


def all_sets(item_ids):
    sets = []
    for n in range(1, 4):
        sets.append({"plan_item_id": item_ids[0], "set_number": n, "reps_done": 10})
        sets.append({"plan_item_id": item_ids[1], "set_number": n, "seconds_done": 30})
    return sets


def test_client_sees_todays_workout(app, trainer_client, client_id, exercise_ids, client_browser):
    build_plan(app, trainer_client, client_id, exercise_ids)
    html = client_browser.get("/client/").get_data(as_text=True)
    assert "Start workout" in html and "Push-Up" in html
    assert client_browser.get(f"/client/workout/{TODAY}").status_code == 200


def test_rest_day_has_no_workout_page(client_browser):
    assert client_browser.get(f"/client/workout/{TODAY}").status_code == 404


def test_full_workout_gives_finish_bonus(app, trainer_client, client_id, exercise_ids, client_browser):
    ids = build_plan(app, trainer_client, client_id, exercise_ids)
    r = save(client_browser, {"day": TODAY, "duration_seconds": 900, "rating": 5, "sets": all_sets(ids)})
    data = r.get_json()
    assert r.status_code == 200 and data["completed"] is True
    assert data["xp"] == 6 * 10 + 50          # 6 sets + finish bonus, no streak yet
    assert {b["key"] for b in data["new_badges"]} >= {"first", "full"}


def test_server_ignores_fake_xp_and_foreign_items(app, trainer_client, client_id, exercise_ids, client_browser):
    ids = build_plan(app, trainer_client, client_id, exercise_ids)
    payload = {"day": TODAY, "xp": 999999, "sets": [
        {"plan_item_id": ids[0], "set_number": 1, "reps_done": 10},
        {"plan_item_id": ids[0], "set_number": 1, "reps_done": 10},     # duplicate -> ignored
        {"plan_item_id": ids[0], "set_number": 9, "reps_done": 10},     # set that doesn't exist -> ignored
        {"plan_item_id": 12345, "set_number": 1, "reps_done": 10},      # not their item -> ignored
    ]}
    data = save(client_browser, payload).get_json()
    assert data["xp"] == 10 and data["completed"] is False and data["sets_done"] == 1


def test_empty_workout_rejected(app, trainer_client, client_id, exercise_ids, client_browser):
    build_plan(app, trainer_client, client_id, exercise_ids)
    assert save(client_browser, {"day": TODAY, "sets": []}).status_code == 400


def test_trainer_sees_finished_sets(app, trainer_client, client_id, exercise_ids, client_browser):
    ids = build_plan(app, trainer_client, client_id, exercise_ids)
    save(client_browser, {"day": TODAY, "sets": all_sets(ids), "comment": "Loved it"})
    html = trainer_client.get(f"/trainer/clients/{client_id}").get_data(as_text=True)
    assert "Completed" in html and "Loved it" in html and "Set 3: 30s" in html


def test_client_cannot_post_without_token(app, trainer_client, client_id, exercise_ids, client_browser):
    ids = build_plan(app, trainer_client, client_id, exercise_ids)
    r = client_browser.post("/client/api/sessions", json={"day": TODAY, "sets": all_sets(ids)})
    assert r.status_code == 400
