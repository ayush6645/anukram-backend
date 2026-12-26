import json
import logging
from pathlib import Path
from uuid import UUID

from httpx2 import HTTPError

from config import settings
from database import transaction
from repositories import lessons
from repositories.videos import find_notes
from schemas.lessons import Lesson, Match
from services import ai, videos, youtube
from services.daily_limit import use_ai

CHECK_MATCH = (Path(__file__).parent.parent / "prompts" / "check_match.md").read_text(encoding="utf-8")
log = logging.getLogger("uvicorn.error")


def find_videos(user_id: UUID, lesson_id: UUID, lesson: Lesson) -> list[dict]:
    """The top 3 videos of a lesson. Fast, because it does not wait for the AI."""
    return best_first(search_once(user_id, lesson_id, lesson))


def check_videos(user_id: UUID, lesson_id: UUID, lesson: Lesson) -> list[dict]:
    """The AI checks the videos one by one, until one is good enough. Can take a minute or more."""
    top = search_once(user_id, lesson_id, lesson)
    for video in top:
        if any((other["match"] or 0) >= settings.minimum_match for other in top):
            break
        if video["match"] is None:
            try:
                video["match"] = check(user_id, video["youtube_id"], lesson)
            except (HTTPError, ValueError) as error:  # the user still gets the videos; the next visit tries again
                log.warning("The AI could not check video %s: %s", video["youtube_id"], error)
                if videos.is_private(error):
                    continue
                break
            with transaction(user_id) as db:
                lessons.save_match(db, video["id"], video["match"])
    return best_first(top)


def best_first(top: list[dict]) -> list[dict]:
    """Best match first. Videos without a match stay behind, most views first."""
    return sorted(top, key=lambda video: -1 if video["match"] is None else video["match"], reverse=True)


def search_once(user_id: UUID, lesson_id: UUID, lesson: Lesson) -> list[dict]:
    with transaction(user_id) as db:
        lessons.delete_old(db)
        saved = lessons.find(db, lesson_id, lesson.language)
    if saved:
        return saved
    use_ai(user_id)  # not AI, but all users share 100 YouTube searches a day
    with transaction(user_id) as db:
        lessons.lock(db, lesson_id)
        if not lessons.find(db, lesson_id, lesson.language):
            top = youtube.top_videos(f"{lesson.topic} {lesson.title}", lesson.language)
            lessons.add(db, lesson_id, lesson.language, top)
        return lessons.find(db, lesson_id, lesson.language)


def check(user_id: UUID, youtube_id: str, lesson: Lesson) -> int:
    """Judges what is said and shown in the video. Nothing from YouTube's own numbers is used."""
    video_id = videos.read(user_id, youtube_id)
    with transaction(user_id) as db:
        notes = find_notes(db, video_id)
    if notes[0]["language"] != lesson.language:
        return 0
    use_ai(user_id)
    question = {"lesson": lesson.model_dump(), "video": [[note["said"], note["on_screen"]] for note in notes]}
    return ai.ask([ai.text(CHECK_MATCH), ai.text(json.dumps(question, ensure_ascii=False))], Match).match
