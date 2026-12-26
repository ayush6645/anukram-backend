import pytest
from httpx2 import Response

from conftest import google_says

WISH = {"topic": "Python", "level": "new", "minutes": 25, "lessons": 3}


def lesson(number):
    return {"title": f"Lesson {number}", "goal": f"Goal {number}"}


def plan(*modules):
    return {"title": "Learn Python", "modules": [{"title": "Module", "lessons": lessons} for lessons in modules]}


def says(written):
    return google_says({"can_teach": True, **written})


def count(answer):
    return [len(module["lessons"]) for module in answer.json()["modules"]]


def test_the_ai_writes_lessons_for_the_topic(asha, google):
    written = plan([lesson(1), lesson(2)], [lesson(3)])
    google.answers = [says(written)]

    answer = asha.post("/plans", json=WISH)

    assert answer.status_code == 200
    assert answer.json() == written
    assert '"topic": "Python"' in google.requests[0]["input"][1]["text"]


@pytest.mark.parametrize(
    ("modules", "kept"),
    [([4], [3]), ([2, 2], [2, 1]), ([3, 2], [3]), ([1, 1], [1, 1])],
)
def test_there_are_never_more_lessons_than_study_days(asha, google, modules, kept):
    google.answers = [says(plan(*[[lesson(n) for n in range(size)] for size in modules]))]

    assert count(asha.post("/plans", json=WISH)) == kept


def test_a_topic_that_cannot_be_taught_is_refused(asha, google):
    google.answers = [google_says({"can_teach": False, "title": "", "modules": []})]

    assert asha.post("/plans", json=WISH).status_code == 422


@pytest.mark.parametrize("trouble", [Response(503), says({"title": "No lessons", "modules": []})])
def test_ai_trouble_is_not_shown_as_a_plan(asha, google, trouble):
    google.answers = [trouble]

    assert asha.post("/plans", json=WISH).status_code == 503


@pytest.mark.parametrize("wrong", [{"topic": " "}, {"level": "expert"}, {"lessons": 0}, {"lessons": 183}, {"minutes": 5}])
def test_a_wrong_wish_is_refused(asha, google, wrong):
    assert asha.post("/plans", json=WISH | wrong).status_code == 422
    assert not google.requests


def test_a_visitor_cannot_use_our_ai(browser, google):
    assert browser.post("/plans", json=WISH).status_code == 401
    assert not google.requests
