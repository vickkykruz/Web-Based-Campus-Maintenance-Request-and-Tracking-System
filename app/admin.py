"""System Administrator: accounts, departments, locations and fault categories."""
import sqlite3

from flask import Blueprint, flash, g, redirect, render_template, request, url_for
from werkzeug.security import generate_password_hash

from .auth import EMAIL_RE, role_required
from .db import get_db, now

bp = Blueprint("admin", __name__, url_prefix="/admin")

LOC_TYPES = ["Classroom", "Office", "Toilet", "Laboratory"]


@bp.route("/users")
@role_required("admin")
def users():
    db = get_db()
    pending = db.execute("SELECT * FROM users WHERE is_active = 0 AND role = 'requester' "
                         "ORDER BY created_at").fetchall()
    everyone = db.execute(
        "SELECT u.*, d.name AS department_name FROM users u LEFT JOIN departments d "
        "ON d.id = u.department_id ORDER BY u.role, u.full_name").fetchall()
    departments = db.execute("SELECT * FROM departments ORDER BY name").fetchall()
    return render_template("admin/users.html", pending=pending, everyone=everyone,
                           departments=departments, form={})


@bp.route("/users/<int:user_id>/<op>", methods=("POST",))
@role_required("admin")
def user_status(user_id, op):
    if user_id == g.user["id"]:
        flash("You cannot change your own account status.", "error")
        return redirect(url_for("admin.users"))
    value = {"verify": 1, "activate": 1, "deactivate": 0}.get(op)
    if value is None:
        flash("Unknown action.", "error")
    else:
        db = get_db()
        db.execute("UPDATE users SET is_active = ? WHERE id = ?", (value, user_id))
        db.commit()
        flash("Account verified." if op == "verify" else "Account updated.", "success")
    return redirect(url_for("admin.users"))


@bp.route("/users/staff", methods=("POST",))
@role_required("admin")
def create_staff():
    """HOD, maintenance and administrator accounts are created by the administrator only."""
    f = request.form
    full_name = f.get("full_name", "").strip()
    email = f.get("email", "").strip().lower()
    role = f.get("role")
    dept = f.get("department_id", type=int)
    is_contractor = 1 if f.get("is_contractor") else 0
    company = f.get("company_name", "").strip() or None
    password = f.get("password", "")
    errors = []
    if len(full_name) < 3:
        errors.append("Please enter the full name.")
    if not EMAIL_RE.match(email):
        errors.append("Please enter a valid email address.")
    if role not in ("hod", "maintenance", "admin"):
        errors.append("Please choose a role.")
    if role == "hod" and not dept:
        errors.append("An HOD account must be linked to a department.")
    if role == "maintenance" and is_contractor and not company:
        errors.append("Please enter the contractor's company name.")
    if len(password) < 8:
        errors.append("Temporary password must be at least 8 characters.")
    db = get_db()
    if not errors and db.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
        errors.append("An account with this email address already exists.")
    if errors:
        for e in errors:
            flash(e, "error")
    else:
        db.execute(
            "INSERT INTO users (full_name, email, id_number, password_hash, role, department_id, "
            "is_contractor, company_name, is_active, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?)",
            (full_name, email, f.get("id_number", "").strip().upper() or None,
             generate_password_hash(password), role, dept if role == "hod" else None,
             is_contractor if role == "maintenance" else 0,
             company if role == "maintenance" and is_contractor else None, now()))
        db.commit()
        flash(f"Account created for {full_name}. Ask them to change the temporary password "
              "after first login.", "success")
    return redirect(url_for("admin.users"))


@bp.route("/settings")
@role_required("admin")
def settings():
    db = get_db()
    return render_template(
        "admin/settings.html",
        departments=db.execute("SELECT * FROM departments ORDER BY name").fetchall(),
        locations=db.execute("SELECT l.*, d.name AS department FROM locations l JOIN departments d "
                             "ON d.id = l.department_id ORDER BY d.name, l.loc_type, l.name").fetchall(),
        categories=db.execute("SELECT * FROM categories ORDER BY name").fetchall(),
        loc_types=LOC_TYPES)


@bp.route("/settings/<kind>", methods=("POST",))
@role_required("admin")
def add_setting(kind):
    db = get_db()
    name = request.form.get("name", "").strip()
    if len(name) < 2:
        flash("Please enter a name.", "error")
        return redirect(url_for("admin.settings"))
    try:
        if kind == "department":
            db.execute("INSERT INTO departments (name) VALUES (?)", (name,))
        elif kind == "category":
            db.execute("INSERT INTO categories (name) VALUES (?)", (name,))
        elif kind == "location":
            loc_type = request.form.get("loc_type")
            dept = request.form.get("department_id", type=int)
            if loc_type not in LOC_TYPES or not dept:
                flash("Please choose a location type and department.", "error")
                return redirect(url_for("admin.settings"))
            db.execute("INSERT INTO locations (name, loc_type, department_id) VALUES (?, ?, ?)",
                       (name, loc_type, dept))
        else:
            flash("Unknown setting.", "error")
            return redirect(url_for("admin.settings"))
        db.commit()
        flash(f"{kind.capitalize()} added.", "success")
    except sqlite3.IntegrityError:
        flash("That name already exists.", "error")
    return redirect(url_for("admin.settings"))


@bp.route("/settings/<kind>/<int:item_id>/toggle", methods=("POST",))
@role_required("admin")
def toggle_setting(kind, item_id):
    table = {"location": "locations", "category": "categories"}.get(kind)
    if table:
        db = get_db()
        db.execute(f"UPDATE {table} SET active = 1 - active WHERE id = ?", (item_id,))
        db.commit()
        flash(f"{kind.capitalize()} updated.", "success")
    return redirect(url_for("admin.settings"))
