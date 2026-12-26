import logging
from collections.abc import Callable
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from httpx2 import HTTPError

from schemas.lessons import Lesson, LessonVideo
from services import lessons

router = APIRouter(prefix="/lessons")
log = logging.getLogger("uvicorn.error")


@router.post("/{lesson_id}/videos")
def find_videos(lesson_id: UUID, lesson: Lesson, request: Request) -> list[LessonVideo]:
    """The page shows the first one at once. The user can switch to the others."""
    return answer(lessons.find_videos, request, lesson_id, lesson)


@router.post("/{lesson_id}/videos/check")
def check_videos(lesson_id: UUID, lesson: Lesson, request: Request) -> list[LessonVideo]:
    """The page calls this next, while the user already sees a video."""
    return answer(lessons.check_videos, request, lesson_id, lesson)


def answer(action: Callable, request: Request, lesson_id: UUID, lesson: Lesson) -> list[dict]:
    try:
        return action(request.state.user_id, lesson_id, lesson)
    except HTTPError as error:
        log.warning("YouTube could not search: %s", error)
        raise HTTPException(503, "We cannot search YouTube right now. Try again later.")
