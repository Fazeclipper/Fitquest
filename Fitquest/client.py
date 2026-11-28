from datetime import date

from flask import Blueprint, abort, g, jsonify, render_template, request, url_for

from . import bodycalc
from . import gamification as game
from . import meals, services
from .db import get_db
from .security import role_required, to_float, to_int

bp = Blueprint("client", __name__, url_prefix="/client")




@bp.route("/")
@role_required("client")
def dashboard():
    me = g.user["id"]
    today = date.today()
    week = services.plan_by_day(me)
    todays = week[today.weekday()]
    stats = services.client_stats(me)
    trainer = get_db().execute("SELECT name FROM users WHERE id = ?", (g.user["trainer_id"],)).fetchone()
    return render_template(
        "client/dashboard.html",
        stats=stats, week=week, todays=todays, today=today,
        done_today=today.weekday() in stats["week_done"],
        minutes=services.estimate_minutes(todays) if todays else 0,
        recent=services.sessions_for(me, limit=5),
        trainer=trainer, day_names=services.DAY_NAMES,
        meal_today=meals.meal_day(me, today), meal_fields=meals.MEALS,
        kcal_target=meals.target_kcal(me),
    )


@bp.route("/plan")
@role_required("client")
def plan():
    me = g.user["id"]
    week = services.plan_by_day(me)
    return render_template(
        "client/plan.html", week=week, today=date.today(),
        stats=services.client_stats(me), day_names=services.DAY_NAMES,
        minutes={d: services.estimate_minutes(items) for d, items in week.items() if items},
    )


@bp.route("/progress")
@role_required("client")
def progress():
    me = g.user["id"]
    chart = services.chart_data(me)
    measurements = services.measurements_for(me)
    return render_template(
        "client/progress.html", chart=chart, stats=services.client_stats(me),
        measurements=measurements,
        latest=measurements[-1] if measurements else None,
        assessment=bodycalc.assess(measurements[-1]) if measurements else None,
        targets=bodycalc.target_rows(measurements),
        sessions=services.sessions_for(me), day_names=services.DAY_NAMES,
        weight_change=services.change(chart["weight"]),
        waist_change=services.change(chart["waist"]),
    )



@bp.route("/workout/<int:day>")
@role_required("client")
def workout(day):
    if not 0 <= day <= 6:
        abort(404)
    items = services.plan_items(g.user["id"], day)
    if not items:
        abort(404)
    stats = services.client_stats(g.user["id"])
    # Everything the JavaScript player needs, as plain data.
    payload = {
        "day": day,
        "dayName": services.DAY_NAMES[day],
        "saveUrl": url_for("client.save_session"),
        "homeUrl": url_for("client.dashboard"),
        "streak": stats["streak"],
        "level": stats["level"],
        "xpPerSet": game.XP_PER_SET,
        "finishBonus": game.FINISH_BONUS,
        "estimatedSeconds": services.estimate_minutes(items) * 60,
        "placeholder": url_for("static", filename="img/exercise-placeholder.svg"),
        "exercises": [
            {
                "planItemId": it["id"], "name": it["name"], "muscle": it["muscle"],
                "equipment": it["equipment"], "instructions": it["instructions"],
                "imageA": it["image_start"], "imageB": it["image_end"],
                "sets": it["sets"], "reps": it["reps"], "seconds": it["duration_seconds"],
                "rest": it["rest_seconds"], "weight": it["weight_kg"], "notes": it["notes"],
            }
            for it in items
        ],
    }
    return render_template("client/workout.html", payload=payload, items=items,
                           minutes=services.estimate_minutes(items), day_name=services.DAY_NAMES[day])


@bp.route("/api/sessions", methods=("POST",))
@role_required("client")
def save_session():
    """
    The player sends JSON like:
      {"day": 0, "duration_seconds": 1500, "rating": 4, "comment": "Tough!",
       "sets": [{"plan_item_id": 7, "set_number": 1, "reps_done": 12, "weight_kg": 20}, ...]}

    We NEVER trust the browser blindly: we check every plan_item_id really
    belongs to this client and this day, clamp the numbers, and work out the
    XP here on the server (otherwise someone could send "xp": 999999).
    """
    me = g.user["id"]
    data = request.get_json(silent=True) or {}
    day = to_int(data.get("day"), lo=0, hi=6)
    if day is None:
        return jsonify(error="Invalid day"), 400

    items = {it["id"]: it for it in services.plan_items(me, day)}
    if not items:
        return jsonify(error="No workout planned for that day"), 400

    clean_sets, seen = [], set()
    for s in (data.get("sets") or [])[:300]:
        item = items.get(to_int(s.get("plan_item_id")))
        set_no = to_int(s.get("set_number"), lo=1, hi=20)
        if item is None or set_no is None or set_no > item["sets"] or (item["id"], set_no) in seen:
            continue                                   # ignore anything that doesn't add up
        seen.add((item["id"], set_no))
        clean_sets.append({
            "exercise_id": item["exercise_id"], "set_number": set_no,
            "reps_done": to_int(s.get("reps_done"), lo=0, hi=500) if not item["duration_seconds"] else None,
            "seconds_done": to_int(s.get("seconds_done"), lo=0, hi=7200) if item["duration_seconds"] else None,
            "weight_kg": to_float(s.get("weight_kg"), lo=0, hi=500),
        })

    if not clean_sets:
        return jsonify(error="No sets were completed"), 400

    total_sets = sum(it["sets"] for it in items.values())
    all_done = len(clean_sets) >= total_sets
    before = services.client_stats(me)
    xp = game.session_xp(len(clean_sets), all_done, before["streak"])

    db = get_db()
    cur = db.execute(
        """INSERT INTO sessions (client_id, day_of_week, workout_date, duration_seconds, xp_earned,
                                 completed, quick_logged, rating, comment)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (me, day, date.today().isoformat(), to_int(data.get("duration_seconds"), 0, 0, 6 * 3600),
         xp, int(all_done), int(bool(data.get("quick"))), to_int(data.get("rating"), lo=1, hi=5),
         str(data.get("comment") or "")[:500]))
    db.executemany(
        """INSERT INTO session_sets (session_id, exercise_id, set_number, reps_done, seconds_done, weight_kg)
           VALUES (?, ?, ?, ?, ?, ?)""",
        [(cur.lastrowid, s["exercise_id"], s["set_number"], s["reps_done"], s["seconds_done"], s["weight_kg"])
         for s in clean_sets])
    db.commit()

    after = services.client_stats(me)
    old_badges = {b["key"] for b in before["badges"] if b["earned"]}
    new_badges = [b for b in after["badges"] if b["earned"] and b["key"] not in old_badges]
    return jsonify(
        ok=True, session_id=cur.lastrowid, xp=xp, completed=all_done,
        sets_done=len(clean_sets), total_sets=total_sets,
        level=after["level"], leveled_up=after["level"]["level"] > before["level"]["level"],
        streak=after["streak"], new_badges=new_badges,
    )
