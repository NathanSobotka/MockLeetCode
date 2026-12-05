from collections.abc import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings


# Applied to every new SQLite connection. alembic/env.py still switches foreign_keys OFF
# around migrations (batch table rebuilds would otherwise cascade-delete child rows).
SQLITE_PRAGMAS = (
    "foreign_keys=ON",
    "journal_mode=WAL",
    "synchronous=NORMAL",   # with WAL: sync at checkpoints, not on every commit; never corrupts
    "busy_timeout=5000",    # wait up to 5 s for a lock (server + CLI sync) instead of failing
    "cache_size=-32000",    # 32 MB page cache (negative = KiB)
    "temp_store=MEMORY",    # sorts / temp indexes in RAM
    "mmap_size=268435456",  # read pages through a 256 MB memory map
)


def make_engine(url: str) -> Engine:
    kwargs: dict = {}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    engine = create_engine(url, **kwargs)
    if url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def _sqlite_pragmas(dbapi_conn, _):  # pragma: no cover - trivial
            cur = dbapi_conn.cursor()
            for pragma in SQLITE_PRAGMAS:
                cur.execute(f"PRAGMA {pragma}")
            cur.close()

    return engine


engine = make_engine(get_settings().database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
