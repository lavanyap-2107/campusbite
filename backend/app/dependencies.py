import hmac
from typing import Generator

from fastapi import Header
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal


class AppError(Exception):
    def __init__(self, status_code: int, code: str, message: str):
        self.status_code = status_code
        self.code = code
        self.message = message
        super().__init__(message)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def verify_operator_key(x_operator_key: str | None = Header(default=None, alias="X-Operator-Key")) -> None:
    if not x_operator_key or not hmac.compare_digest(x_operator_key, settings.operator_api_key):
        raise AppError(401, "UNAUTHORIZED", "Invalid or missing X-Operator-Key header")
