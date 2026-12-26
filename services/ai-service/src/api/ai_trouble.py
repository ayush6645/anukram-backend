import logging
from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import HTTPException
from httpx2 import HTTPError

from services.videos import is_private

log = logging.getLogger("uvicorn.error")


@contextmanager
def ai_trouble(youtube_id: str, job: str) -> Iterator[None]:
    """Turns trouble with the AI into words for the user. The job is what it was doing, like "read this video"."""
    try:
        yield
    except (HTTPError, ValueError) as error:
        if is_private(error):
            raise HTTPException(404, "This video is private or does not exist.")
        log.warning("The AI could not %s (%s): %s", job, youtube_id, error)
        raise HTTPException(503, f"The AI cannot {job} right now. Try again in a minute.")
