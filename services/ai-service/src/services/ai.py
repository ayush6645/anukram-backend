import json
import time

from httpx2 import Client
from pydantic import BaseModel

from config import settings

BUSY = (429, 503)  # too many requests, or Google is busy
WAITS = (5, 10, 20)  # seconds before each new try

client = Client(
    base_url="https://generativelanguage.googleapis.com/v1beta/",
    headers={"x-goog-api-key": settings.gemini_api_key.get_secret_value(), "Api-Revision": "2026-05-20"},
    timeout=120,
)


def text(words: str) -> dict:
    return {"type": "text", "text": words}


def data(**values: object) -> dict:
    return text(json.dumps(values, ensure_ascii=False))


def video(youtube_id: str) -> dict:
    return {"type": "video", "uri": f"https://www.youtube.com/watch?v={youtube_id}"}


def ask[Shape: BaseModel](parts: list[dict], shape: type[Shape]) -> Shape:
    """Gives a reply in the asked shape. Any other reply is an error."""
    question = {
        "model": settings.gemini_model,
        "input": parts,
        "response_format": {"type": "text", "mime_type": "application/json", "schema": shape.model_json_schema()},
    }
    reply = client.post("interactions", json=question)
    for wait in WAITS:
        if reply.status_code not in BUSY:
            break
        time.sleep(wait)
        reply = client.post("interactions", json=question)
    return shape.model_validate_json(words(reply.raise_for_status().json()))


def words(reply: dict) -> str:
    steps = [step for step in reply.get("steps", []) if step["type"] == "model_output"]
    return "".join(part["text"] for step in steps for part in step["content"] if part["type"] == "text")
