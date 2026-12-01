"""Requester pages, the shared request detail page and all workflow actions."""
from flask import (Blueprint, abort, flash, g, redirect, render_template,
                   request, url_for)

from . import workflow as wf
from .auth import login_required, role_required
from .db import get_db

bp = Blueprint("requests", __name__, url_prefix="/requests")


def _options():
    db = get_db()
    locations = db.execute(
        "SELECT l.id, l.name, l.loc_type, d.name AS department FROM locations l "
        "JOIN departments d ON d.id = l.department_id WHERE l.active = 1 "
        "ORDER BY d.name, l.loc_type, l.name").fetchall()
    categories = db.execute("SELECT * FROM categories WHERE active = 1 ORDER BY name").fetchall()
    return locations, categories


@bp.route("/")
@role_required("requester")
def my_requests():
    rows = get_db().execute(
        "SELECT r.*, l.name AS location_name, c.name AS category_name FROM requests r "
        "JOIN locations l ON l.id = r.location_id JOIN categories c ON c.id = r.category_id "
        "WHERE r.requester_id = ? ORDER BY r.id DESC", (g.user["id"],)).fetchall()
    awaiting = [r for r in rows if r["status"] in (wf.RESOLVED, wf.RETURNED) and not r["requester_confirmed"]]
    return render_template("requests/mine.html", rows=rows, awaiting=awaiting)


@bp.route("/new", methods=("GET", "POST"))
@role_required("requester")
def new():
    locations, categories = _options()
    if request.method == "POST":
        try:
            rid = wf.submit(g.user, request.form.get("location_id", type=int),
                            request.form.get("category_id", type=int),
                            request.form.get("description"))
        except wf.WorkflowError as e:
            flash(str(e), "error")
        else:
            ref = get_db().execute("SELECT ref_no FROM requests WHERE id = ?", (rid,)).fetchone()[0]
            flash(f"Request {ref} submitted. You can follow its progress here.", "success")
            return redirect(url_for("requests.detail", request_id=rid))
    return render_template("requests/new.html", locations=locations,
                           categories=categories, form=request.form)


@bp.route("/<int:request_id>")
@login_required
def detail(request_id):
    req = wf.get_request(request_id)
    if req is None:
        abort(404)
    if not wf.can_view(g.user, req):
        abort(403)
    workers = []
    if g.user["role"] == "hod":
        workers = get_db().execute(
            "SELECT id, full_name, is_contractor, company_name FROM users "
            "WHERE role = 'maintenance' AND is_active = 1 ORDER BY is_contractor, full_name").fetchall()
    return render_template("requests/detail.html", req=req, history=wf.get_history(request_id),
                           workers=workers, can_close=wf.can_close(req),
                           close_days=wf.AUTO_CLOSE_DAYS)


ACTIONS = {
    "start_review":  lambda u, r, f: wf.start_review(u, r),
    "return":        lambda u, r, f: wf.return_for_clarification(u, r, f.get("note")),
    "resubmit":      lambda u, r, f: wf.resubmit(u, r, f.get("description")),
    "reject":        lambda u, r, f: wf.reject(u, r, f.get("reason")),
    "priority":      lambda u, r, f: wf.set_priority(u, r, f.get("priority")),
    "assign":        lambda u, r, f: wf.assign(u, r, f.get("worker_id", type=int)),
    "start_work":    lambda u, r, f: wf.start_work(u, r),
    "note":          lambda u, r, f: wf.add_progress_note(u, r, f.get("note")),
    "resolve":       lambda u, r, f: wf.resolve(u, r, f.get("resolution_note"), f.get("worker_name")),
    "confirm_fixed": lambda u, r, f: wf.confirm(u, r, True, f.get("comment")),
    "not_fixed":     lambda u, r, f: wf.confirm(u, r, False, f.get("comment")),
    "close":         lambda u, r, f: wf.close(u, r),
}


@bp.route("/<int:request_id>/action/<name>", methods=("POST",))
@login_required
def action(request_id, name):
    req = wf.get_request(request_id)
    if req is None or name not in ACTIONS:
        abort(404)
    if not wf.can_view(g.user, req):
        abort(403)
    try:
        ACTIONS[name](g.user, req, request.form)
    except wf.WorkflowError as e:
        flash(str(e), "error")
    else:
        flash("Request updated.", "success")
    return redirect(url_for("requests.detail", request_id=request_id))
