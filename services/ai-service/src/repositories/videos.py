from uuid import UUID

from psycopg import Connection
from psycopg.types.json import Jsonb


def add(db: Connection, youtube_id: str) -> UUID | None:
    """Gives nothing when the video is already saved. Waits while someone else is saving it."""
    row = db.execute(
        "insert into ai.videos (youtube_id, language) values (%s, '') on conflict (youtube_id) do nothing returning id",
        (youtube_id,),
    ).fetchone()
    return row and row["id"]


def find(db: Connection, youtube_id: str) -> UUID | None:
    row = db.execute("select id from ai.videos where youtube_id = %s", (youtube_id,)).fetchone()
    return row and row["id"]


def set_language(db: Connection, video_id: UUID, language: str) -> None:
    db.execute("update ai.videos set language = %s where id = %s", (language, video_id))


def find_notes(db: Connection, video_id: UUID) -> list[dict]:
    return db.execute(
        "select v.language, n.at_second, n.said, n.on_screen from ai.video_notes n join ai.videos v on v.id = n.video_id"
        " where v.id = %s order by n.at_second",
        (video_id,),
    ).fetchall()


def add_notes(db: Connection, video_id: UUID, notes: list[tuple[int, str, str]]) -> None:
    db.cursor().executemany(
        "insert into ai.video_notes (video_id, at_second, said, on_screen) values (%s, %s, %s, %s)",
        [(video_id, *note) for note in notes],
    )


def has_summary(db: Connection, video_id: UUID) -> bool:
    return bool(db.execute("select from ai.videos where id = %s and summary is not null", (video_id,)).rowcount)


def find_summary(db: Connection, video_id: UUID) -> dict | None:
    """Waits while someone else is writing it."""
    return db.execute("select summary from ai.videos where id = %s for update", (video_id,)).fetchone()["summary"]


def save_summary(db: Connection, video_id: UUID, summary: dict) -> None:
    db.execute("update ai.videos set summary = %s where id = %s", (Jsonb(summary), video_id))
