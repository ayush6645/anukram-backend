from uuid import UUID

from psycopg import Connection

from schemas.notes import NewNote


def add(db: Connection, note: NewNote) -> UUID | None:
    """Gives nothing when the user has no such lesson."""
    row = db.execute(
        "insert into learning.notes (lesson_id, at_second, body)"
        " select id, %(at_second)s, %(body)s from learning.lessons where id = %(lesson_id)s returning id",
        note.model_dump(),
    ).fetchone()
    return row and row["id"]


def find_all(db: Connection, lesson_id: UUID | None) -> list[dict]:
    """The notes of one lesson, or of all lessons when none is given."""
    return db.execute(
        "select n.id as note_id, n.at_second, n.body,"
        " l.plan_id, l.lesson_id, l.lesson_title, l.day_number, l.module_position"
        " from learning.notes n join learning.plan_lessons l using (lesson_id)"
        " where %(lesson)s::uuid is null or lesson_id = %(lesson)s order by n.created_at desc",
        {"lesson": lesson_id},
    ).fetchall()


def change(db: Connection, note_id: UUID, body: str) -> bool:
    return db.execute("update learning.notes set body = %s where id = %s", (body, note_id)).rowcount == 1


def delete(db: Connection, note_id: UUID) -> bool:
    return db.execute("delete from learning.notes where id = %s", (note_id,)).rowcount == 1
