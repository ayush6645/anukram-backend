from pydantic import BaseModel, Field

from schemas.videos import Time


class Point(BaseModel):
    point: str
    at_second: int


class Summary(BaseModel):
    """What the user gets."""

    paragraphs: list[str]
    points: list[Point]


class WrittenPoint(BaseModel):
    point: str
    time: Time


class Written(BaseModel):
    """What the AI writes."""

    paragraphs: list[str] = Field(min_length=1)
    points: list[WrittenPoint]
