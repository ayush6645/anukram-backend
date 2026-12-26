from uuid import UUID

from fastapi import APIRouter, HTTPException, Request

from api.ai_trouble import ai_trouble
from database import transaction
from repositories import quizzes as saved
from schemas.quizzes import Choice, Question, Quiz, QuizScore
from schemas.videos import YouTubeId
from services import quizzes

router = APIRouter()


@router.post("/lessons/{lesson_id}/videos/{youtube_id}/quiz")
def open_quiz(lesson_id: UUID, youtube_id: YouTubeId, request: Request) -> Quiz:
    """The first time the AI writes it. After that it is the same quiz, with the answers given so far."""
    with ai_trouble(youtube_id, "write this quiz"):
        quiz = quizzes.open_quiz(request.state.user_id, lesson_id, youtube_id)
    if not quiz:
        raise HTTPException(404, "This video was not suggested for this lesson.")
    return quiz


@router.get("/quizzes")
def list_scores(request: Request) -> list[QuizScore]:
    with transaction(request.state.user_id) as db:
        return saved.find_scores(db)


@router.put("/quizzes/questions/{question_id}")
def answer(question_id: UUID, choice: Choice, request: Request) -> Question:
    with transaction(request.state.user_id) as db:
        question = saved.answer(db, question_id, choice.chosen)
    if not question:
        raise HTTPException(404, "This question does not exist.")
    return question


@router.delete("/quizzes/{quiz_id}/answers", status_code=204)
def try_again(quiz_id: UUID, request: Request) -> None:
    with transaction(request.state.user_id) as db:
        saved.delete_answers(db, quiz_id)
