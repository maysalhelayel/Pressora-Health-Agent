"""SQLite engine, session, initialization, and transaction management."""

from contextlib import contextmanager
from pathlib import Path
import sqlite3
from typing import Iterator

from sqlalchemy import Engine, URL, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from pressora.database.base import Base
from pressora.database.migrations import apply_migrations


DEFAULT_DATABASE_PATH = Path(__file__).resolve().parents[2] / "data" / "pressora.db"


class Database:
    """Own an SQLite engine and provide explicit transaction-scoped sessions."""

    def __init__(self, location: str | Path | None = None) -> None:
        selected = DEFAULT_DATABASE_PATH if location is None else location
        self.path: Path | None

        if isinstance(selected, Path):
            self.path = selected.resolve()
            self.path.parent.mkdir(parents=True, exist_ok=True)
            url = URL.create("sqlite", database=str(self.path))
        elif selected == ":memory:":
            self.path = None
            url = URL.create("sqlite", database=":memory:")
        elif selected.startswith("sqlite:"):
            self.path = None
            url = selected
        else:
            self.path = Path(selected).resolve()
            self.path.parent.mkdir(parents=True, exist_ok=True)
            url = URL.create("sqlite", database=str(self.path))

        self.engine: Engine = create_engine(
            url, connect_args={"check_same_thread": False}, pool_pre_ping=True, hide_parameters=True
        )
        if self.engine.dialect.name != "sqlite":
            self.engine.dispose()
            raise ValueError("Pressora currently supports SQLite only.")

        @event.listens_for(self.engine, "connect")
        def _enable_foreign_keys(
            connection: sqlite3.Connection, record: object
        ) -> None:
            cursor = connection.cursor()
            try:
                cursor.execute("PRAGMA foreign_keys=ON")
            finally:
                cursor.close()

        self.session_factory = sessionmaker(
            bind=self.engine, class_=Session, expire_on_commit=False
        )

    def initialize(self) -> None:
        """Create all tables in the configured SQLite database."""
        from pressora.database.models import PHASE14_TABLES
        Base.metadata.create_all(self.engine, tables=[t for t in Base.metadata.sorted_tables
                                                     if t not in PHASE14_TABLES])
        apply_migrations(self.engine)

    @contextmanager
    def session_scope(self) -> Iterator[Session]:
        """Yield a session with one transaction; rollback and re-raise failures."""
        session = self.session_factory()
        try:
            with session.begin():
                yield session
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def close(self) -> None:
        """Release pooled database connections."""
        self.engine.dispose()


def initialize_database(location: str | Path | None = None) -> Database:
    """Create and initialize a database, returning its connection manager."""
    database = Database(location)
    database.initialize()
    return database
