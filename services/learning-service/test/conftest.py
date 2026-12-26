from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from httpx2 import Client, MockTransport, Request, Response

from config import settings
from database import pool, transaction
from main import app
from services import identity

OUR_WEBSITE = {"Origin": settings.website_url, "X-Website-Key": settings.website_key.get_secret_value()}
SIGNED_IN = {}  # cookie -> user id


def stand_in(request: Request) -> Response:
    """Answers like identity-service. It also sets a cookie, which must never be used for anyone else."""
    cookie = request.headers["cookie"]
    if cookie not in SIGNED_IN:
        return Response(401)
    return Response(200, json={"user_id": SIGNED_IN[cookie]}, headers={"Set-Cookie": cookie})


@pytest.fixture(scope="session", autouse=True)
def running_app():
    identity.client = Client(base_url=settings.identity_url, transport=MockTransport(stand_in))
    with TestClient(app):
        pool.wait(timeout=5)  # says at once when no database is running
        yield


@pytest.fixture
def browser():
    """A visitor on our own website."""
    return TestClient(app, headers=OUR_WEBSITE)


@pytest.fixture
def asha():
    yield from someone_signed_in()


@pytest.fixture
def ravi():
    yield from someone_signed_in()


def someone_signed_in():
    """The browser of a new person. Their plans are deleted after the test."""
    user_id, cookie = str(uuid4()), f"session={uuid4()}"
    SIGNED_IN[cookie] = user_id
    yield TestClient(app, headers=OUR_WEBSITE | {"Cookie": cookie})
    with transaction(user_id) as db:
        db.execute("delete from learning.plans")  # the database deletes only this person's
