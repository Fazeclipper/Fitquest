from datetime import date, timedelta

from fitquest import gamification as game

MON = date(2026, 3, 2)          # a Monday
d = lambda n: MON + timedelta(days=n)


def test_session_xp():
    assert game.session_xp(6, True, 0) == 110          # 60 + 50 bonus
    assert game.session_xp(3, False, 2) == 40          # 30 + 10 streak
    assert game.session_xp(5, True, 50) == 150         # streak bonus capped at 50
    assert game.session_xp(0, False, 5) == 0


def test_levels():
    assert game.level_info(0)["level"] == 1
    assert game.level_info(99)["level"] == 1
    assert game.level_info(100)["level"] == 2
    assert game.level_info(299)["level"] == 2
    assert game.level_info(300)["level"] == 3          # 100 + 200
    info = game.level_info(150)
    assert (info["xp_into_level"], info["xp_for_next"], info["percent"]) == (50, 200, 25)


def test_streak_skips_rest_days():
    planned = {0, 2, 4}                                # Mon, Wed, Fri
    done = {d(0), d(2), d(4)}
    assert game.current_streak(planned, done, today=d(6)) == 3   # Sunday: weekend rest doesn't break it


def test_today_not_done_yet_does_not_break_streak():
    planned = {0, 2, 4}
    assert game.current_streak(planned, {d(0), d(2)}, today=d(4)) == 2


def test_missed_day_breaks_streak():
    planned = {0, 2, 4}
    assert game.current_streak(planned, {d(0), d(4)}, today=d(5)) == 1


def test_perfect_week():
    planned = {0, 2}
    assert game.perfect_week(planned, {d(0), d(2)}, today=d(10)) is True
    assert game.perfect_week(planned, {d(0)}, today=d(10)) is False
    assert game.perfect_week(planned, {d(0), d(2)}, today=d(3)) is False   # week not over yet


def test_badges():
    stats = {"sessions": 5, "full_sessions": 1, "best_streak": 3, "perfect_week": False, "total_reps": 120}
    earned = {b["key"] for b in game.badges_for(stats) if b["earned"]}
    assert earned == {"first", "full", "five", "streak3"}
