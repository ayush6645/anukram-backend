import json
from concurrent.futures import ThreadPoolExecutor

import pytest
from httpx2 import Client, MockTransport, Response

from conftest import google_says
from services import ai
from test_lessons import READ, find


def write(number, **change):
    return {"question": f"Question {number}?", "right": "yes", "wrong_1": "no", "wrong_2": "maybe",
            "why": f"Because {number}.", "time": "00:00"} | change


WRITTEN = google_says({"questions": [write(number) for number in range(1, 6)]})


class Solver:
    """A second AI that knows the answers. It finds "yes" wherever we put it, except in the questions named here."""

    def __init__(self, google, *answers, wrong=()):
        self.google, self.answers, self.wrong = google, list(answers), wrong

    def __call__(self, request):
        body = json.loads(request.content)
        self.google.requests.append(body)
        last = json.loads(body["input"][-1]["text"]) if body["input"][-1]["text"].startswith("{") else {}
        if "questions" not in last:
            return self.answers.pop(0)
        right = [question["choices"].index("yes") + 1 for question in last["questions"]]
        return google_says({"answers": [0 if at in self.wrong else answer for at, answer in enumerate(right, start=1)]})


@pytest.fixture
def ai_says(google, monkeypatch):
    def ai_says(*answers, wrong=()):
        transport = MockTransport(Solver(google, *answers, wrong=wrong))
        monkeypatch.setattr(ai, "client", Client(base_url="http://google", transport=transport))

    ai_says(READ, WRITTEN)
    return ai_says


@pytest.fixture
def open_quiz(asha, you_tube, lesson_id, ai_says):
    """Opens the quiz about a video that Asha sees."""
    youtube_id = you_tube.add(10)
    find(asha, lesson_id)
    return lambda person=asha: person.post(f"/lessons/{lesson_id}/videos/{youtube_id}/quiz")


def choose(person, question, chosen):
    return person.put(f"/quizzes/questions/{question['id']}", json={"chosen": chosen})


def test_a_quiz_has_three_questions_and_hides_the_answers(open_quiz, google):
    answer = open_quiz()

    assert answer.status_code == 200
    questions = answer.json()["questions"]
    assert [question["question"] for question in questions] == ["Question 1?", "Question 2?", "Question 3?"]
    assert all(sorted(question["choices"]) == ["maybe", "no", "yes"] for question in questions)
    assert all(question["right_choice"] is question["why"] is question["chosen"] is None for question in questions)
    assert len(google.requests) == 3  # read the video, write, solve
    assert "Because 1." not in str(google.requests[2])  # the solver gets no help


def test_the_quiz_is_written_once_even_after_a_double_click(open_quiz, google):
    with ThreadPoolExecutor() as clicks:
        first, second = clicks.map(lambda _: open_quiz().json(), range(2))

    assert first == second == open_quiz().json()
    assert len(google.requests) == 3


def test_questions_that_the_second_ai_answers_differently_are_left_out(open_quiz, ai_says):
    ai_says(READ, WRITTEN, wrong=(1, 3, 4))

    assert [question["question"] for question in open_quiz().json()["questions"]] == ["Question 2?", "Question 5?"]


@pytest.mark.parametrize("bad", [{"wrong_1": "yes"}, {"time": "09:59"}])
def test_two_equal_choices_or_a_moment_that_does_not_exist_are_left_out(open_quiz, ai_says, bad):
    ai_says(READ, google_says({"questions": [write(1, **bad), write(2)]}))

    assert [question["question"] for question in open_quiz().json()["questions"]] == ["Question 2?"]


@pytest.mark.parametrize("written", [google_says({"questions": []}), google_says({"questions": [write(1, time="09:59")]}),
                                     Response(500)])
def test_ai_trouble_saves_no_quiz_and_the_next_try_works(open_quiz, ai_says, asha, written):
    ai_says(READ, written)
    assert open_quiz().status_code == 503
    assert asha.get("/quizzes").json() == []

    ai_says(WRITTEN)
    assert open_quiz().status_code == 200


def test_the_server_marks_an_answer_and_it_cannot_be_changed(open_quiz, asha):
    question = open_quiz().json()["questions"][0]
    right = question["choices"].index("yes")
    wrong = (right + 1) % 3

    first = choose(asha, question, wrong)
    again = choose(asha, question, right)

    assert first.status_code == 200
    assert first.json() == again.json() == question | {"chosen": wrong, "right_choice": right, "why": "Because 1."}
    assert open_quiz().json()["questions"][0] == first.json()


def test_the_list_shows_the_score_that_the_server_counted(open_quiz, asha, lesson_id):
    questions = open_quiz().json()["questions"]
    choose(asha, questions[0], questions[0]["choices"].index("yes"))
    choose(asha, questions[1], questions[1]["choices"].index("no"))

    [score] = asha.get("/quizzes").json()
    assert score["lesson_id"] == str(lesson_id)
    assert (score["questions"], score["answered"], score["right"]) == (3, 2, 1)


def test_try_again_clears_the_answers_of_the_same_quiz(open_quiz, asha):
    quiz = open_quiz().json()
    choose(asha, quiz["questions"][0], 0)

    assert asha.delete(f"/quizzes/{quiz['id']}/answers").status_code == 204
    assert open_quiz().json() == quiz


def test_nobody_else_reaches_a_quiz(open_quiz, asha, ravi):
    quiz = open_quiz().json()
    choose(asha, quiz["questions"][0], 0)

    assert open_quiz(ravi).status_code == 404
    assert choose(ravi, quiz["questions"][1], 0).status_code == 404
    assert ravi.get("/quizzes").json() == []
    ravi.delete(f"/quizzes/{quiz['id']}/answers")
    assert open_quiz().json()["questions"][0]["chosen"] == 0


@pytest.mark.parametrize("chosen", [-1, 3, None, "x"])
def test_a_choice_that_does_not_exist_is_refused(open_quiz, asha, chosen):
    assert choose(asha, open_quiz().json()["questions"][0], chosen).status_code == 422
