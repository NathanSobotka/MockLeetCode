"""Migrations must never delete data.

Regression: 7b1d2c9e4f05 rebuilds `problems` (SQLite batch mode: copy, DROP, rename). With
foreign_keys=ON the DROP cascaded into every child table and wiped tests, hints, concept links,
progress and sessions. env.py now turns the foreign-key checks off around migrations; this test
runs the real `alembic upgrade` path (no injected connection) on a database that has data.
"""
import json
import sqlite3

from alembic import command
from alembic.config import Config

from app.config import BACKEND_DIR


def _cfg(url: str) -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.attributes["url"] = url
    return cfg


def _insert(db, table, **given):
    """Fill every NOT NULL column without a default with a dummy value, then the given ones."""
    row = {}
    for _, name, typ, notnull, default, pk in db.execute(f"PRAGMA table_info({table})"):
        if notnull and default is None and not pk:
            t = (typ or "").upper()
            row[name] = "{}" if t == "JSON" else "2026-12-04 10:00:00" if "DATE" in t else                 "x" if t.startswith(("VARCHAR", "TEXT")) else 0
    row.update(given)
    db.execute(f"INSERT INTO {table} ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})", list(row.values()))


def _problem(db) -> int:
    _insert(db, "problems", slug="p", title="P", difficulty="easy", source="original", kind="function", is_active=1)
    return db.execute("SELECT id FROM problems").fetchone()[0]


def test_upgrade_through_the_problems_rebuild_keeps_child_rows(tmp_path):
    path = tmp_path / "keep.db"
    cfg = _cfg(f"sqlite:///{path.as_posix()}")
    command.upgrade(cfg, "3920e333ea25")  # just before the migration that rebuilds `problems`

    db = sqlite3.connect(path)
    pid = _problem(db)
    _insert(db, "reference_solutions", problem_id=pid, language="python", code="pass")
    _insert(db, "problem_progress", problem_id=pid, status="attempted")
    db.commit()
    db.close()

    command.upgrade(cfg, "head")

    db = sqlite3.connect(path)
    assert db.execute("SELECT COUNT(*) FROM reference_solutions").fetchone()[0] == 1
    assert db.execute("SELECT COUNT(*) FROM problem_progress").fetchone()[0] == 1
    assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    db.close()


def test_test_case_compression_round_trips(tmp_path):
    """4c7abcd07b58 rewrites test_cases.input/expected from JSON text to tagged bytes.
    Legacy values include ones SQLite returns as numbers (a JSON column has NUMERIC affinity)."""
    from app.db.base import decode_json

    path = tmp_path / "tests.db"
    cfg = _cfg(f"sqlite:///{path.as_posix()}")
    command.upgrade(cfg, "7b1d2c9e4f05")
    values = [[1, 2, 3], 5, None, "abc", 2.5, {"nums": list(range(500))}]
    db = sqlite3.connect(path)
    pid = _problem(db)
    for i, v in enumerate(values):
        text = json.dumps(v)
        _insert(db, "test_cases", problem_id=pid, visibility="hidden", ordinal=i, input=text, expected=text)
    db.commit()
    db.close()

    def stored():
        with sqlite3.connect(path) as db:
            return db.execute("SELECT input, expected FROM test_cases ORDER BY ordinal").fetchall()

    command.upgrade(cfg, "head")
    rows = stored()
    assert all(isinstance(i, bytes) and isinstance(e, bytes) for i, e in rows)
    assert [decode_json(i) for i, _ in rows] == values == [decode_json(e) for _, e in rows]

    command.downgrade(cfg, "7b1d2c9e4f05")
    assert [decode_json(i) for i, _ in stored()] == values
