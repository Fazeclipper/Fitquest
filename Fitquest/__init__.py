import os

from flask import Flask, redirect, render_template, url_for, g

from .config import Config


def create_app(config_class=Config, test_overrides=None):
    app = Flask(__name__)
    app.config.from_object(config_class)
    if test_overrides:
        app.config.update(test_overrides)

    # On Render, requests reach Flask through Render's proxy. ProxyFix makes
    # Flask see the real https:// address instead of the internal http:// one.
    if app.config.get("ON_RENDER"):
        from werkzeug.middleware.proxy_fix import ProxyFix
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    # Make sure the folder for the database file exists.
    os.makedirs(os.path.dirname(os.path.abspath(app.config["DATABASE"])), exist_ok=True)

    # STEP 2 — database
    from . import db
    db.init_app(app)

    # STEP 3 — login / security
    from . import auth
    app.register_blueprint(auth.bp)

    # STEP 5 onwards — trainer pages
    from . import trainer
    app.register_blueprint(trainer.bp)

    # STEP 9 onwards — client pages
    from . import client
    app.register_blueprint(client.bp)

    # STEP 13 — meal plans (trainer + client pages)
    from . import meals
    app.register_blueprint(meals.bp)

    # Small helpers every template can use, e.g. {{ csrf_token() }}
    from .security import generate_csrf_token
    app.jinja_env.globals["csrf_token"] = generate_csrf_token
    from .bodycalc import bmi
    app.jinja_env.globals["bmi_of"] = lambda m: bmi(m["weight_kg"], m["height_cm"])

    @app.route("/")
    def index():
        """Send people to the right home page depending on who they are."""
        user = g.get("user")
        if user is None:
            return redirect(url_for("auth.login"))
        if user["role"] == "trainer":
            return redirect(url_for("trainer.dashboard"))
        return redirect(url_for("client.dashboard"))

    @app.errorhandler(403)
    def forbidden(_e):
        return render_template("errors/error.html", code=403,
                               message="You don't have access to that page."), 403

    @app.errorhandler(404)
    def not_found(_e):
        return render_template("errors/error.html", code=404,
                               message="We couldn't find that page."), 404

    return app
