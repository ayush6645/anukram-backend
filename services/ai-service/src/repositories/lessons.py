from uuid import UUID

from psycopg import Connection


def lock(db: Connection, lesson_id: UUID) -> None:
    """A second click waits here until the first has saved its search."""
    db.execute("select pg_advisory_xact_lock(hashtextextended(%s, 0))", (str(lesson_id),))


def delete_old(db: Connection) -> None:
    """YouTube allows us to keep a search for 30 days."""
    db.execute("delete from ai.lesson_videos where created_at < now() - interval '30 days'")


def find(db: Connection, lesson_id: UUID, language: str) -> list[dict]:
    return db.execute(
        "select v.id, youtube_id, title, match, liked, comment from ai.lesson_videos v"
        " left join ai.video_feedback using (user_id, lesson_id, youtube_id)"
        " where lesson_id = %s and language = %s order by position",
        (lesson_id, language),
    ).fetchall()


def is_suggested(db: Connection, lesson_id: UUID, youtube_id: str) -> bool:
    return bool(db.execute(
        "select from ai.lesson_videos where lesson_id = %s and youtube_id = %s", (lesson_id, youtube_id)
    ).rowcount)


def add(db: Connection, lesson_id: UUID, language: str, videos: list[tuple[str, str]]) -> None:
    db.cursor().executemany(
        "insert into ai.lesson_videos (lesson_id, language, position, youtube_id, title) values (%s, %s, %s, %s, %s)",
        [(lesson_id, language, position, *video) for position, video in enumerate(videos, start=1)],
    )


def save_match(db: Connection, lesson_video_id: UUID, match: int) -> None:
    db.execute("update ai.lesson_videos set match = %s where id = %s", (match, lesson_video_id))
