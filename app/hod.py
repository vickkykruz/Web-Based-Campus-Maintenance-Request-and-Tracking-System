"""Head of Department request queue."""
from flask import Blueprint, g, render_template, request

from . import workflow as wf
from .auth import role_required
from .db import get_db

bp = Blueprint("hod", __name__, url_prefix="/hod")

PRIORITY_ORDER = ("CASE r.priority WHEN 'Urgent' THEN 1 WHEN 'High' THEN 2 "
                  "WHEN 'Normal' THEN 3 WHEN 'Low' THEN 4 ELSE 0 END")


@bp.route("/")
@role_required("hod")
def queue():
    view = request.args.get("view", "open")
    sql = ("SELECT r.*, l.name AS location_name, c.name AS category_name, "
           "u.full_name AS requester_name, m.full_name AS assignee_name "
           "FROM requests r JOIN locations l ON l.id = r.location_id "
           "JOIN categories c ON c.id = r.category_id JOIN users u ON u.id = r.requester_id "
           "LEFT JOIN users m ON m.id = r.assigned_to WHERE l.department_id = ? ")
    params = [g.user["department_id"]]
    if view == "open":
        sql += f"AND r.status IN ({','.join('?' * len(wf.OPEN_STATUSES))}) "
        params += wf.OPEN_STATUSES
    elif view == "workers":
        sql += "AND r.status IN (?, ?) "
        params += [wf.ASSIGNED, wf.IN_PROGRESS]
    elif view in wf.STATUSES:
        sql += "AND r.status = ? "
        params.append(view)
    # New requests first, then by priority (Urgent first), then oldest first
    sql += f"ORDER BY {PRIORITY_ORDER}, r.created_at"
    rows = get_db().execute(sql, params).fetchall()
    dept = get_db().execute("SELECT name FROM departments WHERE id = ?",
                            (g.user["department_id"],)).fetchone()
    counts = {s: 0 for s in wf.STATUSES}
    for r in get_db().execute(
            "SELECT r.status, COUNT(*) n FROM requests r JOIN locations l ON l.id = r.location_id "
            "WHERE l.department_id = ? GROUP BY r.status", (g.user["department_id"],)):
        counts[r["status"]] = r["n"]
    return render_template("hod/queue.html", rows=rows, view=view, dept=dept["name"] if dept else "",
                           counts=counts, open_total=sum(counts[s] for s in wf.OPEN_STATUSES))
