# Web-Based Campus Maintenance Request and Tracking System

Final-year project, Department of Computer Science, Sikiru Adetona College of Education, Science and Technology (SACOETEC).

Students and staff report faults in classrooms, offices, toilets and laboratories. The Head of Department (HOD) responsible for the location reviews each request, sets its priority and assigns it to an in-house worker or a contractor. The worker records the work done, the requester confirms the fix, and the HOD closes the request. Every step is recorded with the date, time and user.

## Technologies

| Part | Technology |
|---|---|
| Language | Python 3.10 or later |
| Web framework | Flask 3 (Jinja2 templates) |
| Database | SQLite (built into Python) |
| Password security | Werkzeug password hashing (scrypt/PBKDF2) |
| Front end | HTML5 and CSS3, responsive for mobile phones (no external libraries) |
| Testing | pytest |

## How to run it

1. Install Python 3.10 or later from python.org (tick "Add Python to PATH" on Windows).
2. Open a terminal in this folder and install the requirements:
   ```
   pip install -r requirements.txt
   ```
3. Start the system:
   ```
   python run.py
   ```
4. Open **http://127.0.0.1:5000** in a browser.

The first time it runs, it creates `instance/cmrts.sqlite` with demonstration data. To start again from fresh demo data, delete the `instance` folder and run `python run.py` again. To create empty tables only, run `flask --app app init-db`.

## Demonstration accounts

All demo accounts use the password **Password123**.

| Role | Email | Notes |
|---|---|---|
| System Administrator | admin@sacoetec.test | Verifies accounts, manages settings |
| HOD, Computer Science | hod.cs@sacoetec.test | Sees Computer Science requests only |
| HOD, Physics | hod.physics@sacoetec.test | Sees Physics requests only |
| Maintenance (electrician) | electrician@sacoetec.test | In-house |
| Maintenance (plumber) | plumber@sacoetec.test | In-house |
| Contractor (carpentry) | carpenter@sacoetec.test | Lawal Furniture Works |
| Requester (student) | student@sacoetec.test | |
| Requester (staff) | staff@sacoetec.test | |
| Requester awaiting verification | new.student@sacoetec.test | Cannot log in until verified |

The demo requests cover every stage: one closed, one in progress, one resolved and waiting for confirmation, one returned for clarification, one prioritised and waiting for assignment, two new, one rejected as a duplicate, and one in the Physics department.

## Running the tests

```
python -m pytest -v
```

There are 32 automated tests covering user access, submission, review, priority, assignment, contractor work, confirmation, closure, the status history, access control and reports. `TEST_CASES.md` lists them as a table for Chapter Four.

## How the system matches Chapter One

| Chapter One | Where in the code |
|---|---|
| 1.6.1 Locations (classroom, office, toilet, laboratory) and fault categories (furniture, electrical, plumbing and water supply) | `schema.sql` (locations, categories), `seed.py`, Admin > Settings |
| 1.6.2 Four user roles; verified accounts; hashed passwords; role-based access | `auth.py` (`role_required`), `workflow.py` (`_require_hod`, `_require_assignee`, `_require_requester`, `can_view`) |
| 1.6.3 Seven-stage workflow with clarification, rejection, requester confirmation and the seven-day rule | `workflow.py` |
| 1.6.4 Four priority levels set by the HOD | `workflow.set_priority`, HOD request page |
| 1.6.5 Core functions, including dated status history and summary reports | `request_history` table, `reports.py` (filters and CSV export) |
| 1.6.6 Functional and access-control testing | `tests/test_system.py`, `TEST_CASES.md` |

## Project structure

```
cmrts/
├── run.py                 Starts the system
├── requirements.txt
├── app/
│   ├── __init__.py        Application set-up, CSRF protection, error pages
│   ├── schema.sql         Database tables
│   ├── db.py              Database connection
│   ├── workflow.py        Request stages and business rules
│   ├── auth.py            Registration, login, roles
│   ├── requests_view.py   Requester pages, request detail page, all actions
│   ├── hod.py             HOD request queue
│   ├── maintenance.py     Maintenance personnel job list
│   ├── admin.py           User accounts and settings
│   ├── reports.py         Summary reports and CSV export
│   ├── seed.py            Demonstration data
│   ├── static/style.css
│   └── templates/         HTML pages
├── tests/                 Automated tests
└── screenshots/           Screenshots of each page
```

## Security measures

- Passwords are stored only as salted hashes, never as plain text.
- New requester accounts stay inactive until the System Administrator verifies them. HOD, maintenance and administrator accounts can only be created by the administrator.
- Every page checks the user's role, and every action checks that the user is linked to the request (the HOD of that department, the assigned worker or the requester).
- Every form carries a security token to block cross-site request forgery.
- All database queries use parameters, which prevents SQL injection.

## Before deploying for real use

This is a prototype for demonstration and testing. Before live use, set a strong `SECRET_KEY` environment variable, run it behind a production server (for example Gunicorn with Nginx) over HTTPS, and replace the demo data with the College's real departments, locations and accounts.
