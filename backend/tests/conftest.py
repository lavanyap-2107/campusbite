from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.main as main_module
from app.database import Base
from app.dependencies import get_db
from app.models import CanteenSettings, MenuItem

test_engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)


@event.listens_for(test_engine, "connect")
def _set_sqlite_pragma(dbapi_connection, _connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


@pytest.fixture()
def client(monkeypatch):
    # Ensure lifespan startup uses the in-memory engine/session rather than campusbite.db.
    monkeypatch.setattr(main_module, "engine", test_engine)
    monkeypatch.setattr(main_module, "SessionLocal", TestingSessionLocal)

    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)

    with TestingSessionLocal() as db:
        db.add(
            CanteenSettings(
                id=1,
                opening_time="00:00",
                closing_time="23:59",
                is_manually_closed=False,
            )
        )
        db.add_all(
            [
                MenuItem(
                    name="Veg Sandwich",
                    category="Snacks",
                    price=Decimal("50.00"),
                    stock_quantity=10,
                    is_available=True,
                ),
                MenuItem(
                    name="Cold Coffee",
                    category="Beverages",
                    price=Decimal("40.00"),
                    stock_quantity=2,
                    is_available=True,
                ),
            ]
        )
        db.commit()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    main_module.app.dependency_overrides[get_db] = override_get_db
    with TestClient(main_module.app) as test_client:
        yield test_client
    main_module.app.dependency_overrides.clear()
