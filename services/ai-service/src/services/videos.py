from pathlib import Path
from uuid import UUID

from httpx2 import HTTPStatusError

from database import transaction
from repositories import videos
from schemas.videos import VideoNotes
from services import ai
from services.daily_limit import use_ai

READ_VIDEO = (Path(__file__).parent.parent / "prompts" / "read_video.md").read_text(encoding="utf-8")
NOTE_SECONDS = 30  # the prompt asks for one note for each half minute


def read(user_id: UUID, youtube_id: str) -> UUID:
    """The AI reads each video only once. A second click waits for the first, then gets the same video."""
    with transaction(user_id) as db:
        video_id = videos.find(db, youtube_id)
    if video_id:
        return video_id
    use_ai(user_id)
    with transaction(user_id) as db:
        video_id = videos.add(db, youtube_id)
        if not video_id:
            return videos.find(db, youtube_id)
        reply = ai.ask([ai.video(youtube_id), ai.text(READ_VIDEO)], VideoNotes)
        videos.set_language(db, video_id, reply.language)
        videos.add_notes(db, video_id, [(seconds(note.time), note.said, note.on_screen) for note in reply.notes])
        return video_id


def as_data(notes: list[dict]) -> dict:
    """The notes for the AI, each with its time."""
    return ai.data(notes=[[clock(note["at_second"]), note["said"], note["on_screen"]] for note in notes])


def is_private(error: Exception) -> bool:
    """Google answers 403 for a private or missing video."""
    return isinstance(error, HTTPStatusError) and error.response.status_code == 403


def seconds(time: str) -> int:
    """02:14 is 134."""
    total = 0
    for part in time.split(":"):
        total = total * 60 + int(part)
    return total


def clock(seconds: int) -> str:
    """134 is 02:14, and 3725 is 1:02:05."""
    minutes, rest = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}:{minutes:02}:{rest:02}" if hours else f"{minutes:02}:{rest:02}"
