from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from schemas.videos import Time


class Choice(BaseModel):
    chosen: int = Field(ge=0, le=2)  # 0 is the first choice


class Question(BaseModel):
    """What the user gets. The last three stay empty until the user has answered."""

    id: UUID
    question: str
    choices: list[str]
    at_second: int
    chosen: int | None
    right_choice: int | None
    why: str | None


class Quiz(BaseModel):
    id: UUID
    questions: list[Question]


class QuizScore(BaseModel):
    lesson_id: UUID
    youtube_id: str
    created_at: datetime
    questions: int
    answered: int
    right: int


class WrittenQuestion(BaseModel):
    """What the AI writes. We mix the choices ourselves, because the AI likes to put the right one first."""

    question: str
    right: str
    wrong_1: str
    wrong_2: str
    why: str
    time: Time


class Written(BaseModel):
    questions: list[WrittenQuestion]


class Solved(BaseModel):
    """What a second AI call answers, without seeing which choice should be right."""

    answers: list[int]  # 1, 2 or 3; and 0 when not exactly one choice is right
