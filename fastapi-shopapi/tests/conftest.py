
from collections.abc import Generator
from tkinter import _test

import test
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.infrastructure.db.database import Base, get_db
from app.presentation.main import app


TEST_DATABASE_URL = "sqlite:///:memory:"

engine = create_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)

TestingSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)


def override_get_db() -> Generator[Session, None, None]:
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@_test.fixture(scope="function", autouse=True)
def reset_database() -> Generator[None, None, None]:
    import app.infrastructure.db.models

    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@_test.fixture()
def client() -> TestClient:
    return TestClient(app)


@_test.fixture()
def db_session() -> Generator[Session, None, None]:
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()

# tests/conftest.py — se añade al final del archivo

@_test.fixture()
def staff_client(client: TestClient, db_session: Session):
    """Registra un usuario, lo promueve a staff directamente en la BD y
    devuelve el TestClient con el header Authorization ya puesto."""
    from app.infrastructure.db.models import UserModel

    register = client.post(
        "/api/auth/register/",
        json={
            "username": "admin",
            "email": "admin@test.com",
            "password": "clave12345",
            "password2": "clave12345",
        },
    )
    user_id = register.json()["user_id"]

    model = db_session.get(UserModel, user_id)
    model.is_staff = True
    db_session.commit()

    login = client.post("/api/auth/login/", json={"username": "admin", "password": "clave12345"})
    access = login.json()["access"]
    client.headers.update({"Authorization": f"Bearer {access}"})
    return client