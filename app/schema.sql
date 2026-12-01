-- Campus Maintenance Request and Tracking System (CMRTS)
-- SQLite schema

PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS request_history;
DROP TABLE IF EXISTS requests;
DROP TABLE IF EXISTS locations;
DROP TABLE IF EXISTS users;
DROP TABLE IF EXISTS categories;
DROP TABLE IF EXISTS departments;

CREATE TABLE departments (
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE categories (
    id     INTEGER PRIMARY KEY AUTOINCREMENT,
    name   TEXT NOT NULL UNIQUE,
    active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE users (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name      TEXT NOT NULL,
    email          TEXT NOT NULL UNIQUE,
    id_number      TEXT,                       -- matriculation or staff number
    password_hash  TEXT NOT NULL,
    role           TEXT NOT NULL CHECK (role IN ('requester', 'hod', 'maintenance', 'admin')),
    requester_type TEXT CHECK (requester_type IN ('student', 'staff')),
    department_id  INTEGER REFERENCES departments(id),   -- required for HODs
    is_contractor  INTEGER NOT NULL DEFAULT 0,           -- maintenance personnel only
    company_name   TEXT,                                 -- contractor's company
    is_active      INTEGER NOT NULL DEFAULT 0,           -- set to 1 when verified
    created_at     TEXT NOT NULL
);

CREATE TABLE locations (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL,
    loc_type      TEXT NOT NULL CHECK (loc_type IN ('Classroom', 'Office', 'Toilet', 'Laboratory')),
    department_id INTEGER NOT NULL REFERENCES departments(id),
    active        INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE requests (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    ref_no              TEXT NOT NULL UNIQUE,
    requester_id        INTEGER NOT NULL REFERENCES users(id),
    location_id         INTEGER NOT NULL REFERENCES locations(id),
    category_id         INTEGER NOT NULL REFERENCES categories(id),
    description         TEXT NOT NULL,
    status              TEXT NOT NULL,
    priority            TEXT CHECK (priority IN ('Urgent', 'High', 'Normal', 'Low')),
    assigned_to         INTEGER REFERENCES users(id),
    clarification_note  TEXT,
    rejection_reason    TEXT,
    resolution_note     TEXT,
    worker_name         TEXT,       -- contractor's worker who did the job
    requester_confirmed INTEGER NOT NULL DEFAULT 0,
    created_at          TEXT NOT NULL,
    updated_at          TEXT NOT NULL,
    resolved_at         TEXT,
    closed_at           TEXT
);

CREATE TABLE request_history (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id  INTEGER NOT NULL REFERENCES requests(id),
    from_status TEXT,
    to_status   TEXT NOT NULL,
    user_id     INTEGER NOT NULL REFERENCES users(id),
    note        TEXT,
    created_at  TEXT NOT NULL
);

CREATE INDEX idx_requests_status   ON requests(status);
CREATE INDEX idx_requests_location ON requests(location_id);
CREATE INDEX idx_history_request   ON request_history(request_id);
