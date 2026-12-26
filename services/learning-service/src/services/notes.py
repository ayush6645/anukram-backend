from uuid import UUID

from database import transaction
from repositories import notes
from schemas.notes import NewNote


def add(user_id: UUID, note: NewNote) -> UUID | None:
    with transaction(user_id) as db:
        return notes.add(db, note)


def find_all(user_id: UUID, lesson_id: UUID | None) -> list[dict]:
    with transaction(user_id) as db:
        return notes.find_all(db, lesson_id)


def change(user_id: UUID, note_id: UUID, body: str) -> bool:
    with transaction(user_id) as db:
        return notes.change(db, note_id, body)


def delete(user_id: UUID, note_id: UUID) -> bool:
    with transaction(user_id) as db:
        return notes.delete(db, note_id)
