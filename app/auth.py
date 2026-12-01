"""Registration, login, logout and role-based access control."""
import functools
import re

from flask import (Blueprint, abort, flash, g, redirect, render_template,
                   request, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

from .db import get_db, now

bp = Blueprint("auth", __name__)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@bp.before_app_request
def load_user():
    uid = session.get("user_id")
    g.user = None
    if uid is not None:
        g.user = get_db().execute(
            "SELECT * FROM users WHERE id = ? AND is_active = 1", (uid,)).fetchone()
        if g.user is None:
            session.clear()


def login_required(view):
    @functools.wraps(view)
    def wrapped(**kwargs):
        if g.user is None:
            return redirect(url_for("auth.login"))
        return view(**kwargs)
    return wrapped


def role_required(*roles):
    def decorator(view):
        @functools.wraps(view)
        def wrapped(**kwargs):
            if g.user is None:
                return redirect(url_for("auth.login"))
            if g.user["role"] not in roles:
                abort(403)
            return view(**kwargs)
        return wrapped
    return decorator


@bp.route("/")
def index():
    if g.user is None:
        return redirect(url_for("auth.login"))
    return redirect(url_for({
        "requester": "requests.my_requests",
        "hod": "hod.queue",
        "maintenance": "maintenance.jobs",
        "admin": "admin.users",
    }[g.user["role"]]))


@bp.route("/register", methods=("GET", "POST"))
def register():
    form = request.form
    if request.method == "POST":
        full_name = form.get("full_name", "").strip()
        email = form.get("email", "").strip().lower()
        id_number = form.get("id_number", "").strip().upper()
        requester_type = form.get("requester_type")
        password = form.get("password", "")
        errors = []
        if len(full_name) < 3:
            errors.append("Please enter your full name.")
        if not EMAIL_RE.match(email):
            errors.append("Please enter a valid email address.")
        if requester_type not in ("student", "staff"):
            errors.append("Please say whether you are a student or a member of staff.")
        if len(id_number) < 4:
            errors.append("Please enter your matriculation or staff number.")
        if len(password) < 8:
            errors.append("Password must be at least 8 characters.")
        if password != form.get("confirm", ""):
            errors.append("The two passwords do not match.")
        db = get_db()
        if not errors and db.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
            errors.append("An account with this email address already exists.")
        if errors:
            for e in errors:
                flash(e, "error")
        else:
            db.execute(
                "INSERT INTO users (full_name, email, id_number, password_hash, role, requester_type, "
                "is_active, created_at) VALUES (?, ?, ?, ?, 'requester', ?, 0, ?)",
                (full_name, email, id_number, generate_password_hash(password), requester_type, now()))
            db.commit()
            flash("Registration received. You can log in once the System Administrator "
                  "has verified your account.", "success")
            return redirect(url_for("auth.login"))
    return render_template("auth/register.html", form=form)


@bp.route("/login", methods=("GET", "POST"))
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = get_db().execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if user is None or not check_password_hash(user["password_hash"], password):
            flash("Incorrect email or password.", "error")
        elif not user["is_active"]:
            flash("Your account is waiting for verification by the System Administrator.", "error")
        else:
            token = session.get("_csrf")
            session.clear()
            if token:
                session["_csrf"] = token
            session["user_id"] = user["id"]
            return redirect(url_for("auth.index"))
    return render_template("auth/login.html")


@bp.route("/logout", methods=("POST",))
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("auth.login"))


@bp.route("/account/password", methods=("GET", "POST"))
@login_required
def change_password():
    if request.method == "POST":
        current = request.form.get("current", "")
        new = request.form.get("new", "")
        if not check_password_hash(g.user["password_hash"], current):
            flash("Your current password is incorrect.", "error")
        elif len(new) < 8:
            flash("New password must be at least 8 characters.", "error")
        elif new != request.form.get("confirm", ""):
            flash("The two new passwords do not match.", "error")
        else:
            db = get_db()
            db.execute("UPDATE users SET password_hash = ? WHERE id = ?",
                       (generate_password_hash(new), g.user["id"]))
            db.commit()
            flash("Password changed.", "success")
            return redirect(url_for("auth.index"))
    return render_template("auth/password.html")
