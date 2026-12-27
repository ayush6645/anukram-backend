"""Saves real answers of our AI for "Try the demo" on the website. Start the services and the website first.

Run: services/ai-service/.venv/Scripts/python.exe try/record_demo.py
"""

import json
import secrets
import time
from pathlib import Path
from uuid import uuid4

from httpx2 import Client

WEBSITE = "http://localhost:3400"
FILE = Path(__file__).parent.parent.parent / "anukram-web" / "app" / "services" / "demo" / "answers.json"
ANSWERS = {"topic": "SQL for a data job", "level": "new", "weeks": 2, "minutes_per_day": 25, "study_days": [1, 2, 3, 4, 5, 6], "video_language": "en"}
QUESTIONS = ["Explain it with a simple example", "What are the most important points?", "What do people get wrong here?"]
TRIES = 6
GOOD_MATCH = 70
MOST_LESSONS = 7  # each lesson costs one of our 100 YouTube searches a day

website = Client(base_url=f"{WEBSITE}/api/", headers={"Origin": WEBSITE}, timeout=600, trust_env=False)


def call(method: str, path: str, body: dict | None = None) -> dict | list | None:
    """Tries again when the AI is busy."""
    for wait in range(TRIES):
        answer = website.request(method, path, json=body)
        if answer.status_code < 429:
            break
        time.sleep(10 * (wait + 1))
    print(answer.status_code, method, path, flush=True)
    answer.raise_for_status()
    if "set-cookie" in answer.headers:  # only browsers send a secure cookie to localhost by themselves
        website.headers["Cookie"] = answer.headers["set-cookie"].split(";")[0]
    return answer.json() if answer.content else None


def record_quiz(path: str) -> list[dict]:
    """Answers each question once, because only then we learn the right answer."""
    questions = call("POST", f"{path}/quiz")["questions"]
    checked = [call("PUT", f"ai/quizzes/questions/{question['id']}", {"chosen": 0}) for question in questions]
    return [{key: value for key, value in question.items() if key != "chosen"} for question in checked]


def record_video(lesson: dict, video: dict, number: int) -> dict:
    path = f"ai/lessons/{lesson['lesson_id']}/videos/{video['youtube_id']}"
    return {
        "youtube_id": video["youtube_id"],
        "title": f"{lesson['title']}, video {number}",  # YouTube lets us keep its titles only 30 days, so we write our own
        "match": video["match"],
        "summary": call("POST", f"{path}/summary"),
        "answers": {words: call("POST", f"{path}/questions", {"question": words}) for words in QUESTIONS},
        "quiz": record_quiz(path),
    }


def find_lesson(lessons: list[dict]) -> tuple[dict, list[dict]]:
    """The first lesson for which the AI finds a good video."""
    for lesson in lessons[:MOST_LESSONS]:
        path = f"ai/lessons/{lesson['lesson_id']}/videos"
        about = {"topic": ANSWERS["topic"], "title": lesson["title"], "goal": lesson["goal"], "level": ANSWERS["level"], "language": ANSWERS["video_language"]}
        call("POST", path, about)
        for _ in range(3):  # one slow answer of the AI leaves videos unchecked, the next try goes on from there
            videos = [video for video in call("POST", f"{path}/check", about) if video["match"] is not None]
            if videos:
                break
        print(lesson["day_number"], lesson["title"], [(video["youtube_id"], video["title"], video["match"]) for video in videos], flush=True)
        good = [video for video in videos if video["match"] >= GOOD_MATCH]
        if good:
            return lesson, good
    raise SystemExit("No lesson has a good video. Run it again for another plan.")


name = f"demo-record-{secrets.token_hex(4)}"
call("POST", "identity/sign-up", {"name": "Demo", "email": f"{name}@example.com", "password": secrets.token_urlsafe(16)})
lessons = ANSWERS["weeks"] * len(ANSWERS["study_days"])
plan = call("POST", "ai/plans", {"topic": ANSWERS["topic"], "level": ANSWERS["level"], "lessons": lessons, "minutes": ANSWERS["minutes_per_day"]})
modules = [
    {"title": module["title"], "lessons": [{"title": x["title"], "goal": x["goal"], "minutes": ANSWERS["minutes_per_day"]} for x in module["lessons"]]}
    for module in plan["modules"]
]
saved = call("POST", "learning/plans", {**ANSWERS, "title": plan["title"], "modules": modules, "start_date": time.strftime("%Y-%m-%d"), "request_key": str(uuid4())})
lesson, videos = find_lesson(call("GET", f"learning/plans/{saved['plan_id']}")["lessons"])
recorded = [record_video(lesson, video, number) for number, video in enumerate(videos, 1)]
FILE.write_text(json.dumps({"answers": ANSWERS, "plan": plan, "lesson": lesson["title"], "videos": recorded}, ensure_ascii=False, indent=1), "utf-8")
print("saved", FILE)
