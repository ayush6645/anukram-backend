from uuid import UUID, uuid4

import pytest

from config import settings
from conftest import SIGNED_IN
from database import transaction
from test_lessons import LESSON
from test_plans import WISH, lesson, plan, says
from test_questions import QUESTION, SUPPORTED
from test_questions import says as answers


@pytest.fixture(autouse=True)
def limit(monkeypatch):
    monkeypatch.setattr(settings, "daily_ai_uses", 3)


def write_plan(person):
    return person.post("/plans", json=WISH).status_code


def use_up(person):
    with transaction(UUID(SIGNED_IN[person.headers["cookie"]])) as db:
        db.execute("insert into ai.daily_uses (uses) values (3) on conflict (user_id, day) do update set uses = 3")


def test_after_the_limit_the_ai_is_closed_until_tomorrow_and_only_for_this_user(asha, ravi, google):
    google.answers = [says(plan([lesson(1)]))]

    assert [write_plan(asha) for _ in range(5)] == [200, 200, 200, 429, 429]
    assert len(google.requests) == 3
    assert write_plan(ravi) == 200

    with transaction(UUID(SIGNED_IN[asha.headers["cookie"]])) as db:  # as if a day has passed
        db.execute("update ai.daily_uses set day = day - 1")
    assert write_plan(asha) == 200


@pytest.mark.parametrize("job", ["questions", "quiz", "summary"])
def test_after_the_limit_nothing_new_is_made_for_a_lesson(asha, google, you_tube, lesson_id, job):
    youtube_id = you_tube.add(10)
    asha.post(f"/lessons/{lesson_id}/videos", json=LESSON)
    use_up(asha)

    answer = asha.post(f"/lessons/{lesson_id}/videos/{youtube_id}/{job}", json={"question": QUESTION})

    assert answer.status_code == 429
    assert "tomorrow" in answer.json()["detail"]
    assert asha.post(f"/lessons/{lesson_id}/videos/check", json=LESSON).status_code == 429
    assert google.requests == []


def test_after_the_limit_youtube_is_not_searched(asha, you_tube):
    use_up(asha)

    assert asha.post(f"/lessons/{uuid4()}/videos", json=LESSON).status_code == 429
    assert you_tube.searches == []


def test_what_is_already_there_can_still_be_opened(asha, google, you_tube, lesson_id):
    youtube_id = you_tube.add(10)
    asha.post(f"/lessons/{lesson_id}/videos", json=LESSON)
    google.answers = [*google.answers, answers("Matching rows.", "00:00"), SUPPORTED]
    asha.post(f"/lessons/{lesson_id}/videos/{youtube_id}/questions", json={"question": QUESTION})
    use_up(asha)

    assert asha.post(f"/lessons/{lesson_id}/videos", json=LESSON).status_code == 200
    assert len(asha.get(f"/lessons/{lesson_id}/questions").json()) == 1
