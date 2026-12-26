from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from httpx2 import HTTPError, ReadTimeout, Response

from conftest import NOTES, google_says
from database import transaction
from services import videos

BUSY = Response(503)


def read(video):
    return videos.read(uuid4(), video)


def saved_notes(video):
    with transaction(uuid4()) as db:
        return db.execute(
            "select at_second, said, on_screen from ai.video_notes n join ai.videos v on v.id = n.video_id"
            " where youtube_id = %s order by at_second",
            (video,),
        ).fetchall()


def test_the_notes_of_a_video_are_saved(google, video):
    read(video)

    assert google.requests[0]["input"][0] == {"type": "video", "uri": f"https://www.youtube.com/watch?v={video}"}
    assert saved_notes(video) == [
        {"at_second": 0, "said": NOTES[0]["said"], "on_screen": ""},
        {"at_second": 3725, "said": NOTES[1]["said"], "on_screen": "INNER JOIN"},
    ]


def test_a_video_is_read_and_paid_for_only_once(google, video):
    with ThreadPoolExecutor(8) as clicks:
        answers = list(clicks.map(lambda _: read(video), range(8)))

    assert len(set(answers)) == 1
    assert len(google.requests) == 1
    assert len(saved_notes(video)) == 2


def test_when_google_is_busy_we_try_again(google, video):
    google.answers = [BUSY, Response(429), *google.answers]

    assert read(video)
    assert len(google.requests) == 3


@pytest.mark.parametrize(
    "trouble",
    [
        BUSY,
        Response(500),
        ReadTimeout("too slow"),
        Response(200, json={"status": "failed"}),
        google_says({"language": "en", "notes": []}),
        google_says({"language": "en", "notes": [{"time": "later", "said": "x", "on_screen": ""}]}),
        google_says({"notes": NOTES}),
    ],
)
def test_ai_trouble_saves_nothing_and_the_next_try_works(google, video, trouble):
    good = google.answers
    google.answers = [trouble]

    with pytest.raises((HTTPError, ValueError)):
        read(video)
    assert len(google.requests) <= 4  # it stops trying
    assert saved_notes(video) == []

    google.answers = good
    assert read(video)


@pytest.mark.parametrize("wrong", ["short", "x" * 12, "abc.com-123"])
def test_only_a_youtube_id_is_accepted(asha, google, lesson_id, wrong):
    assert asha.post(f"/lessons/{lesson_id}/videos/{wrong}/summary").status_code == 422
    assert google.requests == []
