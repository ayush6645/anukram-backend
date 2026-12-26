from datetime import date
from uuid import UUID

from psycopg import Connection

from schemas.plans import NewLesson, NewPlan


def add_plan(db: Connection, plan: NewPlan) -> UUID | None:
    """The database fills in the owner itself: the signed-in user. Gives nothing when the key was already used."""
    row = db.execute(
        "insert into learning.plans"
        " (topic, title, level, weeks, minutes_per_day, study_days, start_date, video_language, request_key, status)"
        " values (%(topic)s, %(title)s, %(level)s, %(weeks)s, %(minutes_per_day)s,"
        " %(study_days)s, %(start_date)s, %(video_language)s, %(request_key)s, 'draft')"
        " on conflict (user_id, request_key) do nothing returning id",
        plan.model_dump(),
    ).fetchone()
    return row and row["id"]


def find_saved(db: Connection, request_key: UUID) -> UUID:
    row = db.execute("select id from learning.plans where request_key = %s", (request_key,)).fetchone()
    return row["id"]


def add_module(db: Connection, plan_id: UUID, position: int, title: str) -> UUID:
    row = db.execute(
        "insert into learning.modules (plan_id, position, title) values (%s, %s, %s) returning id",
        (plan_id, position, title),
    ).fetchone()
    return row["id"]


def add_lessons(db: Connection, module_id: UUID, lessons: list[NewLesson]) -> None:
    rows = [
        (module_id, position, lesson.title, lesson.goal, lesson.minutes)
        for position, lesson in enumerate(lessons, start=1)
    ]
    db.cursor().executemany(
        "insert into learning.lessons (module_id, position, title, goal, minutes)"
        " values (%s, %s, %s, %s, %s)",
        rows,
    )


def rename(db: Connection, plan_id: UUID, title: str) -> bool:
    return db.execute("update learning.plans set title = %s where id = %s", (title, plan_id)).rowcount == 1


def delete(db: Connection, plan_id: UUID) -> bool:
    """The database also deletes its modules, lessons and notes."""
    return db.execute("delete from learning.plans where id = %s", (plan_id,)).rowcount == 1


def start(db: Connection, plan_id: UUID, start_date: date) -> dict | None:
    """Only a draft can start. A second click waits here for the first, then gets nothing."""
    return db.execute(
        "update learning.plans set status = 'active', start_date = %s"
        " where id = %s and status = 'draft' returning study_days",
        (start_date, plan_id),
    ).fetchone()


def set_dates(db: Connection, dates: list[tuple[date, UUID]]) -> None:
    db.cursor().executemany("update learning.lessons set study_date = %s where id = %s", dates)


def lock_started(db: Connection, plan_id: UUID) -> bool:
    """Clicks on the same plan wait for each other. Gives False when the plan has not started."""
    return bool(db.execute(
        "select id from learning.plans where id = %s and status in ('active', 'finished') for update",
        (plan_id,),
    ).fetchone())


def set_done(db: Connection, plan_id: UUID, lesson_id: UUID, done: bool) -> bool:
    """A second click keeps the first time. Gives False when the plan has no such lesson."""
    return db.execute(
        "update learning.lessons set done_at = case when %s then coalesce(done_at, now()) end"
        " where id = %s and module_id in (select id from learning.modules where plan_id = %s)",
        (done, lesson_id, plan_id),
    ).rowcount == 1


def update_status(db: Connection, plan_id: UUID) -> None:
    """A plan is finished when no lesson is left."""
    db.execute(
        "update learning.plans set status = case when exists"
        " (select from learning.plan_lessons where plan_id = %(id)s and done_at is null)"
        " then 'active' else 'finished' end where id = %(id)s",
        {"id": plan_id},
    )


def find_all(db: Connection) -> list[dict]:
    return db.execute(
        "select id as plan_id, title, status from learning.plans order by created_at desc"
    ).fetchall()


def find(db: Connection, plan_id: UUID) -> dict | None:
    return db.execute(
        "select id as plan_id, title, status, topic, level, weeks, minutes_per_day,"
        " study_days, start_date, video_language from learning.plans where id = %s",
        (plan_id,),
    ).fetchone()


def find_lessons(db: Connection, plan_id: UUID) -> list[dict]:
    return db.execute(
        "select lesson_id, day_number, module_position, module_title, lesson_title as title,"
        " goal, minutes, study_date, done_at from learning.plan_lessons where plan_id = %s order by day_number",
        (plan_id,),
    ).fetchall()
