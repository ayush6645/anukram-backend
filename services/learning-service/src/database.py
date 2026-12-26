from collections.abc import Iterator
from contextlib import contextmanager
from uuid import UUID

from psycopg import Connection
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from config import settings

pool = ConnectionPool(
    settings.database_url.get_secret_value(),
    kwargs={"row_factory": dict_row},
    check=ConnectionPool.check_connection,  # so a database restart does not break the next request
    min_size=1,  # opens more only when needed, so that the service starts fast
    open=False,
)


@contextmanager
def transaction(user_id: UUID) -> Iterator[Connection]:
    """Everything in it is saved, or nothing is. The database opens only this user's rows."""
    with pool.connection() as db:
        db.execute("select set_config('app.user_id', %s, true)", (str(user_id),))
        yield db
