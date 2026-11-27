from datetime import date, timedelta

XP_PER_SET = 10
FINISH_BONUS = 50
STREAK_BONUS_PER_DAY = 5
STREAK_BONUS_MAX = 50


def session_xp(sets_done, all_sets_done, streak):
    xp = sets_done * XP_PER_SET
    if all_sets_done and sets_done > 0:
        xp += FINISH_BONUS
    if sets_done > 0:
        xp += min(streak * STREAK_BONUS_PER_DAY, STREAK_BONUS_MAX)
    return xp


def xp_needed_for_next(level):
    """XP needed to go from `level` to `level + 1`."""
    return 100 * level


def level_info(total_xp):
    """Return a dict describing the level for a total amount of XP."""
    level, remaining = 1, max(0, int(total_xp))
    while remaining >= xp_needed_for_next(level):
        remaining -= xp_needed_for_next(level)
        level += 1
    need = xp_needed_for_next(level)
    return {
        "level": level,
        "xp_total": int(total_xp),
        "xp_into_level": remaining,
        "xp_for_next": need,
        "percent": round(100 * remaining / need),
        "title": level_title(level),
    }


def level_title(level):
    titles = [(1, "Rookie"), (3, "Mover"), (5, "Grinder"), (8, "Athlete"),
              (12, "Beast"), (17, "Legend")]
    name = titles[0][1]
    for min_level, t in titles:
        if level >= min_level:
            name = t
    return name


def current_streak(planned_days, workout_dates, today=None):
    """
    planned_days  : set of weekday numbers the client has exercises on (0=Mon)
    workout_dates : set of datetime.date the client trained on
    """
    today = today or date.today()
    if not planned_days:
        return 0
    streak, d = 0, today
    for _ in range(366):
        if d.weekday() in planned_days:
            if d in workout_dates:
                streak += 1
            elif d != today:          # a missed planned day (not today) ends the streak
                break
        d -= timedelta(days=1)
    return streak


def best_streak(planned_days, workout_dates):
    """Longest streak ever (used for the 7-day streak badge)."""
    if not planned_days or not workout_dates:
        return 0
    best = run = 0
    d, end = min(workout_dates), max(workout_dates)
    while d <= end:
        if d.weekday() in planned_days:
            if d in workout_dates:
                run += 1
                best = max(best, run)
            else:
                run = 0
        d += timedelta(days=1)
    return best


def perfect_week(planned_days, workout_dates, today=None):
    """True if, in any completed Mon–Sun week (or this week so far), every planned day was trained."""
    if not planned_days or not workout_dates:
        return False
    today = today or date.today()
    weeks = {d - timedelta(days=d.weekday()) for d in workout_dates}
    for monday in weeks:
        days_needed = {monday + timedelta(days=p) for p in planned_days}
        if monday + timedelta(days=6) >= today:      # this week isn't over yet
            continue
        if days_needed <= workout_dates:
            return True
    return False


# (key, icon, title, description, test)
BADGES = [
    ("first", "🌱", "First Step", "Finish your first workout",
     lambda s: s["sessions"] >= 1),
    ("full", "✅", "No Skips", "Complete every set in a workout",
     lambda s: s["full_sessions"] >= 1),
    ("five", "🔥", "On Fire", "5 workouts done",
     lambda s: s["sessions"] >= 5),
    ("ten", "💪", "Committed", "10 workouts done",
     lambda s: s["sessions"] >= 10),
    ("streak3", "⚡", "Hat-Trick", "3-day training streak",
     lambda s: s["best_streak"] >= 3),
    ("streak7", "🚀", "Unstoppable", "7-day training streak",
     lambda s: s["best_streak"] >= 7),
    ("perfect", "🏆", "Perfect Week", "Every planned day in a week",
     lambda s: s["perfect_week"]),
    ("reps500", "💯", "500 Club", "500 total reps",
     lambda s: s["total_reps"] >= 500),
]


def badges_for(stats):
    """Return every badge with an 'earned' flag."""
    return [
        {"key": k, "icon": i, "title": t, "desc": d, "earned": bool(test(stats))}
        for k, i, t, d, test in BADGES
    ]
