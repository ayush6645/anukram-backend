from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Goal = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
Weekday = Annotated[int, Field(ge=1, le=7)]  # 1 is Monday
StartDate = Annotated[date, Field(lt=date(2100, 1, 1))]  # leaves room for the dates of all lessons


class NewLesson(BaseModel):
    title: Title
    goal: Goal  # what the user can do after it
    minutes: int = Field(ge=1, le=180)


class NewModule(BaseModel):
    title: Title
    lessons: list[NewLesson] = Field(min_length=1, max_length=50)


class Answers(BaseModel):
    """What the user chose on "Create a plan"."""

    topic: Title
    level: Literal["new", "some", "confident"]
    weeks: int = Field(ge=1, le=26)
    minutes_per_day: int = Field(ge=10, le=180)
    study_days: list[Weekday] = Field(min_length=1, max_length=7)
    start_date: StartDate
    video_language: Annotated[str, Field(pattern=r"^[a-z]{2}$")]  # like en or hi


class NewPlan(Answers):
    request_key: UUID  # made by the page, once for each new plan
    title: Title
    modules: list[NewModule] = Field(min_length=1, max_length=26)


class PlanStart(BaseModel):
    start_date: StartDate  # may differ from the first choice: a plan can wait before it starts


class PlanName(BaseModel):
    title: Title


class LessonMark(BaseModel):
    done: bool  # false takes it back


class PlanCard(BaseModel):
    """One plan in the list "My plans"."""

    plan_id: UUID
    title: str
    status: str


class Lesson(NewLesson):
    lesson_id: UUID
    day_number: int
    module_position: int
    module_title: str
    study_date: date | None  # empty until the plan starts
    done_at: datetime | None


class Plan(PlanCard, Answers):
    lessons: list[Lesson]
