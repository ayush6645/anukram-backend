from uuid import UUID

from fastapi import APIRouter, HTTPException, Request

from schemas.notes import NewNote, Note, NoteText
from services import notes

router = APIRouter(prefix="/notes")


@router.post("", status_code=201)
def add(note: NewNote, request: Request) -> dict[str, UUID]:
    note_id = notes.add(request.state.user_id, note)
    if not note_id:
        raise HTTPException(404, "This lesson does not exist.")
    return {"note_id": note_id}


@router.get("")
def my_notes(request: Request, lesson_id: UUID | None = None) -> list[Note]:
    return notes.find_all(request.state.user_id, lesson_id)


@router.patch("/{note_id}", status_code=204)
def change(note_id: UUID, note: NoteText, request: Request) -> None:
    if not notes.change(request.state.user_id, note_id, note.body):
        raise HTTPException(404, "This note does not exist.")


@router.delete("/{note_id}", status_code=204)
def delete(note_id: UUID, request: Request) -> None:
    if not notes.delete(request.state.user_id, note_id):
        raise HTTPException(404, "This note does not exist.")
