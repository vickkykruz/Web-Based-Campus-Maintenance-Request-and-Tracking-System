"""Request workflow rules (Chapter One, Section 1.6.3).

Every action checks:
  1. that the user holds the right role and is linked to the request
     (HOD of the location's department, assigned worker, or the requester), and
  2. that the request is in a stage where the action is allowed.

Every change is written to request_history with the date, time and user.
"""
from datetime import datetime, timedelta

from .db import get_db, now

# Stages
SUBMITTED = "Submitted"
UNDER_REVIEW = "Under Review"
RETURNED = "Returned for Clarification"
REJECTED = "Rejected"
PRIORITISED = "Prioritised"
ASSIGNED = "Assigned"
IN_PROGRESS = "In Progress"
RESOLVED = "Resolved"
CLOSED = "Closed"

STATUSES = [SUBMITTED, UNDER_REVIEW, RETURNED, PRIORITISED, ASSIGNED,
            IN_PROGRESS, RESOLVED, CLOSED, REJECTED]
OPEN_STATUSES = [SUBMITTED, UNDER_REVIEW, RETURNED, PRIORITISED, ASSIGNED, IN_PROGRESS, RESOLVED]
PRIORITIES = ["Urgent", "High", "Normal", "Low"]
AUTO_CLOSE_DAYS = 7


class WorkflowError(Exception):
    """Raised when an action is not permitted."""


# ---------------------------------------------------------------- helpers
def get_request(request_id):
    return get_db().execute(
        """SELECT r.*, l.name AS location_name, l.loc_type, l.department_id,
                  d.name AS department_name, c.name AS category_name,
                  u.full_name AS requester_name, u.email AS requester_email,
                  m.full_name AS assignee_name, m.is_contractor AS assignee_is_contractor,
                  m.company_name AS assignee_company
           FROM requests r
           JOIN locations l   ON l.id = r.location_id
           JOIN departments d ON d.id = l.department_id
           JOIN categories c  ON c.id = r.category_id
           JOIN users u       ON u.id = r.requester_id
           LEFT JOIN users m  ON m.id = r.assigned_to
           WHERE r.id = ?""", (request_id,)).fetchone()


def get_history(request_id):
    return get_db().execute(
        """SELECT h.*, u.full_name, u.role FROM request_history h
           JOIN users u ON u.id = h.user_id
           WHERE h.request_id = ? ORDER BY h.id""", (request_id,)).fetchall()


def can_view(user, req):
    if user["role"] == "admin":
        return True
    if user["role"] == "hod":
        return user["department_id"] == req["department_id"]
    if user["role"] == "maintenance":
        return req["assigned_to"] == user["id"]
    return req["requester_id"] == user["id"]


def _require_hod(user, req):
    if user["role"] != "hod" or user["department_id"] != req["department_id"]:
        raise WorkflowError("Only the HOD responsible for this location can do this.")


def _require_assignee(user, req):
    if user["role"] != "maintenance" or req["assigned_to"] != user["id"]:
        raise WorkflowError("Only the maintenance personnel assigned to this request can do this.")


def _require_requester(user, req):
    if req["requester_id"] != user["id"]:
        raise WorkflowError("Only the person who submitted this request can do this.")


def _require_status(req, *allowed):
    if req["status"] not in allowed:
        raise WorkflowError(f"This action is not allowed while the request is '{req['status']}'.")


def _log(request_id, from_status, to_status, user_id, note=None):
    get_db().execute(
        "INSERT INTO request_history (request_id, from_status, to_status, user_id, note, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?)", (request_id, from_status, to_status, user_id, note, now()))


def _move(req, to_status, user, note=None, **fields):
    fields["status"] = to_status
    fields["updated_at"] = now()
    cols = ", ".join(f"{k} = ?" for k in fields)
    db = get_db()
    db.execute(f"UPDATE requests SET {cols} WHERE id = ?", (*fields.values(), req["id"]))
    _log(req["id"], req["status"], to_status, user["id"], note)
    db.commit()


def _text(value, label, minimum=1):
    value = (value or "").strip()
    if len(value) < minimum:
        raise WorkflowError(f"{label} is required." if minimum == 1
                            else f"{label} must be at least {minimum} characters.")
    return value


# ---------------------------------------------------------------- actions
def submit(user, location_id, category_id, description):
    if user["role"] != "requester":
        raise WorkflowError("Only requesters can submit maintenance requests.")
    description = _text(description, "Description", 10)
    db = get_db()
    loc = db.execute("SELECT id FROM locations WHERE id = ? AND active = 1", (location_id,)).fetchone()
    cat = db.execute("SELECT id FROM categories WHERE id = ? AND active = 1", (category_id,)).fetchone()
    if not loc:
        raise WorkflowError("Please choose a valid location.")
    if not cat:
        raise WorkflowError("Please choose a valid fault category.")
    ts = now()
    cur = db.execute(
        "INSERT INTO requests (ref_no, requester_id, location_id, category_id, description, status, "
        "created_at, updated_at) VALUES ('TEMP', ?, ?, ?, ?, ?, ?, ?)",
        (user["id"], location_id, category_id, description, SUBMITTED, ts, ts))
    rid = cur.lastrowid
    ref = f"MR-{ts[:4]}-{rid:04d}"
    db.execute("UPDATE requests SET ref_no = ? WHERE id = ?", (ref, rid))
    _log(rid, None, SUBMITTED, user["id"], "Request submitted")
    db.commit()
    return rid


def start_review(user, req):
    _require_hod(user, req)
    _require_status(req, SUBMITTED)
    _move(req, UNDER_REVIEW, user, "Review started")


def return_for_clarification(user, req, note):
    _require_hod(user, req)
    _require_status(req, UNDER_REVIEW)
    note = _text(note, "A note explaining what is missing")
    _move(req, RETURNED, user, note, clarification_note=note)


def resubmit(user, req, description):
    _require_requester(user, req)
    _require_status(req, RETURNED)
    description = _text(description, "Description", 10)
    _move(req, SUBMITTED, user, "Request updated and resubmitted",
          description=description, clarification_note=None)


def reject(user, req, reason):
    _require_hod(user, req)
    _require_status(req, SUBMITTED, UNDER_REVIEW)
    reason = _text(reason, "A reason for rejection")
    _move(req, REJECTED, user, reason, rejection_reason=reason, closed_at=now())


def set_priority(user, req, priority):
    """Sets priority after review, or changes it while the job is still open."""
    _require_hod(user, req)
    if priority not in PRIORITIES:
        raise WorkflowError("Please choose a valid priority level.")
    _require_status(req, UNDER_REVIEW, PRIORITISED, ASSIGNED, IN_PROGRESS)
    if req["status"] == UNDER_REVIEW:
        _move(req, PRIORITISED, user, f"Priority set to {priority}", priority=priority)
    else:
        if req["priority"] == priority:
            return
        db = get_db()
        db.execute("UPDATE requests SET priority = ?, updated_at = ? WHERE id = ?",
                   (priority, now(), req["id"]))
        _log(req["id"], req["status"], req["status"], user["id"],
             f"Priority changed from {req['priority']} to {priority}")
        db.commit()


def assign(user, req, worker_id):
    _require_hod(user, req)
    _require_status(req, PRIORITISED, ASSIGNED)
    worker = get_db().execute(
        "SELECT * FROM users WHERE id = ? AND role = 'maintenance' AND is_active = 1",
        (worker_id,)).fetchone()
    if not worker:
        raise WorkflowError("Please choose an active maintenance worker or contractor.")
    who = worker["full_name"] + (f" (contractor, {worker['company_name']})" if worker["is_contractor"] else "")
    action = "Reassigned to " if req["status"] == ASSIGNED else "Assigned to "
    _move(req, ASSIGNED, user, action + who, assigned_to=worker["id"], requester_confirmed=0)


def start_work(user, req):
    _require_assignee(user, req)
    _require_status(req, ASSIGNED)
    _move(req, IN_PROGRESS, user, "Work started")


def add_progress_note(user, req, note):
    _require_assignee(user, req)
    _require_status(req, IN_PROGRESS)
    note = _text(note, "Progress note")
    db = get_db()
    db.execute("UPDATE requests SET updated_at = ? WHERE id = ?", (now(), req["id"]))
    _log(req["id"], IN_PROGRESS, IN_PROGRESS, user["id"], note)
    db.commit()


def resolve(user, req, resolution_note, worker_name=None):
    _require_assignee(user, req)
    _require_status(req, IN_PROGRESS)
    resolution_note = _text(resolution_note, "A description of the work done")
    worker_name = (worker_name or "").strip() or None
    if user["is_contractor"] and not worker_name:
        raise WorkflowError("Contractors must record the name of the worker who carried out the job.")
    note = "Work completed: " + resolution_note + (f" (carried out by {worker_name})" if worker_name else "")
    _move(req, RESOLVED, user, note, resolution_note=resolution_note,
          worker_name=worker_name, resolved_at=now(), requester_confirmed=0)


def confirm(user, req, fixed, comment=None):
    """Requester confirms the fix, or reports that the fault remains."""
    _require_requester(user, req)
    _require_status(req, RESOLVED)
    comment = (comment or "").strip()
    if fixed:
        db = get_db()
        db.execute("UPDATE requests SET requester_confirmed = 1, updated_at = ? WHERE id = ?",
                   (now(), req["id"]))
        _log(req["id"], RESOLVED, RESOLVED, user["id"],
             "Requester confirmed the fault is fixed" + (f": {comment}" if comment else ""))
        db.commit()
    else:
        comment = _text(comment, "Please describe what is still wrong")
        _move(req, ASSIGNED, user, "Requester reported the fault is not fixed: " + comment,
              resolution_note=None, resolved_at=None)


def can_close(req, at=None):
    if req["status"] != RESOLVED:
        return False
    if req["requester_confirmed"]:
        return True
    resolved = datetime.strptime(req["resolved_at"], "%Y-%m-%d %H:%M:%S")
    at = at or datetime.strptime(now(), "%Y-%m-%d %H:%M:%S")
    return at - resolved >= timedelta(days=AUTO_CLOSE_DAYS)


def close(user, req):
    _require_hod(user, req)
    _require_status(req, RESOLVED)
    if not can_close(req):
        raise WorkflowError(
            f"The requester has not yet confirmed the fix. You can close it without confirmation "
            f"{AUTO_CLOSE_DAYS} days after it was resolved, once you have checked the work.")
    note = ("Closed after requester confirmation" if req["requester_confirmed"]
            else f"Closed by HOD after checking the work (no requester response within {AUTO_CLOSE_DAYS} days)")
    _move(req, CLOSED, user, note, closed_at=now())
