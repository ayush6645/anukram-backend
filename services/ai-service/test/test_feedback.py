from concurrent.futures import ThreadPoolExecutor
from uuid import UUID

import pytest

from conftest import SIGNED_IN
from database import transaction
from services import sentiment
from test_lessons import find


@pytest.fixture
def shown(asha, you_tube, lesson_id):
    """The address for feedback on the video that Asha sees."""
    youtube_id = you_tube.add(10)
    find(asha, lesson_id)
    yield f"/lessons/{lesson_id}/videos/{youtube_id}/feedback"
    with transaction(UUID(SIGNED_IN[asha.headers["cookie"]])) as db:
        db.execute("delete from ai.video_feedback")


@pytest.fixture(autouse=True)
def judged(monkeypatch):
    """Stands in for the model, which needs seconds to load. Gives the list of judged comments."""
    comments = []
    monkeypatch.setattr(sentiment, "judge", lambda comment: comments.append(comment) or "negative")
    return comments


def saved_sentiment(person):
    with transaction(UUID(SIGNED_IN[person.headers["cookie"]])) as db:
        return db.execute("select sentiment from ai.video_feedback").fetchone()["sentiment"]


def feedback(person, lesson_id):
    video = find(person, lesson_id).json()[0]
    return video["liked"], video["comment"]


def test_a_like_is_saved_changed_and_taken_back(asha, lesson_id, shown):
    assert feedback(asha, lesson_id) == (None, None)

    assert asha.put(shown, json={"liked": True}).status_code == 204
    assert feedback(asha, lesson_id) == (True, "")

    asha.put(shown, json={"liked": False, "comment": " Too fast "})
    assert feedback(asha, lesson_id) == (False, "Too fast")

    assert asha.delete(shown).status_code == 204
    assert asha.delete(shown).status_code == 204  # a second click is no error
    assert feedback(asha, lesson_id) == (None, None)


def test_a_video_suggested_in_two_languages_can_be_liked(asha, lesson_id, shown):
    find(asha, lesson_id, language="hi")

    assert asha.put(shown, json={"liked": True}).status_code == 204
    assert feedback(asha, lesson_id) == (True, "")


def test_a_double_click_saves_one_like(asha, lesson_id, shown):
    with ThreadPoolExecutor(8) as clicks:
        answers = list(clicks.map(lambda _: asha.put(shown, json={"liked": True}).status_code, range(8)))

    assert set(answers) == {204}
    assert len(find(asha, lesson_id).json()) == 1


def test_feedback_stays_when_the_search_is_made_again(asha, lesson_id, shown):
    asha.put(shown, json={"liked": False, "comment": "Bad sound"})
    with transaction(UUID(SIGNED_IN[asha.headers["cookie"]])) as db:
        db.execute("update ai.lesson_videos set created_at = now() - interval '31 days'")

    assert feedback(asha, lesson_id) == (False, "Bad sound")


def test_only_a_video_shown_to_this_user_can_get_feedback(asha, ravi, lesson_id, shown):
    assert ravi.put(shown, json={"liked": True}).status_code == 404

    asha.put(shown, json={"liked": True})
    ravi.delete(shown)
    assert feedback(asha, lesson_id) == (True, "")


def test_a_comment_is_judged_for_us_only(asha, lesson_id, shown, judged):
    asha.put(shown, json={"liked": False, "comment": "Bad sound"})

    assert judged == ["Bad sound"]
    assert saved_sentiment(asha) == "negative"
    assert "sentiment" not in find(asha, lesson_id).json()[0]


def test_a_like_without_a_comment_is_not_judged(asha, shown, judged):
    asha.put(shown, json={"liked": False, "comment": "Bad sound"})
    asha.put(shown, json={"liked": True})

    assert judged == ["Bad sound"]
    assert saved_sentiment(asha) is None  # the old one is gone with the old comment


def test_a_slow_result_never_lands_on_a_newer_comment(asha, shown, monkeypatch):
    def judge(comment):
        if comment == "Bad":  # while it is judged, the user writes something new
            asha.put(shown, json={"liked": True, "comment": "Good"})
            return "negative"
        return "positive"

    monkeypatch.setattr(sentiment, "judge", judge)
    asha.put(shown, json={"liked": False, "comment": "Bad"})

    assert saved_sentiment(asha) == "positive"


def test_trouble_with_the_model_does_not_lose_the_feedback(asha, lesson_id, shown, monkeypatch):
    def broken(comment):
        raise RuntimeError("no memory")

    monkeypatch.setattr(sentiment, "judge", broken)

    assert asha.put(shown, json={"liked": False, "comment": "Bad"}).status_code == 204
    assert feedback(asha, lesson_id) == (False, "Bad")


@pytest.mark.parametrize("wrong", [{}, {"liked": None}, {"liked": True, "comment": "x" * 1001}])
def test_wrong_feedback_is_refused(asha, shown, wrong):
    assert asha.put(shown, json=wrong).status_code == 422
