from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Goal = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]


class Wish(BaseModel):
    """What the user chose on "Create a plan"."""

    topic: Title
    level: Literal["new", "some", "confident"]
    minutes: int = Field(ge=10, le=180)  # for each lesson
    lessons: int = Field(ge=1, le=182)  # 26 weeks with 7 study days


class Lesson(BaseModel):
    title: Title
    goal: Goal


class Module(BaseModel):
    title: Title
    lessons: list[Lesson] = Field(min_length=1, max_length=50)


class Plan(BaseModel):
    title: Title
    modules: list[Module] = Field(min_length=1, max_length=26)


class Reply(BaseModel):
    """What the AI says. Google refuses more limits than this, so Plan checks the rest."""

    can_teach: bool
    title: str
    modules: list[Module]
