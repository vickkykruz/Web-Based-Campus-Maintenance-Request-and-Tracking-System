"""Demonstration data: departments, locations, categories, users and sample requests.

All demo accounts use the password: Password123
These names and locations are examples for demonstration and testing only.
"""
from datetime import datetime, timedelta

from flask import current_app
from werkzeug.security import generate_password_hash

from . import workflow as wf
from .db import get_db

PASSWORD = "Password123"


def seed():
    db = get_db()
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    pw = generate_password_hash(PASSWORD)

    for name in ["Computer Science", "Physics", "Chemistry", "Mathematics", "Administration"]:
        db.execute("INSERT INTO departments (name) VALUES (?)", (name,))
    for name in ["Furniture", "Electrical", "Plumbing and Water Supply"]:
        db.execute("INSERT INTO categories (name) VALUES (?)", (name,))

    locations = [
        ("Computer Science Lecture Room 1", "Classroom", 1), ("Computer Science Lecture Room 2", "Classroom", 1),
        ("Computer Laboratory A", "Laboratory", 1), ("HOD Office, Computer Science", "Office", 1),
        ("Computer Science Block Toilets", "Toilet", 1),
        ("Physics Lecture Room", "Classroom", 2), ("Physics Laboratory", "Laboratory", 2),
        ("Chemistry Laboratory", "Laboratory", 3), ("Chemistry Block Toilets", "Toilet", 3),
        ("Mathematics Lecture Room", "Classroom", 4),
        ("Registry Office", "Office", 5), ("Bursary Office", "Office", 5),
    ]
    db.executemany("INSERT INTO locations (name, loc_type, department_id) VALUES (?, ?, ?)", locations)

    users = [
        # full_name, email, id_number, role, requester_type, dept, contractor, company
        ("System Administrator", "admin@sacoetec.test", "ADM001", "admin", None, None, 0, None),
        ("Dr A. Bello", "hod.cs@sacoetec.test", "STF1001", "hod", None, 1, 0, None),
        ("Dr F. Okafor", "hod.physics@sacoetec.test", "STF1002", "hod", None, 2, 0, None),
        ("Mr K. Adeyemi", "electrician@sacoetec.test", "STF2001", "maintenance", None, None, 0, None),
        ("Mr T. Ogunleye", "plumber@sacoetec.test", "STF2002", "maintenance", None, None, 0, None),
        ("Mr S. Lawal", "carpenter@sacoetec.test", "STF2003", "maintenance", None, None, 1, "Lawal Furniture Works"),
        ("Tolu Ajayi", "student@sacoetec.test", "EDUC2302101", "requester", "student", None, 0, None),
        ("Mrs B. Eze", "staff@sacoetec.test", "STF3001", "requester", "staff", None, 0, None),
    ]
    for u in users:
        db.execute(
            "INSERT INTO users (full_name, email, id_number, password_hash, role, requester_type, "
            "department_id, is_contractor, company_name, is_active, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)", (*u[:3], pw, *u[3:], ts))
    # One student waiting for verification
    db.execute("INSERT INTO users (full_name, email, id_number, password_hash, role, requester_type, "
               "is_active, created_at) VALUES ('Kemi Salami', 'new.student@sacoetec.test', 'EDUC2302150', ?, "
               "'requester', 'student', 0, ?)", (pw, ts))
    db.commit()

    def user(email):
        return db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()

    student, staff = user("student@sacoetec.test"), user("staff@sacoetec.test")
    hod = user("hod.cs@sacoetec.test")
    elec, plumber, carpenter = (user("electrician@sacoetec.test"), user("plumber@sacoetec.test"),
                                user("carpenter@sacoetec.test"))

    # Spread the sample requests over the past nine days
    start = datetime.now() - timedelta(days=9)
    clock = {"t": start}

    def tick(hours):
        clock["t"] += timedelta(hours=hours)

    current_app.config["NOW"] = lambda: clock["t"]
    try:
        def req(rid):
            return wf.get_request(rid)

        # 1. Closed: broken chairs, fixed by contractor and confirmed
        r1 = wf.submit(student, 1, 1, "Four chairs in the third row have broken backrests and cannot be used.")
        tick(3); wf.start_review(hod, req(r1)); tick(1); wf.set_priority(hod, req(r1), "Normal")
        tick(1); wf.assign(hod, req(r1), carpenter["id"]); tick(20); wf.start_work(carpenter, req(r1))
        tick(5); wf.resolve(carpenter, req(r1), "Replaced the backrests on four chairs.", "Musa Ibrahim")
        tick(6); wf.confirm(student, req(r1), True, "All four chairs are fine now.")
        tick(2); wf.close(hod, req(r1))

        # 2. In progress: urgent electrical fault
        tick(24)
        r2 = wf.submit(staff, 3, 2, "Exposed wires at the socket beside the instructor's desk in Computer Laboratory A.")
        tick(1); wf.start_review(hod, req(r2)); wf.set_priority(hod, req(r2), "Urgent")
        wf.assign(hod, req(r2), elec["id"]); tick(1); wf.start_work(elec, req(r2))
        tick(2); wf.add_progress_note(elec, req(r2), "Power to the socket isolated. Replacement socket requested from store.")

        # 3. Resolved, waiting for requester confirmation
        tick(30)
        r3 = wf.submit(student, 5, 3, "The tap in the second cubicle of the Computer Science toilets keeps running and will not close.")
        tick(2); wf.start_review(hod, req(r3)); wf.set_priority(hod, req(r3), "High")
        wf.assign(hod, req(r3), plumber["id"]); tick(4); wf.start_work(plumber, req(r3))
        tick(3); wf.resolve(plumber, req(r3), "Replaced the worn tap washer and tested the tap.")

        # 4. Returned for clarification
        tick(20)
        r4 = wf.submit(student, 2, 2, "Lights are not working in the lecture room.")
        tick(2); wf.start_review(hod, req(r4))
        wf.return_for_clarification(hod, req(r4), "Please say which lights (front, middle or back) and whether the switch was tried.")

        # 5. Prioritised, waiting to be assigned
        tick(18)
        r5 = wf.submit(staff, 4, 1, "The office cabinet door has come off its hinges.")
        tick(3); wf.start_review(hod, req(r5)); wf.set_priority(hod, req(r5), "Low")

        # 6. New, waiting for review
        tick(26)
        wf.submit(student, 1, 2, "Two ceiling fans in Lecture Room 1 do not come on when switched on.")
        tick(5)
        wf.submit(staff, 2, 3, "Water is leaking from the pipe under the sink at the back of Lecture Room 2.")

        # 7. Rejected duplicate
        tick(4)
        r8 = wf.submit(student, 1, 2, "Fans in Lecture Room 1 are not working.")
        tick(2); wf.reject(hod, req(r8), "Duplicate of an earlier request for the same fans.")

        # 8. A request in another department (Physics), not visible to the CS HOD
        tick(10)
        wf.submit(staff, 7, 2, "The extractor fan in the Physics Laboratory makes a loud grinding noise.")
    finally:
        current_app.config.pop("NOW", None)
