"""Summary reports by status, priority, fault category, location and date range.

HODs see their own department only; the System Administrator sees the whole College.
"""
import csv
import io

from flask import Blueprint, Response, g, render_template, request

from .auth import role_required
from .db import get_db

bp = Blueprint("reports", __name__, url_prefix="/reports")


def _filtered():
    a = request.args
    where, params = ["1 = 1"], []
    if g.user["role"] == "hod":
        where.append("l.department_id = ?")
        params.append(g.user["department_id"])
    elif a.get("department_id", type=int):
        where.append("l.department_id = ?")
        params.append(a.get("department_id", type=int))
    for field, col in (("status", "r.status"), ("priority", "r.priority")):
        if a.get(field):
            where.append(f"{col} = ?")
            params.append(a[field])
    for field, col in (("category_id", "r.category_id"), ("location_id", "r.location_id")):
        if a.get(field, type=int):
            where.append(f"{col} = ?")
            params.append(a.get(field, type=int))
    if a.get("date_from"):
        where.append("date(r.created_at) >= date(?)")
        params.append(a["date_from"])
    if a.get("date_to"):
        where.append("date(r.created_at) <= date(?)")
        params.append(a["date_to"])
    sql = ("SELECT r.ref_no, r.created_at, r.status, r.priority, r.description, r.resolved_at, "
           "r.closed_at, r.id, l.name AS location_name, l.loc_type, d.name AS department_name, "
           "c.name AS category_name, u.full_name AS requester_name, m.full_name AS assignee_name "
           "FROM requests r JOIN locations l ON l.id = r.location_id "
           "JOIN departments d ON d.id = l.department_id JOIN categories c ON c.id = r.category_id "
           "JOIN users u ON u.id = r.requester_id LEFT JOIN users m ON m.id = r.assigned_to "
           f"WHERE {' AND '.join(where)} ORDER BY r.created_at DESC")
    return get_db().execute(sql, params).fetchall()


def _count(rows, key):
    out = {}
    for r in rows:
        k = r[key] or "Not yet set"
        out[k] = out.get(k, 0) + 1
    return sorted(out.items(), key=lambda kv: (-kv[1], kv[0]))


@bp.route("/")
@role_required("hod", "admin")
def summary():
    rows = _filtered()
    db = get_db()
    loc_sql = ("SELECT l.id, l.name, d.name AS department FROM locations l "
               "JOIN departments d ON d.id = l.department_id ")
    if g.user["role"] == "hod":
        locations = db.execute(loc_sql + "WHERE l.department_id = ? ORDER BY l.name",
                               (g.user["department_id"],)).fetchall()
    else:
        locations = db.execute(loc_sql + "ORDER BY d.name, l.name").fetchall()
    return render_template(
        "reports/summary.html", rows=rows, args=request.args,
        by_status=_count(rows, "status"), by_priority=_count(rows, "priority"),
        by_category=_count(rows, "category_name"), by_location=_count(rows, "location_name"),
        categories=db.execute("SELECT * FROM categories ORDER BY name").fetchall(),
        departments=db.execute("SELECT * FROM departments ORDER BY name").fetchall(),
        locations=locations)


@bp.route("/export.csv")
@role_required("hod", "admin")
def export():
    rows = _filtered()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Reference", "Date submitted", "Department", "Location", "Location type", "Category",
                "Priority", "Status", "Requester", "Assigned to", "Resolved", "Closed", "Description"])
    for r in rows:
        w.writerow([r["ref_no"], r["created_at"], r["department_name"], r["location_name"], r["loc_type"],
                    r["category_name"], r["priority"] or "", r["status"], r["requester_name"],
                    r["assignee_name"] or "", r["resolved_at"] or "", r["closed_at"] or "", r["description"]])
    return Response(buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=maintenance_report.csv"})
