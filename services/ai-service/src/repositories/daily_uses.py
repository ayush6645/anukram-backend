from psycopg import Connection


def add(db: Connection, limit: int) -> bool:
    """False when the user has nothing left today. Requests at the same moment wait for each other."""
    return bool(db.execute(
        "insert into ai.daily_uses as saved default values on conflict (user_id, day)"
        " do update set uses = saved.uses + 1 where saved.uses < %s returning uses",
        (limit,),
    ).rowcount)
