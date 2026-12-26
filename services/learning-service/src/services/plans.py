from collections.abc import Iterator
from datetime import date, timedelta
from itertools import count
from uuid import UUID

from database import transaction
from repositories import plans
from schemas.plans import NewPlan


def save(user_id: UUID, plan: NewPlan) -> UUID:
    """Saves the whole plan or nothing. A second click gets the plan of the first."""
    with transaction(user_id) as db:
        plan_id = plans.add_plan(db, plan)
        if not plan_id:
            return plans.find_saved(db, plan.request_key)
        for position, module in enumerate(plan.modules, start=1):
            module_id = plans.add_module(db, plan_id, position, module.title)
            plans.add_lessons(db, module_id, module.lessons)
        return plan_id


def rename(user_id: UUID, plan_id: UUID, title: str) -> bool:
    with transaction(user_id) as db:
        return plans.rename(db, plan_id, title)


def delete(user_id: UUID, plan_id: UUID) -> bool:
    with transaction(user_id) as db:
        return plans.delete(db, plan_id)


def start(user_id: UUID, plan_id: UUID, start_date: date) -> dict | None:
    """Gives each lesson its date. A plan that has already started stays as it is."""
    with transaction(user_id) as db:
        plan = plans.start(db, plan_id, start_date)
        if plan:
            lessons = plans.find_lessons(db, plan_id)
            days = study_dates(start_date, plan["study_days"])
            plans.set_dates(db, [(day, lesson["lesson_id"]) for lesson, day in zip(lessons, days)])
    return find(user_id, plan_id)


def mark_lesson(user_id: UUID, plan_id: UUID, lesson_id: UUID, done: bool) -> dict | None:
    """The last lesson finishes the plan. Taking one back opens it again."""
    with transaction(user_id) as db:
        if not plans.lock_started(db, plan_id) or not plans.set_done(db, plan_id, lesson_id, done):
            return None
        plans.update_status(db, plan_id)
    return find(user_id, plan_id)


def study_dates(start_date: date, study_days: list[int]) -> Iterator[date]:
    """Every study day from the start date on, without an end."""
    for days in count():
        day = start_date + timedelta(days)
        if day.isoweekday() in study_days:
            yield day


def find_all(user_id: UUID) -> list[dict]:
    with transaction(user_id) as db:
        return plans.find_all(db)


def find(user_id: UUID, plan_id: UUID) -> dict | None:
    """Gives nothing when the plan does not exist or belongs to someone else."""
    with transaction(user_id) as db:
        plan = plans.find(db, plan_id)
        if plan:
            plan["lessons"] = plans.find_lessons(db, plan_id)
        return plan
