from datetime import date, timedelta

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from . import bodycalc, services
from .db import get_db
from .security import role_required, to_int

bp = Blueprint("meals", __name__)

DAYS_SHOWN = 30
MEALS = [("breakfast", "Breakfast"), ("snack_am", "Morning snack"), ("lunch", "Lunch"),
         ("snack_pm", "Afternoon snack"), ("dinner", "Dinner")]
FIELDS = [m for m, _ in MEALS]

STARTER_TEMPLATES = [
    {"name": "Fat-loss day (~1,800 kcal)", "kcal": 1800, "protein_g": 140,
     "breakfast": "Greek yogurt (200 g) with berries and 30 g oats",
     "snack_am": "Apple + 15 g almonds",
     "lunch": "Grilled chicken breast (150 g), quinoa (100 g cooked), big salad with 1 tsp olive oil",
     "snack_pm": "2 boiled eggs or a protein shake",
     "dinner": "Baked salmon (150 g), roasted vegetables, sweet potato (150 g)"},
    {"name": "Muscle-gain day (~2,800 kcal)", "kcal": 2800, "protein_g": 170,
     "breakfast": "3 scrambled eggs, 2 slices wholegrain toast, half an avocado",
     "snack_am": "Overnight oats (80 g) with milk, banana and 1 tbsp peanut butter",
     "lunch": "Lean beef mince (180 g), rice (200 g cooked), mixed vegetables",
     "snack_pm": "Greek yogurt with granola and honey",
     "dinner": "Chicken thighs (200 g), pasta (100 g dry) with tomato sauce, side salad"},
    {"name": "Balanced day (~2,200 kcal)", "kcal": 2200, "protein_g": 140,
     "breakfast": "Porridge (60 g oats) with milk, berries and chia seeds",
     "snack_am": "Cottage cheese with pineapple",
     "lunch": "Tuna wholegrain wrap with salad and hummus",
     "snack_pm": "Handful of nuts + a piece of fruit",
     "dinner": "Turkey stir-fry with vegetables and brown rice (150 g cooked)"},
]


# ---------- helpers ----------

def parse_date(text, default=None):
    try:
        return date.fromisoformat(text)
    except (TypeError, ValueError):
        return default


def window(start):
    return [start + timedelta(days=i) for i in range(DAYS_SHOWN)]


def days_for(client_id, start):
    rows = get_db().execute(
        "SELECT * FROM meal_days WHERE client_id = ? AND day_date BETWEEN ? AND ?",
        (client_id, start.isoformat(), (start + timedelta(days=DAYS_SHOWN - 1)).isoformat())).fetchall()
    return {r["day_date"]: r for r in rows}


def meal_day(client_id, d):
    return get_db().execute("SELECT * FROM meal_days WHERE client_id = ? AND day_date = ?",
                            (client_id, d.isoformat())).fetchone()


def templates_for(trainer_id):
    return get_db().execute("SELECT * FROM meal_templates WHERE trainer_id = ? ORDER BY name",
                            (trainer_id,)).fetchall()


def save_day(client_id, d, values, overwrite=True):
    """Insert or replace one day. values = dict with meal fields, label, kcal, protein_g, notes."""
    db = get_db()
    if not overwrite and meal_day(client_id, d):
        return False
    db.execute(
        """INSERT INTO meal_days (client_id, day_date, label, breakfast, snack_am, lunch, snack_pm,
                                  dinner, kcal, protein_g, notes)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT (client_id, day_date) DO UPDATE SET
             label = excluded.label, breakfast = excluded.breakfast, snack_am = excluded.snack_am,
             lunch = excluded.lunch, snack_pm = excluded.snack_pm, dinner = excluded.dinner,
             kcal = excluded.kcal, protein_g = excluded.protein_g, notes = excluded.notes""",
        (client_id, d.isoformat(), values.get("label", ""),
         *[values.get(f, "") or "" for f in FIELDS],
         values.get("kcal"), values.get("protein_g"), values.get("notes", "") or ""))
    return True


def form_values(f):
    """Read meal fields from a form, trimmed and length-limited."""
    v = {k: f.get(k, "").strip()[:300] for k in FIELDS}
    v["notes"] = f.get("notes", "").strip()[:300]
    v["label"] = f.get("label", "").strip()[:60]
    v["kcal"] = to_int(f.get("kcal"), lo=0, hi=10000)
    v["protein_g"] = to_int(f.get("protein_g"), lo=0, hi=600)
    return v


def target_kcal(client_id):
    latest = services.latest_measurement(client_id)
    return bodycalc.assess(latest)["calories"] if latest else None


# ======================= Trainer =======================

@bp.route("/trainer/clients/<int:client_id>/meals")
@role_required("trainer")
def plan(client_id):
    client = services.get_client_for_trainer(g.user["id"], client_id)
    start = parse_date(request.args.get("start"), date.today())
    selected = parse_date(request.args.get("day"))
    days = days_for(client_id, start)
    return render_template(
        "trainer/meals.html", client=client, start=start, dates=window(start), days=days,
        selected=selected, selected_row=meal_day(client_id, selected) if selected else None,
        templates=templates_for(g.user["id"]), meals=MEALS, target=target_kcal(client_id),
        prev_start=start - timedelta(days=DAYS_SHOWN), next_start=start + timedelta(days=DAYS_SHOWN),
        today=date.today(), filled=len(days), days_shown=DAYS_SHOWN)


def _back(client_id, start, day=None):
    return redirect(url_for("meals.plan", client_id=client_id, start=start.isoformat(),
                            **({"day": day.isoformat()} if day else {})))


@bp.route("/trainer/clients/<int:client_id>/meals/day", methods=("POST",))
@role_required("trainer")
def save_one(client_id):
    services.get_client_for_trainer(g.user["id"], client_id)
    f = request.form
    start = parse_date(f.get("start"), date.today())
    d = parse_date(f.get("day_date"))
    if d is None:
        abort(400)
    values = form_values(f)
    save_day(client_id, d, values)
    msg = f"{d.strftime('%a %d %b')} saved."
    if f.get("also_template") and f.get("template_name", "").strip():
        _insert_template(g.user["id"], dict(values, name=f.get("template_name").strip()[:60]))
        msg += " Also saved as a template."
    if f.get("copy_next"):                       # "Save & copy to next day"
        save_day(client_id, d + timedelta(days=1), values)
        msg = f"Saved and copied to {(d + timedelta(days=1)).strftime('%a %d %b')}."
        d = d + timedelta(days=1)
    get_db().commit()
    flash(msg, "success")
    return _back(client_id, start, d)


@bp.route("/trainer/clients/<int:client_id>/meals/fill", methods=("POST",))
@role_required("trainer")
def fill(client_id):
    """Quick fill: apply templates (rotating) or a copied day to many days at once."""
    services.get_client_for_trainer(g.user["id"], client_id)
    f = request.form
    start = parse_date(f.get("start"), date.today())
    dates = window(start)

    target = f.get("apply_to", "selected")
    if target == "all":
        chosen = dates
    elif target == "weekdays":
        chosen = [d for d in dates if d.weekday() < 5]
    elif target == "weekends":
        chosen = [d for d in dates if d.weekday() >= 5]
    else:
        picked = {parse_date(x) for x in f.getlist("dates")}
        chosen = [d for d in dates if d in picked]
    if not chosen:
        flash("Tick some days in the calendar first (or choose All / Weekdays / Weekends).", "error")
        return _back(client_id, start)

    # Where the meals come from
    sources = []
    own = {t["id"]: t for t in templates_for(g.user["id"])}
    for tid in f.getlist("template_ids"):
        t = own.get(to_int(tid))
        if t:
            sources.append(dict(t, label=t["name"]))
    copy_from = parse_date(f.get("copy_from"))
    if not sources and copy_from:
        row = meal_day(client_id, copy_from)
        if row:
            sources.append(dict(row))
    if not sources:
        flash("Choose at least one template, or a day to copy from.", "error")
        return _back(client_id, start)

    overwrite = bool(f.get("overwrite"))
    done = sum(save_day(client_id, d, sources[i % len(sources)], overwrite) for i, d in enumerate(chosen))
    get_db().commit()
    how = f"rotating {len(sources)} templates" if len(sources) > 1 else "done"
    flash(f"Filled {done} day{'s' if done != 1 else ''} ({how})."
          + ("" if overwrite or done == len(chosen) else f" {len(chosen) - done} already-planned days were kept."),
          "success")
    return _back(client_id, start)


@bp.route("/trainer/clients/<int:client_id>/meals/clear", methods=("POST",))
@role_required("trainer")
def clear(client_id):
    services.get_client_for_trainer(g.user["id"], client_id)
    start = parse_date(request.form.get("start"), date.today())
    picked = [d.isoformat() for d in (parse_date(x) for x in request.form.getlist("dates")) if d]
    if not picked:
        flash("Tick the days you want to clear.", "error")
        return _back(client_id, start)
    get_db().executemany("DELETE FROM meal_days WHERE client_id = ? AND day_date = ?",
                         [(client_id, d) for d in picked])
    get_db().commit()
    flash(f"Cleared {len(picked)} day{'s' if len(picked) != 1 else ''}.", "info")
    return _back(client_id, start)


# ---------- Templates ----------

def _insert_template(trainer_id, v):
    get_db().execute(
        """INSERT INTO meal_templates (trainer_id, name, breakfast, snack_am, lunch, snack_pm, dinner,
                                       kcal, protein_g, notes) VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (trainer_id, v["name"], *[v.get(f, "") or "" for f in FIELDS], v.get("kcal"), v.get("protein_g"),
         v.get("notes", "") or ""))


def _back_from_template():
    nxt = request.form.get("next", "")
    return redirect(nxt if nxt.startswith("/") and not nxt.startswith("//") else url_for("trainer.dashboard"))


@bp.route("/trainer/meal-templates", methods=("POST",))
@role_required("trainer")
def save_template():
    f = request.form
    name = f.get("name", "").strip()[:60]
    if not name:
        flash("Give the template a name.", "error")
        return _back_from_template()
    v = dict(form_values(f), name=name)
    tid = to_int(f.get("template_id"))
    db = get_db()
    if tid:
        if not db.execute("SELECT 1 FROM meal_templates WHERE id = ? AND trainer_id = ?", (tid, g.user["id"])).fetchone():
            abort(404)
        db.execute(
            """UPDATE meal_templates SET name=?, breakfast=?, snack_am=?, lunch=?, snack_pm=?, dinner=?,
               kcal=?, protein_g=?, notes=? WHERE id=?""",
            (name, *[v[f_] for f_ in FIELDS], v["kcal"], v["protein_g"], v["notes"], tid))
        flash(f"Template “{name}” updated.", "success")
    else:
        _insert_template(g.user["id"], v)
        flash(f"Template “{name}” created.", "success")
    db.commit()
    return _back_from_template()


@bp.route("/trainer/meal-templates/<int:tid>/delete", methods=("POST",))
@role_required("trainer")
def delete_template(tid):
    get_db().execute("DELETE FROM meal_templates WHERE id = ? AND trainer_id = ?", (tid, g.user["id"]))
    get_db().commit()
    flash("Template deleted. Days already planned with it are kept.", "info")
    return _back_from_template()


@bp.route("/trainer/meal-templates/starter", methods=("POST",))
@role_required("trainer")
def starter_templates():
    for t in STARTER_TEMPLATES:
        _insert_template(g.user["id"], t)
    get_db().commit()
    flash("3 starter templates added. Edit them to match your style.", "success")
    return _back_from_template()


# ======================= Client =======================

@bp.route("/client/meals")
@role_required("client")
def client_meals():
    me = g.user["id"]
    today = date.today()
    start = parse_date(request.args.get("start"), today)
    selected = parse_date(request.args.get("day"), today)
    return render_template(
        "client/meals.html", start=start, dates=window(start), days=days_for(me, start),
        selected=selected, selected_row=meal_day(me, selected), meals=MEALS, today=today,
        target=target_kcal(me), prev_start=start - timedelta(days=DAYS_SHOWN),
        next_start=start + timedelta(days=DAYS_SHOWN))
