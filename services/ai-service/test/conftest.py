import json
import secrets
import time
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from httpx2 import Client, MockTransport, Request, Response

from config import settings
from database import pool, transaction
from main import app
from services import ai, identity, youtube

OUR_WEBSITE = {"Origin": settings.website_url, "X-Website-Key": settings.website_key.get_secret_value()}
SIGNED_IN = {}  # cookie -> user id
NOTES = [
    {"time": "00:00", "said": "Why joins matter.", "on_screen": ""},
    {"time": "1:02:05", "said": "An inner join keeps matching rows.", "on_screen": "INNER JOIN"},
]


def identity_service(request: Request) -> Response:
    """Answers like identity-service. It also sets a cookie, which must never be used for anyone else."""
    cookie = request.headers["cookie"]
    if cookie not in SIGNED_IN:
        return Response(401)
    return Response(200, json={"user_id": SIGNED_IN[cookie]}, headers={"Set-Cookie": cookie})


def google_says(reply: object) -> Response:
    content = [{"type": "text", "text": json.dumps(reply)}]
    return Response(200, json={"steps": [{"type": "thought"}, {"type": "model_output", "content": content}]})


class Google:
    """Stands in for Google, so tests are free. It gives the next answer, then always the last one."""

    def __init__(self):
        self.answers = [google_says({"language": "en", "notes": NOTES})]
        self.requests = []

    def __call__(self, request: Request) -> Response:
        self.requests.append(json.loads(request.content))
        answer = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(answer, Exception):
            raise answer
        return answer


@pytest.fixture(scope="session", autouse=True)
def running_app():
    identity.client = Client(base_url=settings.identity_url, transport=MockTransport(identity_service))
    with TestClient(app):
        pool.wait(timeout=5)  # says at once when no database is running
        yield


@pytest.fixture(autouse=True)
def google(monkeypatch):
    stand_in = Google()
    monkeypatch.setattr(ai, "client", Client(base_url="http://google", transport=MockTransport(stand_in)))
    monkeypatch.setattr(ai, "WAITS", (0, 0, 0))
    return stand_in


class YouTube:
    """Stands in for YouTube, so tests do not use up our 100 searches a day."""

    def __init__(self):
        self.videos = []
        self.searches = []
        self.trouble = None

    def __call__(self, request: Request) -> Response:
        if self.trouble:
            return self.trouble
        if request.url.path.endswith("/search"):
            time.sleep(0.1)  # so that double clicks really meet
            self.searches.append(dict(request.url.params))
            return Response(200, json={"items": [{"id": {"videoId": video["id"]}} for video in self.videos]})
        return Response(200, json={"items": self.videos})

    def add(self, views: int, **snippet: str) -> str:
        """Gives the id of a new video."""
        youtube_id = secrets.token_hex(6)[:11]
        snippet = {"title": f"{views} views", **snippet}
        self.videos.append({"id": youtube_id, "snippet": snippet, "statistics": {"viewCount": str(views)}})
        return youtube_id


@pytest.fixture(autouse=True)
def you_tube(monkeypatch):
    stand_in = YouTube()
    monkeypatch.setattr(youtube, "client", Client(base_url="http://youtube", transport=MockTransport(stand_in)))
    yield stand_in
    with transaction(uuid4()) as db:
        db.execute("delete from ai.videos where youtube_id = any(%s)", ([video["id"] for video in stand_in.videos],))


@pytest.fixture
def browser():
    """A visitor on our own website."""
    return TestClient(app, headers=OUR_WEBSITE)


@pytest.fixture
def asha():
    """The browser of a signed-in person."""
    return sign_in()


@pytest.fixture
def ravi():
    return sign_in()


def sign_in() -> TestClient:
    cookie = f"session={uuid4()}"
    SIGNED_IN[cookie] = str(uuid4())
    return TestClient(app, headers=OUR_WEBSITE | {"Cookie": cookie})


@pytest.fixture
def video():
    """The YouTube id of a new video. Only this one is deleted after the test."""
    youtube_id = secrets.token_hex(6)[:11]
    yield youtube_id
    with transaction(uuid4()) as db:
        db.execute("delete from ai.videos where youtube_id = %s", (youtube_id,))


@pytest.fixture
def lesson_id(asha, ravi):
    lesson_id = uuid4()
    yield lesson_id
    for person in (asha, ravi):
        with transaction(UUID(SIGNED_IN[person.headers["cookie"]])) as db:
            db.execute("delete from ai.lesson_videos where lesson_id = %s", (lesson_id,))
            db.execute("delete from ai.questions where lesson_id = %s", (lesson_id,))
            db.execute("delete from ai.quizzes where lesson_id = %s", (lesson_id,))
