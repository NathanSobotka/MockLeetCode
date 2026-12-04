"""Migrations must never delete data.

Regression: 7b1d2c9e4f05 rebuilds `problems` (SQLite batch mode: copy, DROP, rename). With
foreign_keys=ON the DROP cascaded into every child table and wiped tests, hints, concept links,
progress and sessions. env.py now turns the foreign-key checks off around migrations; this test
runs the real `alembic upgrade` path (no injected connection) on a database that has data.
"""
import sqlite3

from alembic import command
from alembic.config import Config

from app.config import BACKEND_DIR


def _cfg(url: str) -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.attributes["url"] = url
    return cfg


def test_upgrade_through_the_problems_rebuild_keeps_child_rows(tmp_path):
    path = tmp_path / "keep.db"
    cfg = _cfg(f"sqlite:///{path.as_posix()}")
    command.upgrade(cfg, "3920e333ea25")  # just before the migration that rebuilds `problems`

    db = sqlite3.connect(path)

    def insert(table, **given):
        # Fill every NOT NULL column without a default with a dummy value, then the given ones.
        row = {}
        for _, name, typ, notnull, default, pk in db.execute(f"PRAGMA table_info({table})"):
            if notnull and default is None and not pk:
                t = (typ or "").upper()
                row[name] = "{}" if t == "JSON" else "2026-12-04 10:00:00" if "DATE" in t else                     "x" if t.startswith(("VARCHAR", "TEXT")) else 0
        row.update(given)
        db.execute(f"INSERT INTO {table} ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})", list(row.values()))

    insert("problems", slug="p", title="P", difficulty="easy", source="original", kind="function", is_active=1)
    pid = db.execute("SELECT id FROM problems").fetchone()[0]
    insert("reference_solutions", problem_id=pid, language="python", code="pass")
    insert("problem_progress", problem_id=pid, status="attempted")
    db.commit()
    db.close()

    command.upgrade(cfg, "head")

    db = sqlite3.connect(path)
    assert db.execute("SELECT COUNT(*) FROM reference_solutions").fetchone()[0] == 1
    assert db.execute("SELECT COUNT(*) FROM problem_progress").fetchone()[0] == 1
    assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    db.close()
