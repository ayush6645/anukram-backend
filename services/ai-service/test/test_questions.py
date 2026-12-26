import pytest
from httpx2 import Response

from conftest import NOTES, google_says
from test_lessons import READ, find

QUESTION = "What does an inner join keep?"
SUPPORTED = google_says({"problem": "", "is_supported": True})
WRONG = google_says({"problem": "The notes say something else.", "is_supported": False})
UNKNOWN = google_says({"is_in_video": False, "answer": "Not covered.", "times": []})
NOT_COVERED = {"answer": None, "moments": []}


def says(answer, *times):
    return google_says({"is_in_video": True, "answer": answer, "times": times})


def understood(question, from_chat=""):
    return google_says({"question": question, "from_chat": from_chat})


@pytest.fixture
def ask(asha, you_tube, lesson_id):
    """Asks about a video that Asha sees."""
    youtube_id = you_tube.add(10)
    find(asha, lesson_id)

    def ask(question=QUESTION, person=asha):
        return person.post(f"/lessons/{lesson_id}/videos/{youtube_id}/questions", json={"question": question})

    return ask


def sources(google):
    """What each request to the AI was about: the video or only text."""
    return [request["input"][0]["type"] for request in google.requests]


def test_the_notes_answer_with_the_moment_in_the_video(ask, google):
    google.answers = [READ, says("Matching rows.", "1:02:05"), SUPPORTED]

    answer = ask()

    assert answer.status_code == 200
    assert answer.json() == {"answer": "Matching rows.", "moments": [3725]}
    assert sources(google) == ["video", "text", "text"]
    asked = str(google.requests[1]["input"])
    assert QUESTION in asked and NOTES[1]["said"] in asked


def test_a_second_question_does_not_read_the_video_again(ask, google):
    google.answers = [READ, says("Matching rows.", "00:00"), SUPPORTED, understood(QUESTION), says("Matching rows.", "00:00"), SUPPORTED]
    ask()
    ask()

    assert sources(google).count("video") == 1


@pytest.mark.parametrize(
    "from_notes",
    [
        [UNKNOWN],
        [says("All rows.", "00:00"), WRONG],
        [says("No moment given.")],
        [says("A moment that is not in the notes.", "09:59")],
    ],
)
def test_when_the_notes_are_not_enough_the_video_is_asked(ask, google, from_notes):
    google.answers = [READ, *from_notes, says("Matching rows.", "01:10")]

    assert ask().json() == {"answer": "Matching rows.", "moments": [70]}
    assert sources(google)[-1] == "video"


@pytest.mark.parametrize("from_video", [UNKNOWN, says("No moment given."), says("After the end.", "5:00:00")])
def test_we_say_so_when_the_video_does_not_cover_it(ask, google, from_video):
    google.answers = [READ, UNKNOWN, from_video]

    assert ask().json() == NOT_COVERED


def test_only_a_video_suggested_to_this_user_can_be_asked(ask, ravi, google):
    assert ask(person=ravi).status_code == 404
    assert google.requests == []


def test_ai_trouble_is_not_shown_as_an_answer(ask, google):
    google.answers = [READ, Response(500)]

    assert ask().status_code == 503


def test_a_private_video_is_not_found(ask, google):
    google.answers = [Response(403)]

    assert ask().status_code == 404


@pytest.mark.parametrize("question", ["  ", "x" * 501])
def test_a_wrong_question_is_refused(ask, google, question):
    assert ask(question).status_code == 422
    assert google.requests == []


def test_the_ai_reads_the_chat_before_it_answers(ask, google):
    clear = "Explain with an example what an inner join keeps."
    google.answers = [READ, says("Matching rows.", "00:00"), SUPPORTED, understood(clear), says("Like this.", "00:00"), SUPPORTED]
    ask()

    assert ask("Explain it with an example").json()["answer"] == "Like this."
    read_chat, answered, checked = (str(request["input"]) for request in google.requests[3:])
    assert QUESTION in read_chat and "Matching rows." in read_chat and "Explain it with an example" in read_chat
    assert clear in answered and clear in checked
    assert "Matching rows." not in answered  # an old answer is not a source


def test_a_question_about_the_chat_is_answered_from_the_chat(ask, google):
    google.answers = [READ, says("Matching rows.", "00:00"), SUPPORTED, understood("", "You asked about inner joins.")]
    ask()

    assert ask("What did I ask before?").json() == {"answer": "You asked about inner joins.", "moments": []}
    assert len(google.requests) == 4


def test_the_chat_is_still_there_later_and_only_for_its_owner(ask, asha, ravi, lesson_id, google):
    google.answers = [READ, says("Matching rows.", "00:00"), SUPPORTED, understood("Why?"), UNKNOWN]
    ask()
    ask("Why?")

    chat = asha.get(f"/lessons/{lesson_id}/questions").json()
    assert [(one["question"], one["answer"], one["moments"]) for one in chat] == [(QUESTION, "Matching rows.", [0]), ("Why?", None, [])]
    assert ravi.get(f"/lessons/{lesson_id}/questions").json() == []


def test_a_visitor_cannot_open_a_chat(browser, lesson_id):
    assert browser.get(f"/lessons/{lesson_id}/questions").status_code == 401


def test_a_question_that_failed_is_not_kept(ask, asha, lesson_id, google):
    google.answers = [READ, Response(500)]
    ask()

    assert asha.get(f"/lessons/{lesson_id}/questions").json() == []
