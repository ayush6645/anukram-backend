import logging
from uuid import UUID

from database import transaction
from repositories import feedback
from services import sentiment

log = logging.getLogger("uvicorn.error")


def judge_comment(user_id: UUID, lesson_id: UUID, youtube_id: str, comment: str) -> None:
    """Runs after the answer is sent. The feedback itself is already saved, so trouble here loses nothing."""
    try:
        result = sentiment.judge(comment)
    except Exception:
        log.exception("The sentiment model could not judge a comment")
        return
    with transaction(user_id) as db:
        feedback.save_sentiment(db, lesson_id, youtube_id, comment, result)
