"""PostgreSQL User Repository Adapter using SQLAlchemy Core."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    MetaData,
    String,
    Table,
    create_engine,
    select,
    text,
)
from sqlalchemy.engine import Engine

from packages.identity.domain.models import Role, User

_metadata = MetaData()

users_table = Table(
    "eaos_identity_users",
    _metadata,
    Column("id", String(64), primary_key=True),
    Column("username", String(255), unique=True, nullable=False, index=True),
    Column("password_hash", String(512), nullable=False),
    Column("role", String(32), nullable=False),
    Column("is_active", Boolean, nullable=False, default=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
)


class PostgresUserRepository:
    """SQLAlchemy-backed PostgreSQL adapter implementing UserRepository port."""

    def __init__(self, db_url: str, *, connect_timeout: int = 3) -> None:
        self.db_url: str = db_url
        connect_args: dict[str, Any] = {}
        if db_url.startswith("postgresql"):
            connect_args["connect_timeout"] = connect_timeout
        self._engine: Engine = create_engine(
            db_url,
            future=True,
            pool_pre_ping=True,
            connect_args=connect_args,
        )
        # Verify connectivity eagerly so callers can fail-fast or fall back cleanly
        with self._engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        _metadata.create_all(self._engine)

    @staticmethod
    def _row_to_user(row: Any) -> User:
        created_at = row.created_at
        if isinstance(created_at, datetime) and created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=UTC)
        return User(
            id=str(row.id),
            username=str(row.username),
            password_hash=str(row.password_hash),
            role=Role(str(row.role)),
            is_active=bool(row.is_active),
            created_at=created_at,
        )

    def save(self, user: User) -> User:
        with self._engine.begin() as conn:
            existing = conn.execute(
                select(users_table.c.id).where(users_table.c.id == user.id)
            ).first()
            values = {
                "username": user.username,
                "password_hash": user.password_hash,
                "role": user.role.value,
                "is_active": user.is_active,
                "created_at": user.created_at,
            }
            if existing is None:
                conn.execute(users_table.insert().values(id=user.id, **values))
            else:
                conn.execute(
                    users_table.update()
                    .where(users_table.c.id == user.id)
                    .values(**values)
                )
        return user

    def get_by_id(self, user_id: str) -> User | None:
        with self._engine.connect() as conn:
            row = conn.execute(
                select(users_table).where(users_table.c.id == user_id)
            ).first()
        return self._row_to_user(row) if row is not None else None

    def get_by_username(self, username: str) -> User | None:
        with self._engine.connect() as conn:
            row = conn.execute(
                select(users_table).where(users_table.c.username == username)
            ).first()
        return self._row_to_user(row) if row is not None else None

    def list_all(self) -> list[User]:
        with self._engine.connect() as conn:
            rows = conn.execute(select(users_table)).fetchall()
        return [self._row_to_user(row) for row in rows]
