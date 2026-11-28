-- FitQuest database tables (STEP 2)
-- Lines starting with -- are comments and are ignored by the database.

DROP TABLE IF EXISTS meal_days;
DROP TABLE IF EXISTS meal_templates;
DROP TABLE IF EXISTS session_sets;
DROP TABLE IF EXISTS sessions;
DROP TABLE IF EXISTS measurements;
DROP TABLE IF EXISTS plan_items;
DROP TABLE IF EXISTS exercises;
DROP TABLE IF EXISTS users;

-- Schema version 2. The app rebuilds older databases automatically (see db.py).
PRAGMA user_version = 2;

-- Trainers and clients. A client's trainer_id points to their trainer.
CREATE TABLE users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    role          TEXT    NOT NULL CHECK (role IN ('trainer', 'client')),
    name          TEXT    NOT NULL,
    email         TEXT    NOT NULL UNIQUE,
    password_hash TEXT    NOT NULL,
    trainer_id    INTEGER REFERENCES users(id) ON DELETE CASCADE,
    goal          TEXT,
    created_at    TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- The exercise library (two images = start and end position).
-- muscle = main muscle, muscles = main + helper muscles (comma separated),
-- area = body area of the main muscle, areas = every body area it works.
CREATE TABLE exercises (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    slug          TEXT    UNIQUE,
    name          TEXT    NOT NULL,
    category      TEXT    NOT NULL,
    equipment     TEXT    NOT NULL,
    muscle        TEXT    NOT NULL,
    muscles       TEXT    NOT NULL DEFAULT '',
    area          TEXT    NOT NULL DEFAULT 'Full body',
    areas         TEXT    NOT NULL DEFAULT '',
    level         TEXT    NOT NULL DEFAULT 'beginner',
    instructions  TEXT    NOT NULL DEFAULT '',
    image_start   TEXT,
    image_end     TEXT,
    created_by    INTEGER REFERENCES users(id) ON DELETE CASCADE
);

-- One exercise on one day of a client's week (0 = Monday ... 6 = Sunday).
CREATE TABLE plan_items (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id        INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    exercise_id      INTEGER NOT NULL REFERENCES exercises(id) ON DELETE CASCADE,
    day_of_week      INTEGER NOT NULL CHECK (day_of_week BETWEEN 0 AND 6),
    position         INTEGER NOT NULL DEFAULT 0,
    sets             INTEGER NOT NULL DEFAULT 3 CHECK (sets BETWEEN 1 AND 20),
    reps             INTEGER CHECK (reps BETWEEN 1 AND 200),
    duration_seconds INTEGER CHECK (duration_seconds BETWEEN 5 AND 3600),
    rest_seconds     INTEGER NOT NULL DEFAULT 60 CHECK (rest_seconds BETWEEN 0 AND 600),
    weight_kg        REAL,
    notes            TEXT    NOT NULL DEFAULT ''
);

-- One finished (or partly finished) workout.
-- quick_logged = 1 when the client pressed "All done" instead of using the player.
CREATE TABLE sessions (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id        INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    day_of_week      INTEGER NOT NULL,
    workout_date     TEXT    NOT NULL,
    duration_seconds INTEGER NOT NULL DEFAULT 0,
    xp_earned        INTEGER NOT NULL DEFAULT 0,
    completed        INTEGER NOT NULL DEFAULT 0,
    quick_logged     INTEGER NOT NULL DEFAULT 0,
    rating           INTEGER CHECK (rating BETWEEN 1 AND 5),
    comment          TEXT    NOT NULL DEFAULT '',
    created_at       TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Every set the client ticked off in a workout.
CREATE TABLE session_sets (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id   INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    exercise_id  INTEGER NOT NULL REFERENCES exercises(id) ON DELETE CASCADE,
    set_number   INTEGER NOT NULL,
    reps_done    INTEGER,
    seconds_done INTEGER,
    weight_kg    REAL
);

-- Monthly body assessment (STEP 7).
-- target_* columns hold 'reduce', 'increase' or 'maintain'.
-- BMI, calories and body age are CALCULATED from these (see bodycalc.py).
CREATE TABLE measurements (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id       INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    recorded_on     TEXT    NOT NULL,
    goal            TEXT    CHECK (goal IN ('lose_fat', 'build_muscle', 'maintain')),
    gender          TEXT    CHECK (gender IN ('male', 'female')),
    age             INTEGER CHECK (age BETWEEN 10 AND 100),
    height_cm       REAL,
    activity        TEXT    NOT NULL DEFAULT 'moderate',
    weight_kg       REAL,
    body_fat_pct    REAL,
    muscle_kg       REAL,
    water_pct       REAL,
    minerals_kg     REAL,
    waist_cm        REAL,
    chest_cm        REAL,
    hips_cm         REAL,
    arm_cm          REAL,
    target_weight   TEXT,
    target_muscle   TEXT,
    target_fat      TEXT,
    target_water    TEXT,
    target_minerals TEXT,
    calorie_mode    TEXT    NOT NULL DEFAULT 'auto' CHECK (calorie_mode IN ('auto', 'manual')),
    calories_manual INTEGER CHECK (calories_manual BETWEEN 800 AND 6000),
    notes           TEXT    NOT NULL DEFAULT ''
);

-- Meal plan (STEP 13). A template is a reusable "day of eating";
-- meal_days holds what the client eats on each date.
CREATE TABLE meal_templates (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    trainer_id  INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name        TEXT    NOT NULL,
    breakfast   TEXT    NOT NULL DEFAULT '',
    snack_am    TEXT    NOT NULL DEFAULT '',
    lunch       TEXT    NOT NULL DEFAULT '',
    snack_pm    TEXT    NOT NULL DEFAULT '',
    dinner      TEXT    NOT NULL DEFAULT '',
    kcal        INTEGER,
    protein_g   INTEGER,
    notes       TEXT    NOT NULL DEFAULT ''
);

CREATE TABLE meal_days (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id   INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    day_date    TEXT    NOT NULL,
    label       TEXT    NOT NULL DEFAULT '',
    breakfast   TEXT    NOT NULL DEFAULT '',
    snack_am    TEXT    NOT NULL DEFAULT '',
    lunch       TEXT    NOT NULL DEFAULT '',
    snack_pm    TEXT    NOT NULL DEFAULT '',
    dinner      TEXT    NOT NULL DEFAULT '',
    kcal        INTEGER,
    protein_g   INTEGER,
    notes       TEXT    NOT NULL DEFAULT '',
    UNIQUE (client_id, day_date)
);

-- Indexes make common look-ups faster.
CREATE INDEX idx_users_trainer   ON users(trainer_id);
CREATE INDEX idx_plan_client_day ON plan_items(client_id, day_of_week);
CREATE INDEX idx_sessions_client ON sessions(client_id, workout_date);
CREATE INDEX idx_measure_client  ON measurements(client_id, recorded_on);
CREATE INDEX idx_meals_client    ON meal_days(client_id, day_date);
