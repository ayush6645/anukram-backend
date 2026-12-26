from uuid import UUID

from fastapi import APIRouter, HTTPException, Request

from database import transaction
from repositories import feedback
from schemas.lessons import Feedback
from schemas.videos import YouTubeId
from services.feedback import judge_comment

router = APIRouter(prefix="/lessons/{lesson_id}/videos/{youtube_id}/feedback")


@router.put("", status_code=204)
def save(lesson_id: UUID, youtube_id: YouTubeId, new: Feedback, request: Request) -> None:
    user_id = request.state.user_id
    with transaction(user_id) as db:
        if not feedback.save(db, lesson_id, youtube_id, new.liked, new.comment):
            raise HTTPException(404, "This video was not suggested for this lesson.")
    if new.comment:
        judge_comment(user_id, lesson_id, youtube_id, new.comment)  # before the answer: after it, Google Cloud may stop us


@router.delete("", status_code=204)
def take_back(lesson_id: UUID, youtube_id: YouTubeId, request: Request) -> None:
    with transaction(request.state.user_id) as db:
        feedback.delete(db, lesson_id, youtube_id)
