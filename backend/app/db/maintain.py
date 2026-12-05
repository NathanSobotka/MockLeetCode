"""Compact and re-analyze the SQLite database: python -m app.db.maintain

- wal_checkpoint(TRUNCATE): fold the write-ahead log into the main file and empty it.
- VACUUM: rewrite the file without free pages (space left by deleted/compressed rows).
- ANALYZE: refresh index statistics so the query planner picks the right index.
Safe to run while the API is up (it waits for locks); back up first if in doubt.
"""
from pathlib import Path

from sqlalchemy import text

from app.db.session import engine


def maintain() -> dict:
    path = Path(engine.url.database or "")
    before = path.stat().st_size if path.exists() else 0
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        conn.execute(text("PRAGMA wal_checkpoint(TRUNCATE)"))
        conn.execute(text("VACUUM"))
        conn.execute(text("ANALYZE"))
        integrity = conn.execute(text("PRAGMA integrity_check")).scalar()
    return {"before_mb": round(before / 1e6, 1), "after_mb": round(path.stat().st_size / 1e6, 1),
            "integrity": integrity}


if __name__ == "__main__":
    print(maintain())
