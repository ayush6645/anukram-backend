from uuid import UUID

from fastapi import APIRouter, HTTPException, Request

from api.ai_trouble import ai_trouble
from schemas.summaries import Summary
from schemas.videos import YouTubeId
from services import summaries

router = APIRouter()


@router.post("/lessons/{lesson_id}/videos/{youtube_id}/summary")
def open_summary(lesson_id: UUID, youtube_id: YouTubeId, request: Request) -> Summary:
    """The first time the AI writes it. After that it is the same summary."""
    with ai_trouble(youtube_id, "write this summary"):
        summary = summaries.open_summary(request.state.user_id, lesson_id, youtube_id)
    if not summary:
        raise HTTPException(404, "This video was not suggested for this lesson.")
    return summary
