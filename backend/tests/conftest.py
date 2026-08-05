import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app.core.config import Settings
from app.core.database import get_session
from app.main import app


@pytest.fixture
def test_settings() -> Settings:
    return Settings(congress_api_key="test-fake-key", database_url="sqlite://")


@pytest.fixture
def session():
    # StaticPool keeps a single connection alive for this in-memory DB —
    # without it, each checkout opens a fresh (empty) :memory: database.
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        yield s


@pytest.fixture
def client(session):
    def _get_session_override():
        yield session

    app.dependency_overrides[get_session] = _get_session_override
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
