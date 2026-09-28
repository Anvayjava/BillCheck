from collections.abc import Generator

from sqlalchemy import event, inspect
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
    ("userprofile", "about_me", "TEXT"),
]


def _backfill_added_columns() -> None:
    if not _is_sqlite:
        return
    with engine.connect() as conn:
        for table, column, ddl_type in _ADDED_COLUMNS:
            existing = {row[1] for row in conn.exec_driver_sql(f"PRAGMA table_info({table})")}
            if existing and column not in existing:
                conn.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN {column} {ddl_type}")
        conn.commit()


_LEGACY_USERPROFILE_MARKER_COLUMN = "income_range"


def _migrate_legacy_userprofile_table(engine_=engine) -> None:
    """One-time migration: UserProfile's fields changed from
    (income_range, filing_status, student_status, loan_status) to Candid's
    field set (housing_status, commute_method, has_children, age_bracket,
    household_income_bracket). The old columns are NOT NULL on an
    already-created table, which would break every new insert under the
    new ORM shape — so if the legacy marker column is present, drop and
    let create_all recreate it fresh. Runs once; a no-op on every
    subsequent startup, and a no-op on a brand-new database that has no
    userprofile table yet. Uses SQLAlchemy's dialect-agnostic inspector
    (not sqlite's PRAGMA) so this also runs correctly against the real
    Postgres/Supabase database, not just local SQLite."""
    inspector = inspect(engine_)
    if "userprofile" not in inspector.get_table_names():
        return
    columns = {col["name"] for col in inspector.get_columns("userprofile")}
    if _LEGACY_USERPROFILE_MARKER_COLUMN in columns:
        with engine_.connect() as conn:
            conn.exec_driver_sql("DROP TABLE userprofile")
            conn.commit()


def _import_models() -> None:
    # Ensure all SQLModel table models are registered before create_all
    import app.schemas.ballot_measure  # noqa: F401
    import app.schemas.bill  # noqa: F401
    import app.schemas.bill_summary  # noqa: F401
    import app.schemas.facility  # noqa: F401
    import app.schemas.impact_estimate  # noqa: F401
    import app.schemas.user_profile  # noqa: F401
    import app.schemas.zip_centroid  # noqa: F401


def init_db() -> None:
    _import_models()
    _migrate_legacy_userprofile_table()
    SQLModel.metadata.create_all(engine)
    _backfill_added_columns()


def get_session() -> Generator[Session, None, None]:
    with Session(engine) as session:
        yield session
