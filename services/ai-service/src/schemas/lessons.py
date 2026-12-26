from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class Lesson(BaseModel):
    """What the user is learning, sent by the lesson page."""

    topic: Title
    title: Title
    goal: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
    level: Literal["new", "some", "confident"]
    language: Annotated[str, Field(pattern=r"^[a-z]{2}$")]  # en, hi


class Match(BaseModel):
    """How well a video teaches a lesson, as the AI judges it."""

    match: int = Field(ge=0, le=100)


class LessonVideo(BaseModel):
    youtube_id: str
    title: str
    match: int | None  # empty: not checked, because a better one was found first
    liked: bool | None  # empty: no feedback yet
    comment: str | None


class Feedback(BaseModel):
    """What the user thinks of a suggested video. Only for us."""

    liked: bool  # false is a dislike
    comment: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] = ""
