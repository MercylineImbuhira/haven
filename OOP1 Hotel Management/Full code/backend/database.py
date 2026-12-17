"""DatabaseManager: the single place that talks to MySQL."""
from contextlib import contextmanager

from utils import DatabaseError


class DatabaseManager:
    """Thin wrapper over a DB-API connection.

    The connection must be in autocommit mode; multi-statement units of work
    use ``with db.transaction():`` so they commit or roll back together.
    """

    def __init__(self, host="localhost", user="root", password="", database="hotel_db",
                 port=3306, connection=None, error_types=()):
        self.host, self.user, self.password = host, user, password
        self.database, self.port = database, port
        self._conn = connection
        self._error_types = tuple(error_types)
        self._tx_depth = 0

    # -- connection -------------------------------------------------------
    def connect(self):
        if self._conn is not None:
            return
        try:
            import mysql.connector
        except ImportError:
            raise DatabaseError(
                "mysql-connector-python is not installed. Run: pip install mysql-connector-python"
            ) from None
        self._error_types = (mysql.connector.Error,)
        try:
            self._conn = mysql.connector.connect(
                host=self.host, port=self.port, user=self.user, password=self.password,
                database=self.database, autocommit=True,
            )
        except mysql.connector.Error as exc:
            raise DatabaseError(f"Could not connect to MySQL: {exc}") from exc

    def close(self):
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    # -- queries ----------------------------------------------------------
    def query(self, sql, params=()):
        """Run a SELECT and return a list of dict rows."""
        self.connect()
        cur = self._conn.cursor()
        try:
            cur.execute(sql, tuple(params))
            cols = [c[0] for c in cur.description]
            return [dict(zip(cols, row)) for row in cur.fetchall()]
        except self._error_types as exc:
            raise DatabaseError(str(exc)) from exc
        finally:
            cur.close()

    def query_one(self, sql, params=()):
        rows = self.query(sql, params)
        return rows[0] if rows else None

    def execute(self, sql, params=()):
        """Run INSERT/UPDATE/DELETE and return the last inserted id."""
        self.connect()
        cur = self._conn.cursor()
        try:
            cur.execute(sql, tuple(params))
            return cur.lastrowid
        except self._error_types as exc:
            raise DatabaseError(str(exc)) from exc
        finally:
            cur.close()

    @contextmanager
    def transaction(self):
        """Group statements into one atomic unit (nested use joins the outer one)."""
        self.connect()
        if self._tx_depth:
            yield
            return
        self._conn.start_transaction()
        self._tx_depth = 1
        try:
            yield
            self._conn.commit()
        except BaseException:
            self._conn.rollback()
            raise
        finally:
            self._tx_depth = 0
