from datetime import date, datetime, timedelta

from flask import abort

from . import bodycalc
from . import gamification as game
from .db import get_db

DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def get_client_for_trainer(trainer_id, client_id):
    """Return the client row, or a 404 if it isn't THIS trainer's client.
    This check stops trainer A from looking at trainer B's clients by
    changing the number in the URL (an 'insecure direct object reference')."""
    client = get_db().execute(
        "SELECT * FROM users WHERE id = ? AND role = 'client' AND trainer_id = ?",
        (client_id, trainer_id),
    ).fetchone()
    if client is None:
        abort(404)
    return client


def plan_items(client_id, day=None):
    sql = """SELECT p.*, e.name, e.muscle, e.equipment, e.category, e.instructions,
                    e.image_start, e.image_end
             FROM plan_items p JOIN exercises e ON e.id = p.exercise_id
             WHERE p.client_id = ?"""
    args = [client_id]
    if day is not None:
        sql += " AND p.day_of_week = ?"
        args.append(day)
    sql += " ORDER BY p.day_of_week, p.position, p.id"
    return get_db().execute(sql, args).fetchall()


def plan_by_day(client_id):
    week = {d: [] for d in range(7)}
    for item in plan_items(client_id):
        week[item["day_of_week"]].append(item)
    return week


def estimate_minutes(items):
    """Rough workout length: ~3 seconds per rep (or the hold time) + rest between sets."""
    total = 0
    for it in items:
        work = it["duration_seconds"] or (it["reps"] or 10) * 3
        total += it["sets"] * work + max(it["sets"] - 1, 0) * it["rest_seconds"] + 30
    return max(1, round(total / 60))


def sessions_for(client_id, limit=None):
    sql = "SELECT * FROM sessions WHERE client_id = ? ORDER BY workout_date DESC, id DESC"
    if limit:
        sql += f" LIMIT {int(limit)}"
    return get_db().execute(sql, (client_id,)).fetchall()


def session_detail(session_id):
    """All sets for a session, grouped by exercise (for the trainer's activity view)."""
    rows = get_db().execute(
        """SELECT s.*, e.name, e.image_start FROM session_sets s
           JOIN exercises e ON e.id = s.exercise_id
           WHERE s.session_id = ? ORDER BY s.id""",
        (session_id,),
    ).fetchall()
    grouped = {}
    for r in rows:
        g = grouped.setdefault(r["exercise_id"], {"name": r["name"], "image": r["image_start"], "sets": []})
        g["sets"].append(r)
    return list(grouped.values())


def client_stats(client_id, today=None):
    """Everything needed for XP bars, streaks and badges in one dictionary."""
    today = today or date.today()
    db = get_db()
    planned = {r["day_of_week"] for r in db.execute(
        "SELECT DISTINCT day_of_week FROM plan_items WHERE client_id = ?", (client_id,))}
    sessions = db.execute(
        "SELECT workout_date, xp_earned, completed FROM sessions WHERE client_id = ?",
        (client_id,)).fetchall()
    dates = {datetime.strptime(s["workout_date"], "%Y-%m-%d").date() for s in sessions}
    reps = db.execute(
        """SELECT COALESCE(SUM(ss.reps_done), 0) FROM session_sets ss
           JOIN sessions s ON s.id = ss.session_id WHERE s.client_id = ?""",
        (client_id,)).fetchone()[0]

    monday = today - timedelta(days=today.weekday())
    week_done = {d.weekday() for d in dates if monday <= d <= today + timedelta(days=6 - today.weekday())}

    stats = {
        "sessions": len(sessions),
        "full_sessions": sum(1 for s in sessions if s["completed"]),
        "xp": sum(s["xp_earned"] for s in sessions),
        "streak": game.current_streak(planned, dates, today),
        "best_streak": game.best_streak(planned, dates),
        "perfect_week": game.perfect_week(planned, dates, today),
        "total_reps": reps,
        "planned_days": planned,
        "week_done": week_done,
        "week_planned": len(planned),
        "week_completed": len(week_done & planned),
        "last_workout": max(dates) if dates else None,
    }
    stats["level"] = game.level_info(stats["xp"])
    stats["badges"] = game.badges_for(stats)
    stats["badges_earned"] = sum(1 for b in stats["badges"] if b["earned"])
    return stats


def measurements_for(client_id):
    return get_db().execute(
        "SELECT * FROM measurements WHERE client_id = ? ORDER BY recorded_on, id",
        (client_id,)).fetchall()


def chart_data(client_id):
    """Data for Chart.js, sent to the page as JSON."""
    m = measurements_for(client_id)
    volume = get_db().execute(
        """SELECT s.workout_date AS d,
                  COALESCE(SUM(ss.reps_done * COALESCE(ss.weight_kg, 0)), 0) AS volume,
                  COALESCE(SUM(ss.reps_done), 0) AS reps,
                  COUNT(ss.id) AS sets
           FROM sessions s LEFT JOIN session_sets ss ON ss.session_id = s.id
           WHERE s.client_id = ? GROUP BY s.id ORDER BY s.workout_date, s.id""",
        (client_id,)).fetchall()
    return {
        "dates": [r["recorded_on"] for r in m],
        "weight": [r["weight_kg"] for r in m],
        "body_fat": [r["body_fat_pct"] for r in m],
        "waist": [r["waist_cm"] for r in m],
        "chest": [r["chest_cm"] for r in m],
        "arm": [r["arm_cm"] for r in m],
        "hips": [r["hips_cm"] for r in m],
        "muscle": [r["muscle_kg"] for r in m],
        "water": [r["water_pct"] for r in m],
        "minerals": [r["minerals_kg"] for r in m],
        "bmi": [bodycalc.bmi(r["weight_kg"], r["height_cm"]) for r in m],
        "session_dates": [r["d"] for r in volume],
        "session_volume": [round(r["volume"]) for r in volume],
        "session_reps": [r["reps"] for r in volume],
        "session_sets": [r["sets"] for r in volume],
    }


def change(values):
    """First vs last non-empty value, e.g. weight went from 82 to 78.5 -> -3.5"""
    vals = [v for v in values if v is not None]
    if len(vals) < 2:
        return None
    return round(vals[-1] - vals[0], 1)


def latest_measurement(client_id):
    rows = measurements_for(client_id)
    return rows[-1] if rows else None
