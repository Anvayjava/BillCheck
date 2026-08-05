from collections.abc import Generator

from sqlalchemy import event
from sqlmodel import Session, SQLModel, create_engine

from app.core.config import get_settings

settings = get_settings()
_is_sqlite = settings.database_url.startswith("sqlite")
# `timeout` makes sqlite3 retry (instead of immediately raising "database is
# locked") for up to 10s when a writer — e.g. a long-running bill sync — is
# already holding the lock a concurrent request needs.
_connect_args = {"check_same_thread": False, "timeout": 10} if _is_sqlite else {}
engine = create_engine(settings.database_url, connect_args=_connect_args)

if _is_sqlite:

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragmas(dbapi_connection, _) -> None:
        # WAL lets readers and the writer proceed concurrently instead of
        # blocking each other, which is what "database is locked" actually
        # was — one connection's writes serialized against another's.
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA busy_timeout=10000")
        cursor.close()


# `SQLModel.metadata.create_all` only creates tables that don't exist yet —
# it never alters an existing table, so a column added to a model after the
# database file was first created is silently missing until backfilled here.
# No migration framework (e.g. Alembic) is set up yet, so this is a minimal
# stand-in: list every column added after initial launch and it gets
# backfilled on startup, in every environment, including production data.
_ADDED_COLUMNS: list[tuple[str, str, str]] = [
    ("bill", "sponsor_district", "INTEGER"),
]


def _backfill_added_columns() -> None:
    if not _is_sqlite:
        return
    with engine.connect() as conn:
        for table, column, ddl_type in _ADDED_COLUMNS:
            existing = {row[1] for row in conn.exec_driver_sql(f"PRAGMA table_info({table})")}
            if column not in existing:
                conn.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN {column} {ddl_type}")
        conn.commit()


def init_db() -> None:
    SQLModel.metadata.create_all(engine)
    _backfill_added_columns()


def get_session() -> Generator[Session, None, None]:
    with Session(engine) as session:
        yield session
