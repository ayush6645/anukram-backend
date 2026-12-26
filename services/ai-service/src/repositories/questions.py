from uuid import UUID

from psycopg import Connection


def find_last(db: Connection, lesson_id: UUID, limit: int) -> list[dict]:
    """The oldest of them comes first, as in a chat."""
    rows = db.execute(
        "select youtube_id, question, answer, moments from ai.questions"
        " where lesson_id = %s order by created_at desc limit %s",
        (lesson_id, limit),
    ).fetchall()
    return rows[::-1]


def add(db: Connection, lesson_id: UUID, youtube_id: str, question: str, answer: str | None, moments: list[int]) -> None:
    db.execute(
        "insert into ai.questions (lesson_id, youtube_id, question, answer, moments) values (%s, %s, %s, %s, %s)",
        (lesson_id, youtube_id, question, answer, moments),
    )
