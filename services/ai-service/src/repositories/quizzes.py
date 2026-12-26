from uuid import UUID

from psycopg import Connection

# The right answer leaves the database only after the user has answered.
QUESTION = (
    "id, question, choices, at_second, chosen,"
    " case when chosen is not null then right_choice end as right_choice,"
    " case when chosen is not null then why end as why"
)


def find(db: Connection, lesson_id: UUID, youtube_id: str) -> dict | None:
    quiz = db.execute(
        "select id from ai.quizzes where lesson_id = %s and youtube_id = %s", (lesson_id, youtube_id)
    ).fetchone()
    if not quiz:
        return None
    questions = db.execute(f"select {QUESTION} from ai.quiz_questions where quiz_id = %s order by position", (quiz["id"],))
    return quiz | {"questions": questions.fetchall()}


def find_scores(db: Connection) -> list[dict]:
    return db.execute(
        "select z.lesson_id, z.youtube_id, z.created_at, count(*) as questions, count(q.chosen) as answered,"
        " count(*) filter (where q.chosen = q.right_choice) as right"
        " from ai.quizzes z join ai.quiz_questions q on q.quiz_id = z.id group by z.id order by z.created_at desc"
    ).fetchall()


def add(db: Connection, lesson_id: UUID, youtube_id: str, questions: list[dict]) -> None:
    quiz = db.execute(
        "insert into ai.quizzes (lesson_id, youtube_id) values (%s, %s) returning id", (lesson_id, youtube_id)
    ).fetchone()
    db.cursor().executemany(
        "insert into ai.quiz_questions (quiz_id, position, question, choices, right_choice, why, at_second)"
        " values (%(quiz_id)s, %(position)s, %(question)s, %(choices)s, %(right_choice)s, %(why)s, %(at_second)s)",
        [question | {"quiz_id": quiz["id"], "position": position} for position, question in enumerate(questions, start=1)],
    )


def answer(db: Connection, question_id: UUID, chosen: int) -> dict | None:
    """The first answer counts. It cannot be changed after seeing the right one."""
    return db.execute(
        f"update ai.quiz_questions set chosen = coalesce(chosen, %s) where id = %s returning {QUESTION}",
        (chosen, question_id),
    ).fetchone()


def delete_answers(db: Connection, quiz_id: UUID) -> None:
    db.execute("update ai.quiz_questions set chosen = null where quiz_id = %s", (quiz_id,))
