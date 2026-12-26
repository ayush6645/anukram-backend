import random
from pathlib import Path
from uuid import UUID

from database import transaction
from repositories import lessons, quizzes
from repositories.videos import find_notes
from schemas.quizzes import Solved, Written, WrittenQuestion
from services import ai, videos
from services.daily_limit import use_ai

PROMPTS = Path(__file__).parent.parent / "prompts"
WRITE_QUIZ = (PROMPTS / "write_quiz.md").read_text(encoding="utf-8")
SOLVE_QUIZ = (PROMPTS / "solve_quiz.md").read_text(encoding="utf-8")
QUESTIONS = 3  # the AI writes 5, and we keep the first good ones


def open_quiz(user_id: UUID, lesson_id: UUID, youtube_id: str) -> dict | None:
    """Written once. Gives nothing when this video was not suggested to the user for this lesson."""
    with transaction(user_id) as db:
        quiz = quizzes.find(db, lesson_id, youtube_id)
        if quiz or not lessons.is_suggested(db, lesson_id, youtube_id):
            return quiz
    video_id = videos.read(user_id, youtube_id)
    use_ai(user_id)
    with transaction(user_id) as db:
        lessons.lock(db, lesson_id)  # a second click waits here, then gets the same quiz
        if not quizzes.find(db, lesson_id, youtube_id):
            quizzes.add(db, lesson_id, youtube_id, write(find_notes(db, video_id)))
        return quizzes.find(db, lesson_id, youtube_id)


def write(notes: list[dict]) -> list[dict]:
    source = videos.as_data(notes)
    written = ai.ask([ai.text(WRITE_QUIZ), source, ai.data(language=notes[0]["language"])], Written)
    seconds = {note["at_second"] for note in notes}
    questions = [question for question in map(mix, written.questions) if is_usable(question, seconds)]
    good = keep_solved(source, questions)[:QUESTIONS]
    if not good:
        raise ValueError("no question passed the check")
    return good


def mix(written: WrittenQuestion) -> dict:
    choices = random.sample([written.right, written.wrong_1, written.wrong_2], 3)
    return {
        "question": written.question,
        "choices": choices,
        "right_choice": choices.index(written.right),
        "why": written.why,
        "at_second": videos.seconds(written.time),
    }


def is_usable(question: dict, seconds: set[int]) -> bool:
    """Three different choices, and a moment that exists."""
    return len(set(question["choices"])) == 3 and question["at_second"] in seconds


def keep_solved(source: dict, questions: list[dict]) -> list[dict]:
    """A second AI call takes the quiz. A question stays only when it finds the same answer."""
    if not questions:
        return []
    quiz = ai.data(questions=[{"question": question["question"], "choices": question["choices"]} for question in questions])
    answers = ai.ask([ai.text(SOLVE_QUIZ), source, quiz], Solved).answers
    return [question for question, answer in zip(questions, answers, strict=True) if answer == question["right_choice"] + 1]
