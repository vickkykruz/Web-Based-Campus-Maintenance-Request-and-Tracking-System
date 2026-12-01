"""Functional and access-control test cases (see TEST_CASES.md for the table version).

Demo data (app/seed.py) used by these tests:
  request 2 = In Progress, assigned to electrician      request 3 = Resolved, not yet confirmed
  request 4 = Returned for Clarification                request 5 = Prioritised (Low), not assigned
  request 6 = Submitted                                 request 9 = Physics department
All Computer Science requests were submitted by student@ or staff@.
"""
from datetime import datetime, timedelta

from werkzeug.security import check_password_hash

from app.db import get_db
from conftest import login, request_row, user

HOD = "hod.cs@sacoetec.test"
HOD_PHYSICS = "hod.physics@sacoetec.test"
STUDENT = "student@sacoetec.test"
STAFF = "staff@sacoetec.test"
ELEC = "electrician@sacoetec.test"
PLUMBER = "plumber@sacoetec.test"
CONTRACTOR = "carpenter@sacoetec.test"
ADMIN = "admin@sacoetec.test"


def act(client, rid, name, **data):
    return client.post(f"/requests/{rid}/action/{name}", data=data, follow_redirects=True)


# ------------------------------------------------------------ User access
def test_tc01_registration_creates_inactive_requester_with_hashed_password(client, app):
    r = client.post("/register", data={"full_name": "Ade Bayo", "email": "ade@sacoetec.test",
                                       "id_number": "EDUC2302199", "requester_type": "student",
                                       "password": "secret123", "confirm": "secret123"})
    assert r.status_code == 302
    u = user(app, "ade@sacoetec.test")
    assert u["role"] == "requester" and u["is_active"] == 0
    assert u["password_hash"] != "secret123" and check_password_hash(u["password_hash"], "secret123")


def test_tc02_unverified_account_cannot_log_in(client):
    r = login(client, "new.student@sacoetec.test")
    assert b"waiting for verification" in r.data


def test_tc03_admin_verifies_account_then_user_can_log_in(client, app):
    pending = user(app, "new.student@sacoetec.test")
    login(client, ADMIN)
    client.post(f"/admin/users/{pending['id']}/verify")
    client.post("/logout")
    r = login(client, "new.student@sacoetec.test")
    assert r.status_code == 302 and r.headers["Location"].endswith("/")


def test_tc04_wrong_password_is_rejected(client):
    r = login(client, STUDENT, "wrongpass")
    assert b"Incorrect email or password" in r.data


def test_tc05_duplicate_email_registration_is_rejected(client):
    r = client.post("/register", data={"full_name": "Copy", "email": STUDENT, "id_number": "X1234",
                                       "requester_type": "student", "password": "secret123",
                                       "confirm": "secret123"}, follow_redirects=True)
    assert b"already exists" in r.data


# ------------------------------------------------------------ Request submission
def test_tc06_requester_submits_request_with_reference_and_history(client, app):
    login(client, STUDENT)
    r = client.post("/requests/new", data={"location_id": 1, "category_id": 1,
                                           "description": "The lecturer's table has a broken leg."})
    assert r.status_code == 302
    rid = int(r.headers["Location"].rstrip("/").split("/")[-1])
    row = request_row(app, rid)
    assert row["status"] == "Submitted" and row["ref_no"].startswith("MR-")
    with app.app_context():
        h = get_db().execute("SELECT * FROM request_history WHERE request_id = ?", (rid,)).fetchall()
    assert len(h) == 1 and h[0]["to_status"] == "Submitted"


def test_tc07_submission_requires_location_and_description(client):
    login(client, STUDENT)
    r = client.post("/requests/new", data={"location_id": "", "category_id": 1, "description": "short"},
                    follow_redirects=True)
    assert b"at least 10 characters" in r.data


# ------------------------------------------------------------ Review and priority
def test_tc08_hod_reviews_and_sets_priority(client, app):
    login(client, HOD)
    act(client, 6, "start_review")
    assert request_row(app, 6)["status"] == "Under Review"
    act(client, 6, "priority", priority="High")
    row = request_row(app, 6)
    assert row["status"] == "Prioritised" and row["priority"] == "High"


def test_tc09_invalid_priority_is_refused(client, app):
    login(client, HOD)
    act(client, 6, "start_review")
    r = act(client, 6, "priority", priority="Very urgent")
    assert b"valid priority" in r.data and request_row(app, 6)["status"] == "Under Review"


def test_tc10_return_for_clarification_and_resubmit(client, app):
    login(client, STUDENT)
    act(client, 4, "resubmit", description="The three lights at the back of Lecture Room 2 do not work.")
    row = request_row(app, 4)
    assert row["status"] == "Submitted" and "three lights" in row["description"]


def test_tc11_reject_requires_reason(client, app):
    login(client, HOD)
    r = act(client, 6, "reject", reason="")
    assert b"reason for rejection is required" in r.data and request_row(app, 6)["status"] == "Submitted"
    act(client, 6, "reject", reason="Duplicate of MR-2026-0008")
    assert request_row(app, 6)["status"] == "Rejected"


# ------------------------------------------------------------ Assignment and work
def test_tc12_hod_assigns_in_house_worker(client, app):
    login(client, HOD)
    act(client, 5, "assign", worker_id=user(app, PLUMBER)["id"])
    row = request_row(app, 5)
    assert row["status"] == "Assigned" and row["assigned_to"] == user(app, PLUMBER)["id"]


def test_tc13_cannot_assign_to_a_non_maintenance_user(client, app):
    login(client, HOD)
    r = act(client, 5, "assign", worker_id=user(app, STUDENT)["id"])
    assert b"active maintenance worker" in r.data and request_row(app, 5)["status"] == "Prioritised"


def test_tc14_contractor_must_record_worker_name(client, app):
    login(client, HOD)
    act(client, 5, "assign", worker_id=user(app, CONTRACTOR)["id"])
    client.post("/logout")
    login(client, CONTRACTOR)
    act(client, 5, "start_work")
    r = act(client, 5, "resolve", resolution_note="Refitted the hinges.", worker_name="")
    assert b"name of the worker" in r.data and request_row(app, 5)["status"] == "In Progress"
    act(client, 5, "resolve", resolution_note="Refitted the hinges.", worker_name="Musa Ibrahim")
    row = request_row(app, 5)
    assert row["status"] == "Resolved" and row["worker_name"] == "Musa Ibrahim"


def test_tc15_worker_adds_progress_note_and_resolves(client, app):
    login(client, ELEC)
    act(client, 2, "note", note="Replacement socket collected from store.")
    act(client, 2, "resolve", resolution_note="Fitted a new socket and covered the wiring.")
    assert request_row(app, 2)["status"] == "Resolved"


# ------------------------------------------------------------ Confirmation and closure
def test_tc16_requester_confirms_and_hod_closes(client, app):
    login(client, STUDENT)
    act(client, 3, "confirm_fixed")
    assert request_row(app, 3)["requester_confirmed"] == 1
    client.post("/logout")
    login(client, HOD)
    act(client, 3, "close")
    assert request_row(app, 3)["status"] == "Closed"


def test_tc17_requester_reports_not_fixed_returns_to_assigned(client, app):
    login(client, STUDENT)
    act(client, 3, "not_fixed", comment="The tap is still dripping.")
    row = request_row(app, 3)
    assert row["status"] == "Assigned" and row["resolved_at"] is None


def test_tc18_hod_cannot_close_without_confirmation_before_seven_days(client, app):
    login(client, HOD)
    r = act(client, 3, "close")
    assert b"not yet confirmed" in r.data and request_row(app, 3)["status"] == "Resolved"


def test_tc19_hod_can_close_without_confirmation_after_seven_days(client, app):
    resolved = datetime.strptime(request_row(app, 3)["resolved_at"], "%Y-%m-%d %H:%M:%S")
    app.config["NOW"] = lambda: resolved + timedelta(days=7, minutes=1)
    login(client, HOD)
    act(client, 3, "close")
    assert request_row(app, 3)["status"] == "Closed"


def test_tc20_every_stage_is_recorded_with_user_and_time(client, app):
    with app.app_context():
        h = get_db().execute("SELECT * FROM request_history WHERE request_id = 1 ORDER BY id").fetchall()
    stages = [x["to_status"] for x in h]
    for s in ["Submitted", "Under Review", "Prioritised", "Assigned", "In Progress", "Resolved", "Closed"]:
        assert s in stages
    assert all(x["user_id"] and x["created_at"] for x in h)


# ------------------------------------------------------------ Access control
def test_ac01_pages_require_login(client):
    r = client.get("/requests/1")
    assert r.status_code == 302 and "/login" in r.headers["Location"]


def test_ac02_requester_cannot_open_hod_admin_or_report_pages(client):
    login(client, STUDENT)
    for url in ["/hod/", "/admin/users", "/admin/settings", "/reports/", "/jobs/"]:
        assert client.get(url).status_code == 403, url


def test_ac03_requester_cannot_view_another_users_request(client):
    login(client, STAFF)
    assert client.get("/requests/3").status_code == 403   # submitted by the student


def test_ac04_requester_cannot_set_priority_assign_or_close(client, app):
    login(client, STUDENT)
    act(client, 6, "start_review")
    act(client, 3, "close")
    assert request_row(app, 6)["status"] == "Submitted"
    assert request_row(app, 3)["status"] == "Resolved"


def test_ac05_hod_cannot_see_or_act_on_another_department(client, app):
    login(client, HOD_PHYSICS)
    assert client.get("/requests/6").status_code == 403
    assert client.post("/requests/6/action/start_review").status_code == 403
    assert request_row(app, 6)["status"] == "Submitted"


def test_ac06_hod_queue_shows_own_department_only(client):
    login(client, HOD)
    r = client.get("/hod/?view=open")
    assert b"extractor fan" not in r.data and b"Two ceiling fans" in r.data


def test_ac07_maintenance_cannot_view_unassigned_job(client):
    login(client, PLUMBER)
    assert client.get("/requests/2").status_code == 403   # assigned to the electrician


def test_ac08_maintenance_cannot_close_own_job(client, app):
    login(client, ELEC)
    act(client, 2, "resolve", resolution_note="Done.")
    act(client, 2, "close")
    assert request_row(app, 2)["status"] == "Resolved"


def test_ac09_hod_cannot_resolve_a_job(client, app):
    login(client, HOD)
    act(client, 2, "resolve", resolution_note="Done.")
    assert request_row(app, 2)["status"] == "In Progress"


def test_ac10_form_without_security_token_is_refused():
    import os
    import tempfile

    from app import create_app
    fd, path = tempfile.mkstemp()
    app = create_app({"TESTING": True, "DATABASE": path})
    r = app.test_client().post("/login", data={"email": STUDENT, "password": "Password123"})
    os.close(fd)
    os.unlink(path)
    assert r.status_code == 400


# ------------------------------------------------------------ Reports
def test_rp01_hod_report_counts_own_department_only(client):
    login(client, HOD)
    r = client.get("/reports/")
    assert b"extractor fan" not in r.data and b"Physics Laboratory" not in r.data


def test_rp02_admin_report_filters_by_category_and_exports_csv(client):
    login(client, ADMIN)
    r = client.get("/reports/export.csv?category_id=2")
    assert r.status_code == 200 and r.mimetype == "text/csv"
    lines = r.data.decode().strip().splitlines()
    assert len(lines) > 1 and all("Electrical" in line for line in lines[1:])
