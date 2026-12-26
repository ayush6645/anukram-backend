from uuid import UUID

from fastapi import APIRouter, HTTPException, Request

from api.ai_trouble import ai_trouble
from schemas.questions import Answer, PastQuestion, Question
from schemas.videos import YouTubeId
from services import questions

router = APIRouter(prefix="/lessons/{lesson_id}")


@router.get("/questions")
def chat(lesson_id: UUID, request: Request) -> list[PastQuestion]:
    return questions.chat(request.state.user_id, lesson_id)


@router.post("/videos/{youtube_id}/questions")
def ask(lesson_id: UUID, youtube_id: YouTubeId, asked: Question, request: Request) -> Answer:
    with ai_trouble(youtube_id, "answer"):
        answer = questions.answer(request.state.user_id, lesson_id, youtube_id, asked.question)
    if not answer:
        raise HTTPException(404, "This video was not suggested for this lesson.")
    return answer
