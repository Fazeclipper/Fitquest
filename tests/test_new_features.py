"""Tests for the exercise library filters, body assessment, meal plan and 'All done'."""
from datetime import date, timedelta

from conftest import csrf, post
from Fitquest import bodycalc
from Fitquest.db import get_db

TODAY = date.today()


# ---------- Body assessment maths (pure functions) ----------

def test_bmi():
    assert bodycalc.bmi(80, 180) == 24.7
    assert bodycalc.bmi_category(24.7) == "Healthy weight"
    assert bodycalc.bmi_category(31) == "Obese"
    assert bodycalc.bmi(None, 180) is None


def test_mifflin_st_jeor_and_goal_adjustment():
    # man, 80 kg, 180 cm, 30 y: 800 + 1125 - 150 + 5 = 1780
    assert bodycalc.bmr("male", 80, 180, 30) == 1780
    assert bodycalc.bmr("female", 80, 180, 30) == 1614
    maintain = bodycalc.calories("male", 80, 180, 30, "moderate", "maintain")
    assert maintain["tdee"] == round(1780 * 1.55) and maintain["target"] == 2760
    cut = bodycalc.calories("male", 80, 180, 30, "moderate", "lose_fat")
    assert cut["target"] == 2210                     # 20 % below maintenance, rounded to 10
    assert bodycalc.calories("female", 45, 150, 70, "sedentary", "lose_fat")["target"] == 1200   # safety floor


def test_body_age_moves_with_health_markers():
    fit, _ = bodycalc.body_age(40, "male", 75, 180, 15, 80, 32, "active")
    unfit, why = bodycalc.body_age(40, "male", 110, 175, 35, 115, 30, "sedentary")
    assert fit < 40 < unfit
    assert any("BMI" in text for text, _ in why)
    assert bodycalc.body_age(None) == (None, [])


def test_target_tracking():
    rows = [{"weight_kg": 90, "muscle_kg": 35, "body_fat_pct": 30, "water_pct": None, "minerals_kg": None,
             "target_weight": "reduce", "target_muscle": "increase", "target_fat": "reduce",
             "target_water": None, "target_minerals": None},
            {"weight_kg": 87, "muscle_kg": 34, "body_fat_pct": 28, "water_pct": None, "minerals_kg": None,
             "target_weight": "reduce", "target_muscle": "increase", "target_fat": "reduce",
             "target_water": None, "target_minerals": None}]
    t = {r["label"]: r for r in bodycalc.target_rows(rows)}
    assert t["Weight"]["on_track"] is True and t["Weight"]["change"] == -3
    assert t["Muscle mass"]["on_track"] is False


# ---------- Assessment through the website ----------

def test_trainer_saves_assessment_and_client_sees_it(app, trainer_client, client_id, client_browser):
    post(trainer_client, f"/trainer/clients/{client_id}/measurements", {
        "goal": "lose_fat", "gender": "female", "age": "30", "height_cm": "165", "activity": "light",
        "weight_kg": "70", "body_fat_pct": "32", "muscle_kg": "24", "water_pct": "48", "minerals_kg": "2.6",
        "waist_cm": "82", "target_weight": "reduce", "target_fat": "reduce", "target_muscle": "increase",
        "calorie_mode": "auto"})
    with app.app_context():
        m = get_db().execute("SELECT * FROM measurements").fetchone()
    assert (m["goal"], m["gender"], m["target_fat"], m["water_pct"]) == ("lose_fat", "female", "reduce", 48)
    html = client_browser.get("/client/progress").get_data(as_text=True)
    assert "25.7" in html and "Reduce fat" in html and "Body age" in html     # BMI 70 / 1.65²


def test_manual_calories_need_a_number(app, trainer_client, client_id):
    r = post(trainer_client, f"/trainer/clients/{client_id}/measurements",
             {"weight_kg": "70", "calorie_mode": "manual", "calories_manual": ""}, follow_redirects=True)
    assert "Enter the daily calories" in r.get_data(as_text=True)
    post(trainer_client, f"/trainer/clients/{client_id}/measurements",
         {"weight_kg": "70", "calorie_mode": "manual", "calories_manual": "2100"})
    with app.app_context():
        assert get_db().execute("SELECT calories_manual FROM measurements").fetchone()[0] == 2100


# ---------- Exercise library ----------

def test_library_has_many_exercises_per_body_area(app):
    with app.app_context():
        db = get_db()
        for area in ("Arms", "Back", "Chest", "Core", "Glutes", "Legs", "Shoulders"):
            n = db.execute("SELECT COUNT(*) FROM exercises WHERE ',' || areas || ',' LIKE ?", (f"%,{area},%",)).fetchone()[0]
            assert n >= 50, area


def test_library_page_has_filter_data(trainer_client):
    html = trainer_client.get("/trainer/library").get_data(as_text=True)
    assert 'data-area="Glutes"' in html and 'id="lib-areas"' in html


# ---------- Meal plan ----------

def make_templates(app, trainer_client):
    post(trainer_client, "/trainer/meal-templates/starter", {"next": "/trainer/"})
    with app.app_context():
        return [r[0] for r in get_db().execute("SELECT id FROM meal_templates ORDER BY id")]


def test_fill_30_days_rotating_templates(app, trainer_client, client_id):
    ids = make_templates(app, trainer_client)
    r = post(trainer_client, f"/trainer/clients/{client_id}/meals/fill",
             {"start": TODAY.isoformat(), "apply_to": "all", "template_ids": ids[:2], "overwrite": "1"},
             follow_redirects=True)
    assert "Filled 30 days" in r.get_data(as_text=True)
    with app.app_context():
        rows = get_db().execute("SELECT label FROM meal_days ORDER BY day_date").fetchall()
    assert len(rows) == 30 and rows[0]["label"] != rows[1]["label"] and rows[0]["label"] == rows[2]["label"]


def test_fill_weekdays_only_and_keep_existing(app, trainer_client, client_id):
    ids = make_templates(app, trainer_client)
    post(trainer_client, f"/trainer/clients/{client_id}/meals/day",
         {"start": TODAY.isoformat(), "day_date": TODAY.isoformat(), "label": "Mine", "breakfast": "Eggs"})
    post(trainer_client, f"/trainer/clients/{client_id}/meals/fill",
         {"start": TODAY.isoformat(), "apply_to": "weekdays", "template_ids": [ids[0]]})   # overwrite off
    with app.app_context():
        rows = get_db().execute("SELECT day_date, label FROM meal_days").fetchall()
    weekdays = sum(1 for i in range(30) if (TODAY + timedelta(days=i)).weekday() < 5)
    assert len(rows) == weekdays + (1 if TODAY.weekday() >= 5 else 0)
    assert {r["day_date"]: r["label"] for r in rows}[TODAY.isoformat()] == "Mine"


def test_client_sees_todays_meals(app, trainer_client, client_id, client_browser):
    post(trainer_client, f"/trainer/clients/{client_id}/meals/day",
         {"start": TODAY.isoformat(), "day_date": TODAY.isoformat(), "lunch": "Chicken rice bowl", "kcal": "650"})
    assert "Chicken rice bowl" in client_browser.get("/client/").get_data(as_text=True)
    assert "Chicken rice bowl" in client_browser.get("/client/meals").get_data(as_text=True)


def test_meal_plan_is_private_to_the_trainer(app, client_id):
    from conftest import make_trainer
    other = make_trainer(app.test_client(), name="Other", email="o@example.com")
    assert other.get(f"/trainer/clients/{client_id}/meals").status_code == 404


# ---------- "All done" quick log ----------

def test_quick_log_is_marked_for_the_trainer(app, trainer_client, client_id, exercise_ids, client_browser):
    post(trainer_client, f"/trainer/clients/{client_id}/plan/add",
         {"day": TODAY.weekday(), "exercise_id": exercise_ids["Push-Up"]})
    with app.app_context():
        item = get_db().execute("SELECT id FROM plan_items").fetchone()[0]
    token = csrf(client_browser, "/client/")
    r = client_browser.post("/client/api/sessions", headers={"X-CSRFToken": token}, json={
        "day": TODAY.weekday(), "quick": True,
        "sets": [{"plan_item_id": item, "set_number": n, "reps_done": 10} for n in (1, 2, 3)]})
    assert r.get_json()["completed"] is True
    assert "Logged with “All done”" in trainer_client.get(f"/trainer/clients/{client_id}").get_data(as_text=True)
