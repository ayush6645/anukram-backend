from pathlib import Path
from uuid import UUID

from database import transaction
from repositories import questions
from repositories.lessons import is_suggested
from repositories.videos import find_notes
from schemas.questions import Answer, Check, PastQuestion, Reply, Understood
from services import ai, videos
from services.daily_limit import use_ai

PROMPTS = Path(__file__).parent.parent / "prompts"
ANSWER_QUESTION = (PROMPTS / "answer_question.md").read_text(encoding="utf-8")
UNDERSTAND_QUESTION = (PROMPTS / "understand_question.md").read_text(encoding="utf-8")
CHECK_ANSWER = (PROMPTS / "check_answer.md").read_text(encoding="utf-8")
NOT_COVERED = Answer(answer=None, moments=[])
SHOWN = 50  # past questions on the page
REMEMBERED = 10  # past questions the AI reads before it answers


def chat(user_id: UUID, lesson_id: UUID) -> list[PastQuestion]:
    with transaction(user_id) as db:
        return [PastQuestion(**past) for past in questions.find_last(db, lesson_id, SHOWN)]


def answer(user_id: UUID, lesson_id: UUID, youtube_id: str, question: str) -> Answer | None:
    """Gives nothing when this video was not suggested to the user for this lesson."""
    with transaction(user_id) as db:
        if not is_suggested(db, lesson_id, youtube_id):
            return None
    video_id = videos.read(user_id, youtube_id)
    use_ai(user_id)
    with transaction(user_id) as db:
        notes = find_notes(db, video_id)
        past = questions.find_last(db, lesson_id, REMEMBERED)
    found = find_answer(youtube_id, notes, past, question)
    with transaction(user_id) as db:
        questions.add(db, lesson_id, youtube_id, question, found.answer, found.moments)
    return found


def find_answer(youtube_id: str, notes: list[dict], past: list[dict], question: str) -> Answer:
    if past:
        understood = understand(past, question)
        if understood.from_chat:
            return Answer(answer=understood.from_chat, moments=[])
        question = understood.question
    return from_notes(notes, question) or from_video(youtube_id, notes, question) or NOT_COVERED


def understand(past: list[dict], question: str) -> Understood:
    """The chat only explains the question. The answer still has to come from the video."""
    said = [{"question": one["question"], "answer": one["answer"]} for one in past]
    return ai.ask([ai.text(UNDERSTAND_QUESTION), ai.data(chat=said, new_question=question)], Understood)


def from_notes(notes: list[dict], question: str) -> Answer | None:
    """Cheap, so it comes first. Gives nothing when the notes do not support the answer."""
    seconds = {note["at_second"] for note in notes}
    source = videos.as_data(notes)
    found = ask(source, question, seconds)
    if not found:
        return None
    check = ai.ask([ai.text(CHECK_ANSWER), source, ai.data(question=question, answer=found.answer)], Check)
    return found if check.is_supported else None


def from_video(youtube_id: str, notes: list[dict], question: str) -> Answer | None:
    """Costs about 25 times more than the notes, but the AI sees and hears everything."""
    end = notes[-1]["at_second"] + videos.NOTE_SECONDS
    return ask(ai.video(youtube_id), question, range(end))


def ask(source: dict, question: str, seconds: set[int] | range) -> Answer | None:
    """An answer counts only with a moment that exists, so that the user can always look for themselves."""
    reply = ai.ask([source, ai.text(ANSWER_QUESTION), ai.data(question=question)], Reply)
    moments = [moment for moment in map(videos.seconds, reply.times) if moment in seconds]
    return Answer(answer=reply.answer, moments=moments) if reply.is_in_video and moments else None
