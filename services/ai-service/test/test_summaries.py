from concurrent.futures import ThreadPoolExecutor

import pytest
from httpx2 import Response

from conftest import NOTES, google_says
from test_lessons import READ, find


def write(*points, paragraphs=("Joins put two tables together.",)):
    return google_says({"paragraphs": paragraphs, "points": [{"point": point, "time": time} for point, time in points]})


WRITTEN = write(("Why joins matter", "00:00"), ("Only matching rows stay", "1:02:05"))
SUMMARY = {
    "paragraphs": ["Joins put two tables together."],
    "points": [{"point": "Why joins matter", "at_second": 0}, {"point": "Only matching rows stay", "at_second": 3725}],
}


@pytest.fixture
def open_summary(asha, you_tube, lesson_id, google):
    """Opens the summary of a video that Asha sees."""
    youtube_id = you_tube.add(10)
    find(asha, lesson_id)
    google.answers = [READ, WRITTEN]
    return lambda person=asha: person.post(f"/lessons/{lesson_id}/videos/{youtube_id}/summary")


def test_a_summary_comes_from_the_notes_with_moments_to_watch(open_summary, google):
    answer = open_summary()

    assert answer.status_code == 200
    assert answer.json() == SUMMARY
    assert NOTES[1]["said"] in str(google.requests[1]["input"])


def test_the_summary_is_written_once_even_after_a_double_click(open_summary, google):
    with ThreadPoolExecutor() as clicks:
        first, second = clicks.map(lambda _: open_summary().json(), range(2))

    assert first == second == open_summary().json() == SUMMARY
    assert len(google.requests) == 2  # read the video, write


def test_a_moment_that_does_not_exist_is_left_out(open_summary, google):
    google.answers = [READ, write(("Made up", "09:59"), ("Why joins matter", "00:00"))]

    assert open_summary().json()["points"] == [{"point": "Why joins matter", "at_second": 0}]


@pytest.mark.parametrize("written", [Response(500), write(("Made up", "09:59")), write(("Real", "00:00"), paragraphs=())])
def test_ai_trouble_saves_no_summary_and_the_next_try_works(open_summary, google, written):
    google.answers = [READ, written]
    assert open_summary().status_code == 503

    google.answers = [WRITTEN]
    assert open_summary().json() == SUMMARY


def test_a_summary_in_the_wrong_language_is_not_saved(open_summary, google):
    read = google_says({"language": "hi", "notes": NOTES})
    google.answers = [read, WRITTEN]
    assert open_summary().status_code == 503

    google.answers = [write(("INNER JOIN सिर्फ़ मिलती हुई rows रखता है", "00:00"), paragraphs=["Join दो tables जोड़ता है।"])]
    assert open_summary().status_code == 200


def test_only_a_video_suggested_to_this_user_has_a_summary(open_summary, ravi, google):
    assert open_summary(ravi).status_code == 404
    assert google.requests == []


def test_a_private_video_is_not_found(open_summary, google):
    google.answers = [Response(403)]

    assert open_summary().status_code == 404
