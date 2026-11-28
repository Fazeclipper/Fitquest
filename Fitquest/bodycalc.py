ACTIVITY = {
    "sedentary": (1.2, "Sedentary (little or no exercise)"),
    "light": (1.375, "Light (1–3 sessions a week)"),
    "moderate": (1.55, "Moderate (3–5 sessions a week)"),
    "active": (1.725, "Active (6–7 sessions a week)"),
    "very_active": (1.9, "Very active (hard training + physical job)"),
}
GOALS = {
    "lose_fat": ("Reduce fat", -0.20, 2.0),
    "build_muscle": ("Build muscle", 0.10, 1.8),
    "maintain": ("Maintain", 0.0, 1.6),
}
DIRECTIONS = {"reduce": "↓ Reduce", "increase": "↑ Increase", "maintain": "= Maintain"}
TARGETS = [  # (column, label, value column, unit)
    ("target_weight", "Weight", "weight_kg", "kg"),
    ("target_muscle", "Muscle mass", "muscle_kg", "kg"),
    ("target_fat", "Body fat", "body_fat_pct", "%"),
    ("target_water", "Body water", "water_pct", "%"),
    ("target_minerals", "Minerals", "minerals_kg", "kg"),
]


def bmi(weight_kg, height_cm):
    if not weight_kg or not height_cm:
        return None
    return round(weight_kg / (height_cm / 100) ** 2, 1)


def bmi_category(value):
    if value is None:
        return None
    if value < 18.5:
        return "Underweight"
    if value < 25:
        return "Healthy weight"
    if value < 30:
        return "Overweight"
    return "Obese"


def bmr(gender, weight_kg, height_cm, age):
    if not (gender and weight_kg and height_cm and age):
        return None
    base = 10 * weight_kg + 6.25 * height_cm - 5 * age + (5 if gender == "male" else -161)
    return int(base + 0.5)          # round half up (same as JavaScript's Math.round)


def calories(gender, weight_kg, height_cm, age, activity="moderate", goal="maintain"):
    """Return {'bmr', 'tdee', 'target'} or None if something is missing."""
    b = bmr(gender, weight_kg, height_cm, age)
    if b is None:
        return None
    tdee = b * ACTIVITY.get(activity, ACTIVITY["moderate"])[0]
    change = GOALS.get(goal or "maintain", GOALS["maintain"])[1]
    floor = 1500 if gender == "male" else 1200
    target = max(floor, tdee * (1 + change))
    return {"bmr": b, "tdee": int(tdee + 0.5), "target": int(target / 10 + 0.5) * 10}


def protein_g(weight_kg, goal):
    if not weight_kg:
        return None
    return round(weight_kg * GOALS.get(goal or "maintain", GOALS["maintain"])[2])


def healthy_fat_range(gender):
    return (10, 20) if gender == "male" else (18, 28)


def body_age(age, gender=None, weight_kg=None, height_cm=None, body_fat_pct=None,
             waist_cm=None, muscle_kg=None, activity=None):
    """Indicative fitness age + the reasons, e.g. (31, [("BMI 27.4", +2), ...])."""
    if not age:
        return None, []
    factors = []

    b = bmi(weight_kg, height_cm)
    if b is not None:
        if 18.5 <= b < 25:
            factors.append((f"BMI {b} is in the healthy range", -1))
        elif 25 <= b < 30 or b < 18.5:
            factors.append((f"BMI {b} is outside the healthy range", +2))
        else:
            factors.append((f"BMI {b} is in the obese range", +4))

    if body_fat_pct and gender:
        lo, hi = healthy_fat_range(gender)
        if lo <= body_fat_pct <= hi:
            factors.append((f"Body fat {body_fat_pct}% is in the healthy range", -2))
        elif body_fat_pct > hi + 5:
            factors.append((f"Body fat {body_fat_pct}% is well above {hi}%", +3))
        elif body_fat_pct > hi:
            factors.append((f"Body fat {body_fat_pct}% is above {hi}%", +1.5))

    if waist_cm and height_cm:
        whtr = waist_cm / height_cm
        if whtr < 0.5:
            factors.append((f"Waist-to-height ratio {whtr:.2f} (under 0.5)", -1))
        elif whtr < 0.6:
            factors.append((f"Waist-to-height ratio {whtr:.2f} (0.5–0.6)", +2))
        else:
            factors.append((f"Waist-to-height ratio {whtr:.2f} (0.6 or more)", +4))

    if muscle_kg and weight_kg and gender:
        pct = 100 * muscle_kg / weight_kg
        good, low = (40, 33) if gender == "male" else (33, 26)
        if pct >= good:
            factors.append((f"Muscle mass {pct:.0f}% of body weight is high", -2))
        elif pct < low:
            factors.append((f"Muscle mass {pct:.0f}% of body weight is low", +2))

    if activity in ("active", "very_active"):
        factors.append(("Very active lifestyle", -2))
    elif activity == "sedentary":
        factors.append(("Sedentary lifestyle", +2))

    total = sum(f[1] for f in factors)
    result = int(round(max(age - 15, min(age + 15, age + total))))
    return result, factors


def assess(m):
    """Everything calculated from one measurement row (a dict or sqlite Row)."""
    m = dict(m)
    b = bmi(m.get("weight_kg"), m.get("height_cm"))
    cal = calories(m.get("gender"), m.get("weight_kg"), m.get("height_cm"), m.get("age"),
                   m.get("activity") or "moderate", m.get("goal") or "maintain")
    manual = m.get("calorie_mode") == "manual" and m.get("calories_manual")
    age_est, factors = body_age(m.get("age"), m.get("gender"), m.get("weight_kg"), m.get("height_cm"),
                                m.get("body_fat_pct"), m.get("waist_cm"), m.get("muscle_kg"), m.get("activity"))
    return {
        "bmi": b,
        "bmi_category": bmi_category(b),
        "calc": cal,
        "calories": m["calories_manual"] if manual else (cal["target"] if cal else None),
        "calories_source": "Set by trainer" if manual else ("Calculated" if cal else None),
        "protein_g": protein_g(m.get("weight_kg"), m.get("goal")),
        "body_age": age_est,
        "body_age_factors": factors,
        "goal_label": GOALS[m["goal"]][0] if m.get("goal") in GOALS else None,
        "activity_label": ACTIVITY.get(m.get("activity") or "moderate", ACTIVITY["moderate"])[1],
    }


def target_rows(rows):
    """For each target metric: latest value, change since first, direction and 'on track'."""
    if not rows:
        return []
    latest, out = rows[-1], []
    for col, label, value_col, unit in TARGETS:
        values = [r[value_col] for r in rows if r[value_col] is not None]
        direction = latest[col]
        current = values[-1] if values else None
        change = round(values[-1] - values[0], 1) if len(values) > 1 else None
        recent = round(values[-1] - values[-2], 1) if len(values) > 1 else None
        on_track = None
        if direction and recent is not None:
            on_track = (recent < 0 if direction == "reduce" else recent > 0 if direction == "increase"
                        else abs(recent) <= max(0.5, 0.01 * abs(current or 0)))
        if direction or current is not None:
            out.append({"label": label, "unit": unit, "current": current, "change": change,
                        "direction": direction, "direction_label": DIRECTIONS.get(direction, "–"),
                        "on_track": on_track})
    return out
