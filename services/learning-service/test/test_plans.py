from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from psycopg import DataError

from database import pool

ANSWERS = {
    "topic": "SQL for a data job",
    "level": "new",
    "weeks": 4,
    "minutes_per_day": 25,
    "study_days": [1, 3, 5],
    "start_date": "2027-01-04",
    "video_language": "hi",
}
SELECT = {"title": "Selecting columns", "goal": "Read a table", "minutes": 25}
FILTER = {"title": "Filtering rows", "goal": "Find the rows you need", "minutes": 20}
JOIN = {"title": "Joining two tables", "goal": "See who bought what", "minutes": 40}
MODULES = [
    {"title": "Reading data", "lessons": [SELECT, FILTER]},
    {"title": "Combining tables", "lessons": [JOIN]},
]
PLAN = ANSWERS | {"title": "Get job-ready with SQL", "modules": MODULES}


def new_plan(**changes):
    return PLAN | {"request_key": str(uuid4())} | changes


def save(person, **changes):
    """Gives the address of the new plan."""
    answer = person.post("/plans", json=new_plan(**changes))
    assert answer.status_code == 201
    return f"/plans/{answer.json()['plan_id']}"


def start(person, address, first_day):
    return person.post(f"{address}/start", json={"start_date": first_day})


def mark(person, address, lesson, done=True):
    return person.patch(f"{address}/lessons/{lesson['lesson_id']}", json={"done": done})


def started(person):
    """Gives the address and the lessons of a plan that has started."""
    address = save(person)
    return address, start(person, address, "2027-01-04").json()["lessons"]


def dates(plan):
    return [lesson["study_date"] for lesson in plan["lessons"]]


def test_a_saved_plan_opens_with_everything_in_order(asha):
    plan = asha.get(save(asha)).json()

    assert (plan["title"], plan["status"]) == ("Get job-ready with SQL", "draft")
    assert {answer: plan[answer] for answer in ANSWERS} == ANSWERS
    for lesson in plan["lessons"]:
        lesson.pop("lesson_id")
    assert plan["lessons"] == [
        SELECT | {"day_number": 1, "module_position": 1, "module_title": "Reading data", "study_date": None, "done_at": None},
        FILTER | {"day_number": 2, "module_position": 1, "module_title": "Reading data", "study_date": None, "done_at": None},
        JOIN | {"day_number": 3, "module_position": 2, "module_title": "Combining tables", "study_date": None, "done_at": None},
    ]


@pytest.mark.parametrize(
    ("study_days", "first_day", "expected"),
    [
        ([1, 3, 5], "2027-01-04", ["2027-01-04", "2027-01-06", "2027-01-08"]),  # starts on a Monday
        ([5, 1], "2027-01-05", ["2027-01-08", "2027-01-11", "2027-01-15"]),  # a Tuesday is not a study day
        ([7], "2028-02-21", ["2028-02-27", "2028-03-05", "2028-03-12"]),  # over 29 February
        ([1, 2, 3, 4, 5, 6, 7], "2026-12-30", ["2026-12-30", "2026-12-31", "2027-01-01"]),
    ],
)
def test_starting_a_plan_gives_each_lesson_the_next_study_day(asha, study_days, first_day, expected):
    address = save(asha, study_days=study_days)

    answer = start(asha, address, first_day)

    assert answer.status_code == 200
    plan = answer.json()
    assert (plan["status"], plan["start_date"], dates(plan)) == ("active", first_day, expected)
    assert asha.get(address).json() == plan


def test_starting_one_plan_leaves_the_others_alone(asha):
    started, other = save(asha), save(asha)

    start(asha, started, "2027-01-04")

    plan = asha.get(other).json()
    assert (plan["status"], dates(plan)) == ("draft", [None, None, None])


def test_a_double_click_starts_a_plan_only_once(asha):
    address = save(asha, study_days=[1, 2, 3, 4, 5, 6, 7])
    days = [f"2027-01-{day:02}" for day in range(1, 9)]

    with ThreadPoolExecutor(len(days)) as clicks:
        answers = list(clicks.map(lambda day: start(asha, address, day), days))

    assert {answer.status_code for answer in answers} == {200}
    plan = asha.get(address).json()
    assert all(answer.json() == plan for answer in answers)
    assert dates(plan)[0] == plan["start_date"]


def test_only_the_owner_can_start_a_plan(asha, ravi):
    address = save(asha)

    assert start(ravi, address, "2027-01-04").status_code == 404
    assert asha.get(address).json()["status"] == "draft"


def test_a_plan_is_started_completely_or_not_at_all(asha, monkeypatch):
    address = save(asha)

    def fail(*_):
        raise RuntimeError("stopped in the middle")

    monkeypatch.setattr("repositories.plans.set_dates", fail)
    with pytest.raises(RuntimeError):
        start(asha, address, "2027-01-04")

    plan = asha.get(address).json()
    assert (plan["status"], dates(plan)) == ("draft", [None, None, None])


@pytest.mark.parametrize("wrong", ["", "tomorrow", "2027-02-30", "9999-12-31"])
def test_a_wrong_first_day_is_refused(asha, wrong):
    assert start(asha, save(asha), wrong).status_code == 422


def test_a_lesson_can_be_marked_done_and_undone(asha):
    address, (first, *_) = started(asha)

    plan = mark(asha, address, first).json()

    assert [bool(lesson["done_at"]) for lesson in plan["lessons"]] == [True, False, False]
    assert plan["status"] == "active"
    assert asha.get(address).json() == plan
    assert mark(asha, address, first, done=False).json()["lessons"][0]["done_at"] is None


def test_a_second_click_keeps_the_first_time(asha):
    address, (first, *_) = started(asha)

    once, twice = mark(asha, address, first), mark(asha, address, first)

    assert (once.status_code, twice.status_code) == (200, 200)
    assert once.json() == twice.json()


def test_the_last_lesson_finishes_the_plan_and_undo_opens_it_again(asha):
    address, lessons = started(asha)

    status = [mark(asha, address, lesson).json()["status"] for lesson in lessons]

    assert status == ["active", "active", "finished"]
    assert mark(asha, address, lessons[0], done=False).json()["status"] == "active"


def test_a_plan_finishes_when_all_lessons_are_marked_at_once(asha):
    address, lessons = started(asha)

    with ThreadPoolExecutor(len(lessons)) as clicks:
        list(clicks.map(lambda lesson: mark(asha, address, lesson), lessons))

    assert asha.get(address).json()["status"] == "finished"


def test_only_the_owner_can_mark_a_lesson(asha, ravi):
    address, (first, *_) = started(asha)
    ravis_address, _ = started(ravi)

    assert mark(ravi, address, first).status_code == 404
    assert mark(ravi, ravis_address, first).status_code == 404  # her lesson inside his plan
    assert asha.get(address).json()["lessons"][0]["done_at"] is None


def test_a_lesson_is_marked_only_in_its_own_plan(asha):
    address, (first, *_) = started(asha)
    other, _ = started(asha)

    assert mark(asha, other, first).status_code == 404
    assert asha.get(address).json()["lessons"][0]["done_at"] is None


def test_a_draft_has_no_lessons_to_mark(asha):
    address = save(asha)
    first = asha.get(address).json()["lessons"][0]

    assert mark(asha, address, first).status_code == 404
    assert asha.get(address).json()["lessons"][0]["done_at"] is None


def test_a_lesson_is_marked_completely_or_not_at_all(asha, monkeypatch):
    address, (first, *_) = started(asha)

    def fail(*_):
        raise RuntimeError("stopped in the middle")

    monkeypatch.setattr("repositories.plans.update_status", fail)
    with pytest.raises(RuntimeError):
        mark(asha, address, first)

    assert asha.get(address).json()["lessons"][0]["done_at"] is None


def test_a_plan_can_be_renamed(asha):
    address, other = save(asha), save(asha)
    before = asha.get(address).json()

    assert asha.patch(address, json={"title": "  SQL for my interview "}).status_code == 204

    assert asha.get(address).json() == before | {"title": "SQL for my interview"}
    assert asha.get(other).json()["title"] == PLAN["title"]


@pytest.mark.parametrize("title", ["  ", "x" * 121])
def test_a_wrong_title_is_refused(asha, title):
    assert asha.patch(save(asha), json={"title": title}).status_code == 422


def test_a_deleted_plan_takes_its_lessons_and_notes_with_it(asha):
    address, other = save(asha), save(asha)
    for plan in (address, other):
        lesson = asha.get(plan).json()["lessons"][0]["lesson_id"]
        assert asha.post("/notes", json={"lesson_id": lesson, "body": "A note"}).status_code == 201

    assert asha.delete(address).status_code == 204

    assert asha.get(address).status_code == asha.delete(address).status_code == 404
    assert [f"/plans/{plan['plan_id']}" for plan in asha.get("/plans").json()] == [other]
    assert [f"/plans/{note['plan_id']}" for note in asha.get("/notes").json()] == [other]


def test_only_the_owner_can_rename_or_delete_a_plan(asha, ravi):
    address = save(asha)

    assert ravi.patch(address, json={"title": "Changed"}).status_code == 404
    assert ravi.delete(address).status_code == 404
    assert asha.get(address).json()["title"] == PLAN["title"]


def test_my_plans_shows_the_newest_first(asha):
    save(asha, title="First plan")
    save(asha, title="Second plan")

    assert [plan["title"] for plan in asha.get("/plans").json()] == ["Second plan", "First plan"]


def test_a_plan_is_shown_only_to_its_owner(asha, ravi):
    address = save(asha)

    assert ravi.get("/plans").json() == []
    answer = ravi.get(address)
    assert answer.status_code == 404
    assert answer.json() == ravi.get(f"/plans/{uuid4()}").json()  # it never tells that the plan exists


def test_a_plan_is_saved_completely_or_not_at_all(asha):
    impossible = JOIN | {"title": "\0"}  # PostgreSQL cannot save this letter

    with pytest.raises(DataError):
        save(asha, modules=[*MODULES, {"title": "Last module", "lessons": [impossible]}])

    assert asha.get("/plans").json() == []


def test_a_double_click_saves_a_plan_only_once(asha):
    key = str(uuid4())

    with ThreadPoolExecutor(8) as clicks:
        addresses = set(clicks.map(lambda _: save(asha, request_key=key), range(8)))

    assert len(addresses) == len(asha.get("/plans").json()) == 1
    assert len(asha.get(addresses.pop()).json()["lessons"]) == 3


def test_two_people_with_the_same_key_each_get_their_own_plan(asha, ravi):
    key = str(uuid4())

    assert save(asha, request_key=key) != save(ravi, request_key=key)
    assert len(asha.get("/plans").json()) == len(ravi.get("/plans").json()) == 1


def test_after_a_failed_save_the_same_key_works_again(asha):
    key, broken = str(uuid4()), {"title": "Broken", "lessons": [JOIN | {"title": "\0"}]}
    with pytest.raises(DataError):
        save(asha, request_key=key, modules=[broken])

    assert len(asha.get(save(asha, request_key=key)).json()["lessons"]) == 3


def test_without_a_signed_in_user_the_database_shows_nothing(asha):
    """Also on the connection that has just saved her plan."""
    save(asha)

    for _ in range(pool.min_size):
        with pool.connection() as db:
            assert db.execute("select id from learning.plans").fetchall() == []


@pytest.mark.parametrize(
    "wrong",
    [
        {"request_key": None},
        {"topic": "  "},
        {"level": "expert"},
        {"weeks": 27},
        {"minutes_per_day": 9},
        {"study_days": []},
        {"video_language": "Hindi"},
        {"study_days": [8]},
        {"modules": []},
        {"modules": [{"title": "Empty module", "lessons": []}]},
    ],
)
def test_a_wrong_value_is_refused(asha, wrong):
    assert asha.post("/plans", json=new_plan(**wrong)).status_code == 422


@pytest.mark.parametrize(
    "size",
    [
        {"topic": "x", "title": "x", "weeks": 1, "minutes_per_day": 10, "study_days": [7]},
        {"topic": "x" * 120, "title": "x" * 120, "weeks": 26, "minutes_per_day": 180, "study_days": [1, 2, 3, 4, 5, 6, 7]},
    ],
)
def test_the_smallest_and_the_largest_plan_can_be_saved(asha, size):
    """The service must not allow more than the database does."""
    save(asha, **size)
