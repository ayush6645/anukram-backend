from ipaddress import IPv4Network, IPv6Network
from uuid import UUID

from psycopg import Connection


def add_user(db: Connection, name: str, email: str, password_hash: str) -> dict | None:
    """Gives nothing when the email already has an account."""
    return db.execute(
        "insert into identity.users (name, email, password_hash) values (%s, %s, %s)"
        " on conflict (email) do nothing returning id",
        (name, email, password_hash),
    ).fetchone()


def count_users(db: Connection) -> int:
    """Sign-ups wait for each other from here on, so that two cannot take the last place."""
    db.execute("lock table identity.users in share row exclusive mode")
    return db.execute("select count(*) from identity.users").fetchone()["count"]


def find_user(db: Connection, email: str) -> dict | None:
    return db.execute("select id, password_hash from identity.users where email = %s", (email,)).fetchone()


def count_try(db: Connection, email: str, wait_minutes: int) -> int:
    """Gives the number of tries, this one included. Tries for one email wait for each other."""
    db.execute(
        "delete from identity.sign_in_tries where created_at < now() - make_interval(mins => %s)",
        (wait_minutes,),
    )
    row = db.execute(
        "insert into identity.sign_in_tries as saved (email) values (%s)"
        " on conflict (email) do update set tries = saved.tries + 1 returning tries",
        (email,),
    ).fetchone()
    return row["tries"]


def count_visitor_try(db: Connection, network: IPv4Network | IPv6Network, wait_minutes: int) -> int:
    """Like count_try, but for one internet connection. Old addresses are not kept."""
    db.execute(
        "delete from identity.visitor_tries where created_at < now() - make_interval(mins => %s)",
        (wait_minutes,),
    )
    row = db.execute(
        "insert into identity.visitor_tries as saved (network) values (%s)"
        " on conflict (network) do update set tries = saved.tries + 1 returning tries",
        (network,),
    ).fetchone()
    return row["tries"]


def forget_tries(db: Connection, email: str) -> None:
    db.execute("delete from identity.sign_in_tries where email = %s", (email,))


def add_session(db: Connection, user_id: UUID, token_hash: str, days: int) -> None:
    db.execute(
        "insert into identity.sessions (user_id, token_hash, expires_at)"
        " values (%s, %s, now() + make_interval(days => %s))",
        (user_id, token_hash, days),
    )


def find_signed_in_user(db: Connection, token_hash: str) -> dict | None:
    return db.execute(
        "select user_id, name, email from identity.active_sessions where token_hash = %s", (token_hash,)
    ).fetchone()


def delete_session(db: Connection, token_hash: str) -> None:
    db.execute("delete from identity.sessions where token_hash = %s", (token_hash,))
