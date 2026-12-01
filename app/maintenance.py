"""Maintenance personnel (in-house workers and contractors): assigned jobs."""
from flask import Blueprint, g, render_template

from .auth import role_required
from .db import get_db
from .hod import PRIORITY_ORDER

bp = Blueprint("maintenance", __name__, url_prefix="/jobs")


@bp.route("/")
@role_required("maintenance")
def jobs():
    rows = get_db().execute(
        "SELECT r.*, l.name AS location_name, d.name AS department_name, c.name AS category_name "
        "FROM requests r JOIN locations l ON l.id = r.location_id "
        "JOIN departments d ON d.id = l.department_id JOIN categories c ON c.id = r.category_id "
        f"WHERE r.assigned_to = ? ORDER BY r.status IN ('Resolved','Closed'), {PRIORITY_ORDER}, r.created_at",
        (g.user["id"],)).fetchall()
    active = [r for r in rows if r["status"] in ("Assigned", "In Progress")]
    done = [r for r in rows if r["status"] not in ("Assigned", "In Progress")]
    return render_template("maintenance/jobs.html", active=active, done=done)
