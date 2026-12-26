import unicodedata
from pathlib import Path
from uuid import UUID

from database import transaction
from repositories.lessons import is_suggested
from repositories.videos import find_notes, find_summary, has_summary, save_summary
from schemas.summaries import Written
from services import ai, videos
from services.daily_limit import use_ai

WRITE_SUMMARY = (Path(__file__).parent.parent / "prompts" / "write_summary.md").read_text(encoding="utf-8")
LANGUAGES = {"en": "English", "hi": "हिन्दी", "mr": "मराठी", "ta": "தமிழ்", "te": "తెలుగు"}


def open_summary(user_id: UUID, lesson_id: UUID, youtube_id: str) -> dict | None:
    """Written once. Gives nothing when this video was not suggested to the user for this lesson."""
    with transaction(user_id) as db:
        if not is_suggested(db, lesson_id, youtube_id):
            return None
    video_id = videos.read(user_id, youtube_id)
    with transaction(user_id) as db:
        is_written = has_summary(db, video_id)
    if not is_written:
        use_ai(user_id)
    with transaction(user_id) as db:
        summary = find_summary(db, video_id)  # a second click waits here, then gets the same summary
        if not summary:
            summary = write(find_notes(db, video_id))
            save_summary(db, video_id, summary)
        return summary


def write(notes: list[dict]) -> dict:
    language = LANGUAGES.get(notes[0]["language"], notes[0]["language"])
    written = ai.ask([ai.text(WRITE_SUMMARY), videos.as_data(notes), ai.text(in_language(language))], Written)
    moments = {note["at_second"] for note in notes}
    points = [{"point": point.point, "at_second": videos.seconds(point.time)} for point in written.points]
    points = [point for point in points if point["at_second"] in moments]
    if not points:
        raise ValueError("no point has a moment that exists")
    if not all(has_letters_of(language, words) for words in [*written.paragraphs, *(point["point"] for point in points)]):
        raise ValueError("the summary is in another language")
    return {"paragraphs": written.paragraphs, "points": points}


def in_language(language: str) -> str:
    """Said last, because the notes are in English and the AI likes to stay in it."""
    return f"Write every paragraph and every point in {language}, in the letters of {language}. The notes are in English: translate."


def has_letters_of(language: str, words: str) -> bool:
    """हिन्दी needs DEVANAGARI letters. English words in between are fine."""
    letters = unicodedata.name(language[0]).split()[0]
    return any(unicodedata.name(letter, "").startswith(letters) for letter in words)
