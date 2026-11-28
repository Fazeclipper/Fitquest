import random
from datetime import date, timedelta

from werkzeug.security import generate_password_hash

PASSWORD = "Demo1234"
TRAINER_EMAIL = "coach@fitquest.demo"
CLIENT_EMAIL = "sam@fitquest.demo"

# day: [(exercise name, sets, reps, seconds, rest, weight, note)]
PLAN = {
    0: [("Bodyweight Squat", 3, 15, None, 60, None, "Sit back like into a chair, chest up."),
        ("Push-Up", 3, 10, None, 60, None, "Knees down for the last set if you need to."),
        ("Dumbbell Lunge", 3, 10, None, 60, 8, "10 each leg."),
        ("Plank", 3, None, 30, 45, None, "Squeeze glutes, don't let hips sag.")],
    2: [("Lat Pulldown", 3, 12, None, 75, 35, "Pull to upper chest, slow on the way up."),
        ("One-Arm Dumbbell Row", 3, 10, None, 60, 12, None),
        ("Dumbbell Shoulder Press", 3, 10, None, 75, 8, None),
        ("Dumbbell Biceps Curl", 2, 12, None, 45, 7, "No swinging!")],
    4: [("Glute Bridge", 3, 15, None, 45, None, "Pause 1 second at the top."),
        ("Romanian Deadlift", 3, 10, None, 90, 30, "Flat back, feel the hamstrings."),
        ("Mountain Climbers", 3, None, 30, 45, None, "Fast but controlled."),
        ("Crunch", 3, 15, None, 45, None, None)],
    5: [("Kettlebell Swing", 4, 15, None, 60, 12, "Snap the hips!"),
        ("Box Jump", 3, 8, None, 75, None, "Land softly."),
        ("Russian Twist", 3, 20, None, 45, None, None)],
}


def seed_demo(db):
    db.execute("DELETE FROM users WHERE email IN (?, ?)", (TRAINER_EMAIL, CLIENT_EMAIL))
    trainer_id = db.execute(
        "INSERT INTO users (role, name, email, password_hash) VALUES ('trainer', 'Alex Coach', ?, ?)",
        (TRAINER_EMAIL, generate_password_hash(PASSWORD))).lastrowid
    client_id = db.execute(
        """INSERT INTO users (role, name, email, password_hash, trainer_id, goal)
           VALUES ('client', 'Sam Rivera', ?, ?, ?, 'Lose 5 kg and run 5 km by summer')""",
        (CLIENT_EMAIL, generate_password_hash(PASSWORD), trainer_id)).lastrowid

    ex_ids = {r["name"]: r["id"] for r in db.execute("SELECT id, name FROM exercises")}
    items_by_day = {}
    for day, rows in PLAN.items():
        for pos, (name, sets, reps, secs, rest, kg, note) in enumerate(rows):
            if name not in ex_ids:
                continue
            item_id = db.execute(
                """INSERT INTO plan_items (client_id, exercise_id, day_of_week, position, sets, reps,
                       duration_seconds, rest_seconds, weight_kg, notes) VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (client_id, ex_ids[name], day, pos, sets, reps, secs, rest, kg, note or "")).lastrowid
            items_by_day.setdefault(day, []).append((ex_ids[name], sets, reps, secs, kg))

    rng = random.Random(42)
    today = date.today()

    # Five monthly body assessments (every 4 weeks), slowly improving.
    for w in range(4, -1, -1):
        d = today - timedelta(weeks=4 * w)
        k = 4 - w
        db.execute(
            """INSERT INTO measurements (client_id, recorded_on, goal, gender, age, height_cm, activity,
                   weight_kg, body_fat_pct, muscle_kg, water_pct, minerals_kg,
                   waist_cm, chest_cm, hips_cm, arm_cm,
                   target_weight, target_muscle, target_fat, target_water, target_minerals, calorie_mode)
               VALUES (?,?,'lose_fat','male',32,178,'moderate',?,?,?,?,?,?,?,?,?,
                       'reduce','increase','reduce','maintain','maintain','auto')""",
            (client_id, d.isoformat(),
             round(86 - 1.4 * k + rng.uniform(-0.3, 0.3), 1), round(27.5 - 1.1 * k, 1),
             round(34.0 + 0.4 * k, 1), round(52.0 + 0.6 * k, 1), round(3.40 + 0.03 * k, 2),
             round(96 - 1.6 * k, 1), round(104 - 0.4 * k, 1), round(106 - 1.1 * k, 1), round(33 + 0.3 * k, 1)))

    # Four weeks of workouts on planned days (skipping a couple), ending yesterday.
    start = today - timedelta(days=28)
    d, n, planned_count = start, 0, 0
    while d < today:
        is_planned = d.weekday() in items_by_day
        skip = is_planned and planned_count in (3, 9)      # client "missed" two days
        planned_count += is_planned
        if is_planned and not skip:
            items = items_by_day[d.weekday()]
            total = sum(i[1] for i in items)
            partial = n == 6
            sid = db.execute(
                """INSERT INTO sessions (client_id, day_of_week, workout_date, duration_seconds,
                       xp_earned, completed, rating, comment, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (client_id, d.weekday(), d.isoformat(), rng.randint(1500, 2700), 0, int(not partial),
                 rng.choice([3, 4, 4, 5]), "Felt strong today!" if n % 4 == 0 else "",
                 d.isoformat() + " 18:30:00")).lastrowid
            done = 0
            progress = 1 + (d - start).days / 60      # weights creep up over time
            for ex_id, sets, reps, secs, kg in items:
                for s in range(1, sets + 1):
                    if partial and done >= total // 2:
                        break
                    db.execute(
                        """INSERT INTO session_sets (session_id, exercise_id, set_number, reps_done,
                               seconds_done, weight_kg) VALUES (?,?,?,?,?,?)""",
                        (sid, ex_id, s, reps if reps else None, secs if secs else None,
                         round(kg * progress * 2) / 2 if kg else None))
                    done += 1
            xp = done * 10 + (50 if not partial else 0) + min(n, 10) * 5
            db.execute("UPDATE sessions SET xp_earned = ? WHERE id = ?", (xp, sid))
            n += 1
        d += timedelta(days=1)

    # Meal plan: the 3 starter templates, rotated across the next 30 days.
    from .meals import STARTER_TEMPLATES, _insert_template, save_day
    for t in STARTER_TEMPLATES:
        _insert_template(trainer_id, t)
    for i in range(30):
        t = STARTER_TEMPLATES[0] if (today + timedelta(days=i)).weekday() < 5 else STARTER_TEMPLATES[2]
        save_day(client_id, today + timedelta(days=i), dict(t, label=t["name"].split(" (")[0]))

    db.commit()
    return TRAINER_EMAIL, CLIENT_EMAIL, PASSWORD
