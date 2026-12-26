from typing import Annotated

from pydantic import BaseModel, StringConstraints

from schemas.videos import Time


class Question(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class Answer(BaseModel):
    """What the user gets."""

    answer: str | None  # empty: the video does not cover it
    moments: list[int]  # seconds in the video, to jump to


class PastQuestion(Answer):
    youtube_id: str
    question: str


class Understood(BaseModel):
    """The new question after the AI has read the chat."""

    question: str
    from_chat: str  # empty: the video has to answer


class Reply(BaseModel):
    """What the AI says."""

    is_in_video: bool
    answer: str
    times: list[Time]


class Check(BaseModel):
    problem: str  # written first, so that the AI looks for one before it decides
    is_supported: bool
