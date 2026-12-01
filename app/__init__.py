"""Web-Based Campus Maintenance Request and Tracking System (SACOETEC)."""
import os
import secrets

from flask import Flask, abort, request, session

from . import db


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", "change-this-secret-key-before-deployment"),
        DATABASE=os.path.join(app.instance_path, "cmrts.sqlite"),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        WTF_CSRF=True,
    )
    if test_config:
        app.config.update(test_config)
    os.makedirs(app.instance_path, exist_ok=True)

    app.teardown_appcontext(db.close_db)

    # ---- CSRF protection: every POST form must carry the session token
    @app.before_request
    def csrf_protect():
        if request.method == "POST" and app.config.get("WTF_CSRF", True):
            token = session.get("_csrf")
            if not token or token != request.form.get("_csrf"):
                abort(400, "Invalid or missing form token. Please go back and try again.")

    def csrf_token():
        if "_csrf" not in session:
            session["_csrf"] = secrets.token_hex(16)
        return session["_csrf"]

    app.jinja_env.globals["csrf_token"] = csrf_token

    from . import admin, auth, hod, maintenance, reports, requests_view
    app.register_blueprint(auth.bp)
    app.register_blueprint(requests_view.bp)
    app.register_blueprint(hod.bp)
    app.register_blueprint(maintenance.bp)
    app.register_blueprint(admin.bp)
    app.register_blueprint(reports.bp)

    from .workflow import PRIORITIES, STATUSES
    app.jinja_env.globals.update(PRIORITIES=PRIORITIES, STATUSES=STATUSES)

    from flask import render_template

    @app.errorhandler(403)
    def forbidden(e):
        return render_template("error.html", code=403, title="Access denied",
                               message="Your role does not allow you to open this page."), 403

    @app.errorhandler(404)
    def not_found(e):
        return render_template("error.html", code=404, title="Page not found",
                               message="The page or request you are looking for does not exist."), 404

    @app.template_filter("slug")
    def slug(value):
        return (value or "").lower().replace(" ", "-")

    @app.cli.command("init-db")
    def init_db_command():
        """Create empty tables."""
        db.init_db()
        print("Database initialised.")

    @app.cli.command("seed")
    def seed_command():
        """Create tables and load demonstration data."""
        from .seed import seed
        db.init_db()
        seed()
        print("Database initialised with demonstration data.")

    return app
