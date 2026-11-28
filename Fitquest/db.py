import os
import sqlite3

import click
from flask import current_app, g


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row          # rows act like dicts: row["name"]
        g.db.execute("PRAGMA foreign_keys = ON")  # SQLite needs this switched on
    return g.db


def close_db(_e=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """Create all tables (deleting old ones) and load the exercise library."""
    db = get_db()
    with current_app.open_resource("schema.sql") as f:
        db.executescript(f.read().decode("utf8"))
    from .exercise_library import seed_exercises
    seed_exercises(db)
    db.commit()


@click.command("init-db")
def init_db_command():
    init_db()
    click.echo("Database created and exercise library loaded.")


@click.command("seed-demo")
def seed_demo_command():
    from .demo_data import seed_demo
    trainer_email, client_email, password = seed_demo(get_db())
    click.echo(f"Demo trainer: {trainer_email}  password: {password}")
    click.echo(f"Demo client:  {client_email}  password: {password}")


def init_app(app):
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)
    app.cli.add_command(seed_demo_command)

    # Build the database automatically on the first run, and rebuild it if it
    # was made by an older version of the app (schema.sql sets user_version).
    with app.app_context():
        if not os.path.exists(app.config["DATABASE"]) or schema_version() < SCHEMA_VERSION:
            init_db()


SCHEMA_VERSION = 2


def schema_version():
    return get_db().execute("PRAGMA user_version").fetchone()[0]
