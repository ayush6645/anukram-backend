from uuid import uuid4

import pytest

from test_plans import save

BODY = "Both tables share the customer number."


def lessons(person):
    return person.get(save(person)).json()["lessons"]


def write(person, lesson, **changes):
    """Gives the address of the new note."""
    note = {"lesson_id": lesson["lesson_id"], "at_second": 134, "body": BODY} | changes
    answer = person.post("/notes", json=note)
    assert answer.status_code == 201
    return f"/notes/{answer.json()['note_id']}"


def bodies(person, **choice):
    return [note["body"] for note in person.get("/notes", params=choice).json()]


def test_a_note_is_shown_with_its_lesson(asha):
    address = save(asha)
    lesson = asha.get(address).json()["lessons"][2]

    note = write(asha, lesson)

    assert asha.get("/notes").json() == [
        {
            "note_id": note.removeprefix("/notes/"),
            "plan_id": address.removeprefix("/plans/"),
            "lesson_id": lesson["lesson_id"],
            "lesson_title": "Joining two tables",
            "day_number": 3,
            "module_position": 2,
            "at_second": 134,
            "body": BODY,
        }
    ]


def test_notes_come_newest_first_and_can_be_asked_for_one_lesson(asha):
    first, second, _ = lessons(asha)
    write(asha, first, body="Old")
    write(asha, second, body="Other lesson")
    write(asha, first, body="New", at_second=None)

    assert bodies(asha) == ["New", "Other lesson", "Old"]
    assert bodies(asha, lesson_id=first["lesson_id"]) == ["New", "Old"]


def test_a_note_can_be_changed_and_deleted(asha):
    lesson, *_ = lessons(asha)
    note, other = write(asha, lesson), write(asha, lesson, body="Stays")

    assert asha.patch(note, json={"body": "  Better words "}).status_code == 204
    assert bodies(asha) == ["Stays", "Better words"]
    assert asha.delete(note).status_code == 204
    assert bodies(asha) == ["Stays"]
    assert asha.delete(note).status_code == asha.patch(note, json={"body": "x"}).status_code == 404


def test_only_the_owner_can_reach_a_note(asha, ravi):
    lesson, *_ = lessons(asha)
    note = write(asha, lesson)

    assert bodies(ravi) == bodies(ravi, lesson_id=lesson["lesson_id"]) == []
    assert ravi.patch(note, json={"body": "Changed"}).status_code == 404
    assert ravi.delete(note).status_code == 404
    assert bodies(asha) == [BODY]


def test_nobody_can_write_in_the_lesson_of_someone_else(asha, ravi):
    lesson, *_ = lessons(asha)

    hers = ravi.post("/notes", json={"lesson_id": lesson["lesson_id"], "body": "x"})
    nobodys = ravi.post("/notes", json={"lesson_id": str(uuid4()), "body": "x"})

    assert hers.status_code == nobodys.status_code == 404
    assert hers.json() == nobodys.json()  # it never tells that the lesson exists
    assert bodies(asha) == []


@pytest.mark.parametrize("wrong", [{"body": "  "}, {"body": "x" * 5001}, {"at_second": -1}, {"at_second": 86401}])
def test_a_wrong_value_is_refused(asha, wrong):
    lesson, *_ = lessons(asha)
    note = {"lesson_id": lesson["lesson_id"], "body": BODY} | wrong

    assert asha.post("/notes", json=note).status_code == 422


def test_the_longest_note_can_be_saved(asha):
    lesson, *_ = lessons(asha)

    write(asha, lesson, body="x" * 5000, at_second=86400)
