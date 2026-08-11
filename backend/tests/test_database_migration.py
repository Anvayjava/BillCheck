from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel

from app.core.database import _migrate_legacy_userprofile_table
from app.schemas.user_profile import UserProfile


def _make_engine():
    return create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)


def test_drops_table_with_legacy_income_range_column():
    engine = _make_engine()
    with engine.connect() as conn:
        conn.exec_driver_sql(
            "CREATE TABLE userprofile (id TEXT PRIMARY KEY, zip_code TEXT, income_range TEXT NOT NULL, "
            "filing_status TEXT NOT NULL, student_status TEXT NOT NULL, loan_status TEXT NOT NULL, "
            "topic_interests_json TEXT, about_me TEXT, created_at TEXT, updated_at TEXT)"
        )
        conn.commit()

    _migrate_legacy_userprofile_table(engine)

    with engine.connect() as conn:
        tables = {row[0] for row in conn.exec_driver_sql("SELECT name FROM sqlite_master WHERE type='table'")}
    assert "userprofile" not in tables


def test_leaves_table_alone_when_no_legacy_column():
    engine = _make_engine()
    SQLModel.metadata.create_all(engine, tables=[UserProfile.__table__])

    _migrate_legacy_userprofile_table(engine)  # should not raise, should not drop

    with Session(engine) as session:
        profile = UserProfile(
            zip_code="94105",
            housing_status="renter",
            commute_method="transit",
            has_children=False,
            age_bracket="25_34",
            household_income_bracket="50_100k",
        )
        session.add(profile)
        session.commit()
        assert session.get(UserProfile, profile.id) is not None


def test_migration_then_create_all_allows_insert_with_new_fields():
    engine = _make_engine()
    with engine.connect() as conn:
        conn.exec_driver_sql(
            "CREATE TABLE userprofile (id TEXT PRIMARY KEY, zip_code TEXT, income_range TEXT NOT NULL, "
            "filing_status TEXT NOT NULL, student_status TEXT NOT NULL, loan_status TEXT NOT NULL, "
            "topic_interests_json TEXT, about_me TEXT, created_at TEXT, updated_at TEXT)"
        )
        conn.commit()

    _migrate_legacy_userprofile_table(engine)
    SQLModel.metadata.create_all(engine, tables=[UserProfile.__table__])

    with Session(engine) as session:
        profile = UserProfile(
            zip_code="94105",
            housing_status="owner",
            commute_method="drive",
            has_children=True,
            age_bracket="35_49",
            household_income_bracket="100_200k",
        )
        session.add(profile)
        session.commit()
        assert session.get(UserProfile, profile.id) is not None
