from uuid import UUID

from config import settings
from database import transaction
from repositories import daily_uses


class DailyLimitError(Exception):
    """This user has used up today's AI. Opening what is already written still works."""


def use_ai(user_id: UUID) -> None:
    """Call it before each job that costs us something, and never inside another transaction."""
    with transaction(user_id) as db:
        if not daily_uses.add(db, settings.daily_ai_uses):
            raise DailyLimitError
