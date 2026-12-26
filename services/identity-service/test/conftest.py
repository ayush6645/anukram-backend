from ipaddress import IPv4Address
from random import getrandbits
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from config import settings
from database import pool
from main import app

OUR_WEBSITE = {"Origin": settings.website_url, "X-Website-Key": settings.website_key.get_secret_value()}


@pytest.fixture(scope="session", autouse=True)
def running_app():
    with TestClient(app):
        pool.wait(timeout=5)  # says at once when no database is running
        yield


@pytest.fixture
def browser():
    """A new visitor on our own website."""
    address = str(IPv4Address(getrandbits(32)))
    return TestClient(app, base_url="https://testserver", headers=OUR_WEBSITE | {"X-Real-IP": address})


@pytest.fixture
def asha():
    """Someone without an account yet. What she saves is deleted after the test."""
    details = {"name": "Asha", "email": f"Asha.{uuid4()}@example.com", "password": "ten letters"}
    yield details
    with pool.connection() as db:
        db.execute("delete from identity.users where email = %s", (details["email"],))
        db.execute("delete from identity.sign_in_tries where email like %s", ("%" + details["email"],))
