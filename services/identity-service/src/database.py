from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from config import settings

# "with pool.connection() as db:" is one transaction: everything in it is saved, or nothing is.
pool = ConnectionPool(
    settings.database_url.get_secret_value(),
    kwargs={"row_factory": dict_row},
    check=ConnectionPool.check_connection,  # so a database restart does not break the next request
    min_size=1,  # opens more only when needed, so that the service starts fast
    open=False,
)
