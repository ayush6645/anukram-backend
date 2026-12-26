from uuid import UUID

from psycopg import Connection


def save(db: Connection, lesson_id: UUID, youtube_id: str, liked: bool, comment: str) -> bool:
    """New feedback replaces the old. Saves nothing when this video was not suggested to the user."""
    return bool(
        db.execute(
            "insert into ai.video_feedback (lesson_id, youtube_id, liked, comment)"
            " select lesson_id, youtube_id, %s, %s from ai.lesson_videos where lesson_id = %s and youtube_id = %s"
            " limit 1"  # it can be suggested in two languages
            " on conflict (user_id, lesson_id, youtube_id)"
            " do update set liked = excluded.liked, comment = excluded.comment, sentiment = null",
            (liked, comment, lesson_id, youtube_id),
        ).rowcount
    )


def save_sentiment(db: Connection, lesson_id: UUID, youtube_id: str, comment: str, sentiment: str) -> None:
    """Only while the comment is still the same: the user may have changed it."""
    db.execute(
        "update ai.video_feedback set sentiment = %s where lesson_id = %s and youtube_id = %s and comment = %s",
        (sentiment, lesson_id, youtube_id, comment),
    )


def delete(db: Connection, lesson_id: UUID, youtube_id: str) -> None:
    db.execute("delete from ai.video_feedback where lesson_id = %s and youtube_id = %s", (lesson_id, youtube_id))
