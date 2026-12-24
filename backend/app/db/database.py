from sqlalchemy import create_engine, event
from sqlalchemy.orm import declarative_base, sessionmaker

from app.config import get_database_url

DATABASE_URL = get_database_url()
# Errors must not carry amounts or names into the log
engine_options: dict = {"pool_pre_ping": True, "hide_parameters": True}
if DATABASE_URL.startswith("sqlite"):
    engine_options["connect_args"] = {"check_same_thread": False, "timeout": 30}

engine = create_engine(DATABASE_URL, **engine_options)


def _casefold(text: str | None) -> str | None:
    return None if text is None else text.casefold()


def configure_sqlite(engine_to_configure) -> None:
    """Enforce foreign keys, WAL for concurrent reads, fewer waits for the disk, wait on locks."""

    @event.listens_for(engine_to_configure, "connect")
    def _set_pragmas(dbapi_connection, _record):
        # SQLite's own lower() knows only ASCII
        dbapi_connection.create_function("casefold", 1, _casefold, deterministic=True)
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=30000")
        if engine_to_configure.url.database not in (None, "", ":memory:"):
            cursor.execute("PRAGMA journal_mode=WAL")
            # With WAL this never corrupts the database; a power cut may lose the last commit
            cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.close()


if DATABASE_URL.startswith("sqlite"):
    configure_sqlite(engine)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)

Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
