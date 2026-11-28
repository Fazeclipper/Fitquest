-- FitQuest database tables (STEP 2)
-- Lines starting with -- are comments and are ignored by the database.

DROP TABLE IF EXISTS session_sets;
DROP TABLE IF EXISTS sessions;
DROP TABLE IF EXISTS measurements;
DROP TABLE IF EXISTS plan_items;
DROP TABLE IF EXISTS exercises;
DROP TABLE IF EXISTS users;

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
CREATE TABLE exercises (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    slug          TEXT    UNIQUE,
    name          TEXT    NOT NULL,
    category      TEXT    NOT NULL,
    equipment     TEXT    NOT NULL,
    muscle        TEXT    NOT NULL,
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
CREATE TABLE sessions (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id        INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    day_of_week      INTEGER NOT NULL,
    workout_date     TEXT    NOT NULL,
    duration_seconds INTEGER NOT NULL DEFAULT 0,
    xp_earned        INTEGER NOT NULL DEFAULT 0,
    completed        INTEGER NOT NULL DEFAULT 0,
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

-- Body measurements over time (for the charts).
CREATE TABLE measurements (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    recorded_on   TEXT    NOT NULL,
    weight_kg     REAL,
    body_fat_pct  REAL,
    waist_cm      REAL,
    chest_cm      REAL,
    arm_cm        REAL,
    hips_cm       REAL,
    notes         TEXT    NOT NULL DEFAULT ''
);

-- Indexes make common look-ups faster.
CREATE INDEX idx_users_trainer   ON users(trainer_id);
CREATE INDEX idx_plan_client_day ON plan_items(client_id, day_of_week);
CREATE INDEX idx_sessions_client ON sessions(client_id, workout_date);
CREATE INDEX idx_measure_client  ON measurements(client_id, recorded_on);
