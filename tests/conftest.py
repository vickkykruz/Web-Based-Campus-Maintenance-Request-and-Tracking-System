import os
import sys
import tempfile

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app  # noqa: E402
from app.db import get_db, init_db  # noqa: E402
from app.seed import seed  # noqa: E402

PASSWORD = "Password123"


@pytest.fixture
def app():
    fd, path = tempfile.mkstemp()
    app = create_app({"TESTING": True, "DATABASE": path, "WTF_CSRF": False})
    with app.app_context():
        init_db()
        seed()
    yield app
    os.close(fd)
    os.unlink(path)


@pytest.fixture
def client(app):
    return app.test_client()


def login(client, email, password=PASSWORD):
    return client.post("/login", data={"email": email, "password": password})


def user(app, email):
    with app.app_context():
        return get_db().execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()


def request_row(app, rid):
    with app.app_context():
        return get_db().execute("SELECT * FROM requests WHERE id = ?", (rid,)).fetchone()
