from typing import Annotated

from pydantic import BaseModel, Field


YouTubeId = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{11}$")]  # never a whole address
Time = Annotated[str, Field(pattern=r"^(\d+:)?\d{1,2}:\d{2}$")]  # MM:SS or H:MM:SS


class VideoNote(BaseModel):
    """One part of a video, as the AI writes it."""

    time: Time
    said: str
    on_screen: str


class VideoNotes(BaseModel):
    language: Annotated[str, Field(pattern=r"^[a-z]{2,3}$")]  # spoken in the video
    notes: list[VideoNote] = Field(min_length=1)
