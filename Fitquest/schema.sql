Every table below is one "thing" the app needs to remember.
-- Draw these as an ERD (Entity Relationship Diagram) for your report.
--
--   users ──< plan_items >── exercises
--     │  (a trainer has many clients: users.trainer_id points to another user)
--     ├──< sessions ──< session_sets
--     └──< measurements
--
-- PRIMARY KEY  = unique id for each row
-- FOREIGN KEY  = a link to a row in another table
-- ON DELETE CASCADE = if the parent row is deleted, delete these rows too

DROP TABLE IF EXISTS session_sets;
DROP TABLE IF EXISTS sessions;
DROP TABLE IF EXISTS measurements;
DROP TABLE IF EXISTS plan_items;
DROP TABLE IF EXISTS exercises;
DROP TABLE IF EXISTS users;

-- Trainers and clients are both "users". The role column tells them apart.
-- A client row stores which trainer it belongs to in trainer_id.
CREATE TABLE users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    role          TEXT    NOT NULL CHECK (role IN ('trainer', 'client')),
    name          TEXT    NOT NULL,
    email         TEXT    NOT NULL UNIQUE,
    password_hash TEXT    NOT NULL,          -- never store real passwords!
    trainer_id    INTEGER REFERENCES users(id) ON DELETE CASCADE,
    goal          TEXT,                      -- e.g. "Lose 5 kg", "First pull-up"
    created_at    TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- The exercise library. Images come from the public-domain Free Exercise DB.
-- Each exercise has two pictures (start + end position); the workout player
-- swaps between them to make a simple animation.
CREATE TABLE exercises (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    slug          TEXT    UNIQUE,            -- id in Free Exercise DB
    name          TEXT    NOT NULL,
    category      TEXT    NOT NULL,          -- strength, cardio, core, mobility
    equipment     TEXT    NOT NULL,
    muscle        TEXT    NOT NULL,          -- main muscle group
    level         TEXT    NOT NULL DEFAULT 'beginner',
    instructions  TEXT    NOT NULL DEFAULT '',
    image_start   TEXT,
    image_end     TEXT,
    created_by    INTEGER REFERENCES users(id) ON DELETE CASCADE  -- NULL = built-in
);

-- One row = one exercise the trainer put on one day of a client's week.
-- day_of_week: 0 = Monday ... 6 = Sunday (same as Python's weekday()).
-- Either reps OR duration_seconds is used (a plank is timed, a squat has reps).
CREATE TABLE plan_items (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id        INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    exercise_id      INTEGER NOT NULL REFERENCES exercises(id) ON DELETE CASCADE,
    day_of_week      INTEGER NOT NULL CHECK (day_of_week BETWEEN 0 AND 6),
    position         INTEGER NOT NULL DEFAULT 0,   -- order within the day
    sets             INTEGER NOT NULL DEFAULT 3 CHECK (sets BETWEEN 1 AND 20),
    reps             INTEGER CHECK (reps BETWEEN 1 AND 200),
    duration_seconds INTEGER CHECK (duration_seconds BETWEEN 5 AND 3600),
    rest_seconds     INTEGER NOT NULL DEFAULT 60 CHECK (rest_seconds BETWEEN 0 AND 600),
    weight_kg        REAL,
    notes            TEXT    NOT NULL DEFAULT ''
);

-- One row = one workout the client did (started with the "Start workout" button).
CREATE TABLE sessions (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id        INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    day_of_week      INTEGER NOT NULL,
    workout_date     TEXT    NOT NULL,       -- YYYY-MM-DD
    duration_seconds INTEGER NOT NULL DEFAULT 0,
    xp_earned        INTEGER NOT NULL DEFAULT 0,
    completed        INTEGER NOT NULL DEFAULT 0,   -- 1 = finished every set
    rating           INTEGER CHECK (rating BETWEEN 1 AND 5),  -- how it felt
    comment          TEXT    NOT NULL DEFAULT '',
    created_at       TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Every set the client ticked off during a session.
CREATE TABLE session_sets (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id   INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    exercise_id  INTEGER NOT NULL REFERENCES exercises(id) ON DELETE CASCADE,
    set_number   INTEGER NOT NULL,
    reps_done    INTEGER,
    seconds_done INTEGER,
    weight_kg    REAL
);

-- Body measurements the trainer records over time (used for the charts).
CREATE TABLE measurements (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    recorded_on   TEXT    NOT NULL,          -- YYYY-MM-DD
    weight_kg     REAL,
    body_fat_pct  REAL,
    waist_cm      REAL,
    chest_cm      REAL,
    arm_cm        REAL,
    hips_cm       REAL,
    notes         TEXT    NOT NULL DEFAULT ''
);
