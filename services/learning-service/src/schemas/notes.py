from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints

Body = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)]


class NoteText(BaseModel):
    body: Body


class NewNote(NoteText):
    lesson_id: UUID
    at_second: int | None = Field(None, ge=0, le=86400)  # the moment in the video; empty means the whole lesson


class Note(NewNote):
    note_id: UUID
    plan_id: UUID
    lesson_title: str
    day_number: int
    module_position: int
