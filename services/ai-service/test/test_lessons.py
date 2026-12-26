from concurrent.futures import ThreadPoolExecutor
from uuid import UUID

import pytest
from httpx2 import Response

from conftest import NOTES, SIGNED_IN, google_says
from database import transaction

LESSON = {"topic": "SQL", "title": "Inner join", "goal": "Join two tables", "level": "new", "language": "en"}
READ = google_says({"language": "en", "notes": NOTES})


def match(percent):
    return google_says({"match": percent})


def find(person, lesson_id, **change):
    return person.post(f"/lessons/{lesson_id}/videos", json=LESSON | change)


def choose(person, lesson_id, **change):
    return person.post(f"/lessons/{lesson_id}/videos/check", json=LESSON | change)


def matches(answer):
    return [(video["youtube_id"], video["match"]) for video in answer.json()]


def test_the_three_with_the_most_views_are_kept_and_the_first_is_checked(asha, google, you_tube, lesson_id):
    few, most, some, second = (you_tube.add(views) for views in (5, 1000, 70, 900))
    google.answers = [READ, match(85)]

    answer = choose(asha, lesson_id)

    assert answer.status_code == 200
    assert matches(answer) == [(most, 85), (second, None), (some, None)]
    assert len(google.requests) == 2  # one video read, one check
    assert you_tube.searches[0]["q"] == "SQL Inner join"
    assert you_tube.searches[0]["relevanceLanguage"] == "en"


def test_the_videos_come_at_once_and_the_ai_checks_them_later(asha, google, you_tube, lesson_id):
    first, second = you_tube.add(20), you_tube.add(10)
    google.answers = [READ, match(20), READ, match(90)]

    assert matches(find(asha, lesson_id)) == [(first, None), (second, None)]
    assert google.requests == []

    choose(asha, lesson_id)
    assert matches(find(asha, lesson_id)) == [(second, 90), (first, 20)]
    assert len(you_tube.searches) == 1


def test_the_ai_judges_the_video_without_youtube_numbers(asha, google, you_tube, lesson_id):
    you_tube.add(987654)
    google.answers = [READ, match(85)]

    choose(asha, lesson_id)

    question = str(google.requests[1]["input"])
    assert NOTES[1]["said"] in question and LESSON["goal"] in question
    assert "987654" not in question


def test_below_the_minimum_the_next_video_is_checked(asha, google, you_tube, lesson_id):
    first, second, third = (you_tube.add(views) for views in (30, 20, 10))
    google.answers = [READ, match(69), READ, match(70)]

    assert matches(choose(asha, lesson_id)) == [(second, 70), (first, 69), (third, None)]


def test_when_none_is_good_enough_the_best_comes_first(asha, google, you_tube, lesson_id):
    first, second, third = (you_tube.add(views) for views in (30, 20, 10))
    google.answers = [READ, match(10), READ, match(50), READ, match(0)]

    assert matches(choose(asha, lesson_id)) == [(second, 50), (first, 10), (third, 0)]


def test_another_language_is_left_out(asha, google, you_tube, lesson_id):
    you_tube.add(1000, defaultAudioLanguage="hi")
    unknown = you_tube.add(500)
    english = you_tube.add(20, defaultAudioLanguage="en-IN")
    google.answers = [google_says({"language": "hi", "notes": NOTES}), READ, match(80)]

    assert matches(choose(asha, lesson_id)) == [(english, 80), (unknown, 0)]


def test_a_lesson_is_searched_only_once(asha, google, you_tube, lesson_id):
    you_tube.add(10)
    google.answers = [READ, match(80)]

    with ThreadPoolExecutor(8) as clicks:
        answers = list(clicks.map(lambda _: choose(asha, lesson_id), range(8)))

    assert {str(matches(answer)) for answer in answers} == {str(matches(answers[0]))}
    assert len(you_tube.searches) == 1


def test_each_language_has_its_own_videos(asha, you_tube, lesson_id):
    english = you_tube.add(20, defaultAudioLanguage="en")
    hindi = you_tube.add(10, defaultAudioLanguage="hi")

    assert matches(find(asha, lesson_id)) == [(english, None)]
    assert matches(find(asha, lesson_id, language="hi")) == [(hindi, None)]
    assert matches(find(asha, lesson_id)) == [(english, None)]
    assert len(you_tube.searches) == 2


def test_a_search_older_than_30_days_is_made_again(asha, google, you_tube, lesson_id):
    you_tube.add(10)
    google.answers = [READ, match(80)]
    choose(asha, lesson_id)
    with transaction(UUID(SIGNED_IN[asha.headers["cookie"]])) as db:
        db.execute("update ai.lesson_videos set created_at = now() - interval '31 days'")

    assert choose(asha, lesson_id).status_code == 200
    assert len(you_tube.searches) == 2


def test_nobody_can_change_the_videos_of_someone_else(asha, ravi, google, you_tube, lesson_id):
    you_tube.add(10)
    google.answers = [READ, match(80)]
    hers = matches(choose(asha, lesson_id))
    you_tube.add(99)

    assert len(matches(choose(ravi, lesson_id, title="Other"))) == 2
    assert matches(choose(asha, lesson_id)) == hers


def test_with_ai_trouble_the_user_still_gets_videos_and_the_next_visit_checks(asha, google, you_tube, lesson_id):
    first, second = you_tube.add(20), you_tube.add(10)
    google.answers = [Response(500)]
    assert matches(choose(asha, lesson_id)) == [(first, None), (second, None)]
    assert len(google.requests) == 1

    google.answers = [READ, match(90)]
    assert matches(choose(asha, lesson_id)) == [(first, 90), (second, None)]


def test_a_video_the_ai_cannot_open_is_skipped(asha, google, you_tube, lesson_id):
    closed, second = you_tube.add(20), you_tube.add(10)
    google.answers = [Response(403), READ, match(90)]

    assert matches(choose(asha, lesson_id)) == [(second, 90), (closed, None)]


def test_when_youtube_refuses_nothing_is_saved_and_the_next_try_works(asha, google, you_tube, lesson_id):
    you_tube.add(10)
    you_tube.trouble = Response(403)  # our searches for today are used up
    assert choose(asha, lesson_id).status_code == 503

    you_tube.trouble = None
    google.answers = [READ, match(90)]
    assert len(choose(asha, lesson_id).json()) == 1


def test_no_video_found_is_an_empty_list(asha, lesson_id):
    assert choose(asha, lesson_id).json() == []


@pytest.mark.parametrize("wrong", [{"title": " "}, {"goal": "x" * 301}, {"level": "expert"}, {"language": "Hindi"}])
def test_a_wrong_lesson_is_refused(asha, you_tube, lesson_id, wrong):
    assert find(asha, lesson_id, **wrong).status_code == 422
    assert choose(asha, lesson_id, **wrong).status_code == 422
    assert you_tube.searches == []
