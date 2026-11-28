import re
from datetime import date

from flask import (Blueprint, abort, flash, g, redirect, render_template,
                   request, url_for)
from werkzeug.security import generate_password_hash

from . import bodycalc, meals, services
from .auth import EMAIL_RE, validate_new_account
from .db import get_db
from .exercise_library import AREAS, area_of
from .security import role_required, to_float, to_int

bp = Blueprint("trainer", __name__, url_prefix="/trainer")




@bp.route("/")
@role_required("trainer")
def dashboard():
    db = get_db()
    clients = db.execute(
        "SELECT * FROM users WHERE trainer_id = ? AND role = 'client' ORDER BY name",
        (g.user["id"],)).fetchall()

    cards, completed, planned = [], 0, 0
    for c in clients:
        s = services.client_stats(c["id"])
        completed += s["week_completed"]
        planned += s["week_planned"]
        cards.append({"client": c, "stats": s})

    # Latest workouts from ALL my clients (the activity feed).
    feed = db.execute(
        """SELECT s.*, u.name AS client_name, u.id AS client_id FROM sessions s
           JOIN users u ON u.id = s.client_id
           WHERE u.trainer_id = ? ORDER BY s.created_at DESC, s.id DESC LIMIT 8""",
        (g.user["id"],)).fetchall()

    week_sessions = db.execute(
        """SELECT COUNT(*) FROM sessions s JOIN users u ON u.id = s.client_id
           WHERE u.trainer_id = ? AND s.workout_date >= date('now', 'weekday 0', '-6 days')""",
        (g.user["id"],)).fetchone()[0]

    summary = {
        "clients": len(clients),
        "week_sessions": week_sessions,
        "compliance": round(100 * completed / planned) if planned else 0,
        "no_plan": sum(1 for c in cards if not c["stats"]["planned_days"]),
    }
    return render_template("trainer/dashboard.html", cards=cards, feed=feed, summary=summary)


@bp.route("/clients")
@role_required("trainer")
def clients():
    q = request.args.get("q", "").strip()
    sql = "SELECT * FROM users WHERE trainer_id = ? AND role = 'client'"
    args = [g.user["id"]]
    if q:
        sql += " AND (name LIKE ? OR email LIKE ?)"
        args += [f"%{q}%", f"%{q}%"]
    rows = get_db().execute(sql + " ORDER BY name", args).fetchall()
    cards = [{"client": c, "stats": services.client_stats(c["id"])} for c in rows]
    return render_template("trainer/clients.html", cards=cards, q=q)


@bp.route("/clients/new", methods=("GET", "POST"))
@role_required("trainer")
def new_client():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        goal = request.form.get("goal", "").strip()[:140]
        errors = validate_new_account(name, email, password)
        db = get_db()
        if not errors and db.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
            errors.append("That email is already registered.")
        if not errors:
            cur = db.execute(
                "INSERT INTO users (role, name, email, password_hash, trainer_id, goal) "
                "VALUES ('client', ?, ?, ?, ?, ?)",
                (name, email, generate_password_hash(password), g.user["id"], goal))
            db.commit()
            flash(f"{name} added. Share their email and password so they can log in. Now build their plan!", "success")
            return redirect(url_for("trainer.plan_builder", client_id=cur.lastrowid))
        for e in errors:
            flash(e, "error")
    return render_template("trainer/new_client.html")


@bp.route("/clients/<int:client_id>")
@role_required("trainer")
def client_detail(client_id):
    client = services.get_client_for_trainer(g.user["id"], client_id)
    sessions = services.sessions_for(client_id)
    details = {s["id"]: services.session_detail(s["id"]) for s in sessions[:30]}
    measurements = services.measurements_for(client_id)
    chart = services.chart_data(client_id)
    return render_template(
        "trainer/client_detail.html",
        client=client,
        stats=services.client_stats(client_id),
        week=services.plan_by_day(client_id),
        sessions=sessions,
        details=details,
        measurements=measurements,
        latest=measurements[-1] if measurements else None,
        assessment=bodycalc.assess(measurements[-1]) if measurements else None,
        targets=bodycalc.target_rows(measurements),
        bc=bodycalc,
        meal_dates=meals.window(date.today()),
        meal_days=meals.days_for(client_id, date.today()),
        meal_fields_list=meals.MEALS,
        chart=chart,
        weight_change=services.change(chart["weight"]),
        waist_change=services.change(chart["waist"]),
        today=date.today(),
        day_names=services.DAY_NAMES,
    )


@bp.route("/clients/<int:client_id>/edit", methods=("POST",))
@role_required("trainer")
def edit_client(client_id):
    services.get_client_for_trainer(g.user["id"], client_id)
    name = request.form.get("name", "").strip()
    goal = request.form.get("goal", "").strip()[:140]
    new_password = request.form.get("password", "")
    if not name or len(name) > 80:
        flash("Please enter a name (max 80 characters).", "error")
        return redirect(url_for("trainer.client_detail", client_id=client_id))
    db = get_db()
    db.execute("UPDATE users SET name = ?, goal = ? WHERE id = ?", (name, goal, client_id))
    if new_password:
        if len(new_password) < 8:
            flash("New password must be at least 8 characters — password not changed.", "error")
        else:
            db.execute("UPDATE users SET password_hash = ? WHERE id = ?",
                       (generate_password_hash(new_password), client_id))
            flash("Password updated.", "success")
    db.commit()
    flash("Client details saved.", "success")
    return redirect(url_for("trainer.client_detail", client_id=client_id) + "#settings")


@bp.route("/clients/<int:client_id>/delete", methods=("POST",))
@role_required("trainer")
def delete_client(client_id):
    client = services.get_client_for_trainer(g.user["id"], client_id)
    db = get_db()
    db.execute("DELETE FROM users WHERE id = ?", (client_id,))   # CASCADE removes plan, sessions, measurements
    db.commit()
    flash(f"{client['name']} and all their data were deleted.", "info")
    return redirect(url_for("trainer.clients"))




def library_context(trainer_id):
    """Exercises + the choices for the filter boxes (body area, muscle, equipment, type)."""
    exercises = get_db().execute(
        "SELECT * FROM exercises WHERE created_by IS NULL OR created_by = ? "
        "ORDER BY created_by IS NULL, name",
        (trainer_id,)).fetchall()
    by_area = {}
    for e in exercises:
        for m in (e["muscles"] or e["muscle"]).split(","):
            by_area.setdefault(area_of(m), set()).add(m)
    return {
        "exercises": exercises,
        "areas": [a for a in AREAS if a in by_area],
        "muscles_by_area": {a: sorted(by_area[a]) for a in AREAS if a in by_area},
        "equipment": sorted({e["equipment"] for e in exercises}),
        "categories": sorted({e["category"] for e in exercises}),
    }


@bp.route("/clients/<int:client_id>/plan")
@role_required("trainer")
def plan_builder(client_id):
    client = services.get_client_for_trainer(g.user["id"], client_id)
    day = to_int(request.args.get("day"), default=0, lo=0, hi=6)
    week = services.plan_by_day(client_id)
    return render_template("trainer/plan_builder.html", client=client, day=day, week=week,
                           items=week[day], day_names=services.DAY_NAMES,
                           minutes=services.estimate_minutes(week[day]) if week[day] else 0,
                           **library_context(g.user["id"]))


def _back_to_day(client_id, day):
    return redirect(url_for("trainer.plan_builder", client_id=client_id, day=day))


def _own_item(client_id, item_id):
    item = get_db().execute("SELECT * FROM plan_items WHERE id = ? AND client_id = ?",
                            (item_id, client_id)).fetchone()
    if item is None:
        abort(404)
    return item


@bp.route("/clients/<int:client_id>/plan/add", methods=("POST",))
@role_required("trainer")
def plan_add(client_id):
    services.get_client_for_trainer(g.user["id"], client_id)
    day = to_int(request.form.get("day"), lo=0, hi=6)
    exercise_id = to_int(request.form.get("exercise_id"))
    db = get_db()
    ex = db.execute("SELECT * FROM exercises WHERE id = ? AND (created_by IS NULL OR created_by = ?)",
                    (exercise_id, g.user["id"])).fetchone()
    if day is None or ex is None:
        abort(400)
    pos = db.execute("SELECT COALESCE(MAX(position), -1) + 1 FROM plan_items WHERE client_id = ? AND day_of_week = ?",
                     (client_id, day)).fetchone()[0]
    # Sensible defaults: holds, stretches and cardio are timed, everything else uses reps.
    timed = (ex["category"] in ("stretching", "cardio")
             or any(w in ex["name"].lower() for w in ("plank", "hold", "superman")))
    db.execute(
        """INSERT INTO plan_items (client_id, exercise_id, day_of_week, position, sets, reps,
                                   duration_seconds, rest_seconds)
           VALUES (?, ?, ?, ?, 3, ?, ?, ?)""",
        (client_id, ex["id"], day, pos, None if timed else 10, 30 if timed else None, 60))
    db.commit()
    flash(f"{ex['name']} added to {services.DAY_NAMES[day]}. Adjust sets, reps and notes below.", "success")
    return _back_to_day(client_id, day)


@bp.route("/clients/<int:client_id>/plan/<int:item_id>/update", methods=("POST",))
@role_required("trainer")
def plan_update(client_id, item_id):
    services.get_client_for_trainer(g.user["id"], client_id)
    item = _own_item(client_id, item_id)
    f = request.form
    sets = to_int(f.get("sets"), lo=1, hi=20)
    reps = to_int(f.get("reps"), lo=1, hi=200)
    secs = to_int(f.get("duration_seconds"), lo=5, hi=3600)
    rest = to_int(f.get("rest_seconds"), lo=0, hi=600)
    weight = to_float(f.get("weight_kg"), lo=0, hi=500)
    notes = f.get("notes", "").strip()[:300]

    if sets is None or rest is None or (reps is None and secs is None):
        flash("Please give sets (1–20), rest (0–600 s) and either reps (1–200) or a time (5–3600 s).", "error")
    else:
        if secs is not None:          # timed exercise: reps not needed
            reps = None
        get_db().execute(
            """UPDATE plan_items SET sets=?, reps=?, duration_seconds=?, rest_seconds=?,
               weight_kg=?, notes=? WHERE id=?""",
            (sets, reps, secs, rest, weight, notes, item_id))
        get_db().commit()
        flash("Saved.", "success")
    return _back_to_day(client_id, item["day_of_week"])


@bp.route("/clients/<int:client_id>/plan/<int:item_id>/delete", methods=("POST",))
@role_required("trainer")
def plan_delete(client_id, item_id):
    services.get_client_for_trainer(g.user["id"], client_id)
    item = _own_item(client_id, item_id)
    get_db().execute("DELETE FROM plan_items WHERE id = ?", (item_id,))
    get_db().commit()
    flash("Exercise removed.", "info")
    return _back_to_day(client_id, item["day_of_week"])


@bp.route("/clients/<int:client_id>/plan/<int:item_id>/move/<direction>", methods=("POST",))
@role_required("trainer")
def plan_move(client_id, item_id, direction):
    """Swap an exercise with the one above/below it."""
    services.get_client_for_trainer(g.user["id"], client_id)
    item = _own_item(client_id, item_id)
    items = services.plan_items(client_id, item["day_of_week"])
    ids = [i["id"] for i in items]
    idx = ids.index(item_id)
    other = idx - 1 if direction == "up" else idx + 1
    if 0 <= other < len(ids):
        ids[idx], ids[other] = ids[other], ids[idx]
        db = get_db()
        for pos, pid in enumerate(ids):
            db.execute("UPDATE plan_items SET position = ? WHERE id = ?", (pos, pid))
        db.commit()
    return _back_to_day(client_id, item["day_of_week"])


@bp.route("/clients/<int:client_id>/plan/copy", methods=("POST",))
@role_required("trainer")
def plan_copy(client_id):
    """Copy one day's workout to another day (replaces what's there)."""
    services.get_client_for_trainer(g.user["id"], client_id)
    src = to_int(request.form.get("from_day"), lo=0, hi=6)
    dst = to_int(request.form.get("to_day"), lo=0, hi=6)
    if src is None or dst is None or src == dst:
        flash("Pick two different days.", "error")
        return _back_to_day(client_id, src or 0)
    db = get_db()
    db.execute("DELETE FROM plan_items WHERE client_id = ? AND day_of_week = ?", (client_id, dst))
    db.execute(
        """INSERT INTO plan_items (client_id, exercise_id, day_of_week, position, sets, reps,
                                   duration_seconds, rest_seconds, weight_kg, notes)
           SELECT client_id, exercise_id, ?, position, sets, reps, duration_seconds,
                  rest_seconds, weight_kg, notes
           FROM plan_items WHERE client_id = ? AND day_of_week = ?""",
        (dst, client_id, src))
    db.commit()
    flash(f"{services.DAY_NAMES[src]} copied to {services.DAY_NAMES[dst]}.", "success")
    return _back_to_day(client_id, dst)




MEASURE_FIELDS = {          # field: (min, max) — anything outside is ignored
    "weight_kg": (20, 400), "height_cm": (100, 250), "body_fat_pct": (2, 70),
    "muscle_kg": (5, 150), "water_pct": (20, 80), "minerals_kg": (0.5, 10),
    "waist_cm": (30, 250), "chest_cm": (40, 250), "hips_cm": (40, 250), "arm_cm": (10, 80),
}
TARGET_FIELDS = ["target_weight", "target_muscle", "target_fat", "target_water", "target_minerals"]


@bp.route("/clients/<int:client_id>/measurements", methods=("POST",))
@role_required("trainer")
def add_measurement(client_id):
    """Save a (monthly) body assessment: goal, targets, body numbers, calories."""
    services.get_client_for_trainer(g.user["id"], client_id)
    f = request.form
    back = redirect(url_for("trainer.client_detail", client_id=client_id) + "#progress")
    recorded_on = f.get("recorded_on") or date.today().isoformat()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", recorded_on):
        flash("Please choose a valid date.", "error")
        return back

    values = {k: to_float(f.get(k), lo=lo, hi=hi) for k, (lo, hi) in MEASURE_FIELDS.items()}
    if all(values[k] is None for k in MEASURE_FIELDS if k != "height_cm"):
        flash("Enter at least one measurement (check the numbers are realistic).", "error")
        return back

    pick = lambda name, allowed: f.get(name) if f.get(name) in allowed else None
    goal = pick("goal", bodycalc.GOALS)
    gender = pick("gender", ("male", "female"))
    activity = pick("activity", bodycalc.ACTIVITY) or "moderate"
    targets = {t: pick(t, bodycalc.DIRECTIONS) for t in TARGET_FIELDS}
    mode = "manual" if f.get("calorie_mode") == "manual" else "auto"
    manual_kcal = to_int(f.get("calories_manual"), lo=800, hi=6000)
    if mode == "manual" and manual_kcal is None:
        flash("Enter the daily calories (800–6000 kcal), or choose 'Calculate for me'.", "error")
        return back

    get_db().execute(
        f"""INSERT INTO measurements (client_id, recorded_on, goal, gender, age, activity,
               {", ".join(MEASURE_FIELDS)}, {", ".join(TARGET_FIELDS)},
               calorie_mode, calories_manual, notes)
            VALUES ({", ".join("?" * (6 + len(MEASURE_FIELDS) + len(TARGET_FIELDS) + 3))})""",
        (client_id, recorded_on, goal, gender, to_int(f.get("age"), lo=10, hi=100), activity,
         *values.values(), *targets.values(),
         mode, manual_kcal if mode == "manual" else None, f.get("notes", "").strip()[:200]))
    get_db().commit()
    flash("Assessment saved — BMI, calories, body age and charts are updated.", "success")
    return back


@bp.route("/clients/<int:client_id>/measurements/<int:mid>/delete", methods=("POST",))
@role_required("trainer")
def delete_measurement(client_id, mid):
    services.get_client_for_trainer(g.user["id"], client_id)
    get_db().execute("DELETE FROM measurements WHERE id = ? AND client_id = ?", (mid, client_id))
    get_db().commit()
    flash("Measurement deleted.", "info")
    return redirect(url_for("trainer.client_detail", client_id=client_id) + "#progress")




@bp.route("/library", methods=("GET", "POST"))
@role_required("trainer")
def library():
    db = get_db()
    if request.method == "POST":
        f = request.form
        name = f.get("name", "").strip()
        muscle = f.get("muscle", "").strip().lower()
        url_ok = lambda u: (not u) or u.startswith("https://")
        img1, img2 = f.get("image_start", "").strip(), f.get("image_end", "").strip()
        if not name or len(name) > 80 or not muscle:
            flash("Name and main muscle are required.", "error")
        elif not (url_ok(img1) and url_ok(img2)):
            flash("Image links must start with https://", "error")
        else:
            db.execute(
                """INSERT INTO exercises (name, category, equipment, muscle, muscles, area, areas,
                                          level, instructions, image_start, image_end, created_by)
                   VALUES (?, ?, ?, ?, ?, ?, ?, 'beginner', ?, ?, ?, ?)""",
                (name, f.get("category", "strength"),
                 f.get("equipment", "body only").strip().lower() or "body only",
                 muscle, muscle, area_of(muscle), area_of(muscle),
                 f.get("instructions", "").strip()[:600], img1 or None, img2 or img1 or None,
                 g.user["id"]))
            db.commit()
            flash(f"{name} added to your library.", "success")
            return redirect(url_for("trainer.library"))
    return render_template("trainer/library.html", **library_context(g.user["id"]))
