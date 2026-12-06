"""Backend for the end-to-end tests (Phase 7). Never touches your practice data.

1. Makes a brand-new SQLite file in a temp folder and points DATABASE_URL at it.
   Refuses to run if that somehow resolves to data/app.db.
2. Migrates it (alembic upgrade head) and loads a few problems plus the LLD questions.
   Problems are validated on the way in, so the reference solutions run in the local sandbox.
3. Starts uvicorn with SANDBOX_MODE=local and LLM_PROVIDER=fake: no Docker, no API key,
   no network calls, the same AI answers every run.

--demo (README screenshots, frontend/playwright.shots.config.ts): instead of step 2's few
problems, copy ALL content from data/app.db (read only, SQLite backup API) and then empty every
table that holds your activity, so the pages show the full catalogue and none of your history.

--no-ai (black-box test of REQ-AI-05, "everything works without AI"): instead of the offline fake,
select a real provider with no key, so every AI call takes the genuine "not set up" path. Gemini
is used because, with a blank key, it fails inside build_provider before any network call.
(Claude would not: its SDK treats an empty key as a key and sends the request, with your code,
to get a 401 back. Nothing may leave the machine in a test.)

Usage (from backend/):  .venv/Scripts/python scripts/e2e_server.py [--port 8100] [--demo]
Playwright starts it for you (frontend/playwright.e2e.config.ts).
"""
from __future__ import annotations

import argparse
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
REAL_DB = (BACKEND.parent / "data" / "app.db").resolve()

# Everything a user does (as opposed to content): emptied in a --demo copy.
ACTIVITY_TABLES = (
    "code_reviews", "concept_score_history", "concept_stats", "help_messages", "help_threads",
    "lld_messages", "lld_sessions", "problem_progress", "review_items", "review_log", "settings",
    "submissions", "work_sessions",
)


def copy_content_only(dst: Path) -> None:
    """The practice DB's content without any of its activity (for --demo)."""
    src = sqlite3.connect(f"file:{REAL_DB.as_posix()}?mode=ro", uri=True)
    out = sqlite3.connect(dst)
    src.backup(out)
    src.close()
    for table in ACTIVITY_TABLES:  # foreign keys are off on a plain sqlite3 connection
        out.execute(f"DELETE FROM {table}")
    out.commit()
    out.execute("VACUUM")
    left = {t: out.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in ACTIVITY_TABLES}
    out.close()
    assert not any(left.values()), left

# Small, fast set: an easy two-pointer, a stack problem, and the stack problem used by the
# visual tests. Matched as substrings of the file names (content/problems/NNNN-slug.yaml).
PROBLEMS = ["0004-", "0006-", "0015-", "1001-", "4010-"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8100)
    ap.add_argument("--demo", action="store_true", help="all content from data/app.db, no activity")
    ap.add_argument("--no-ai", action="store_true", help="a real AI provider with no key (fails offline)")
    args = ap.parse_args()

    # Playwright stops this process by killing it, so the cleanup at the bottom may not run:
    # remove leftovers from earlier runs first. Only ones older than an hour: several servers can
    # start at once (pytest -n 4 runs one black-box server per worker, maybe beside Playwright's),
    # and deleting a folder another server just created would pull its database out from under it.
    import time
    for old in Path(tempfile.gettempdir()).glob("mocklc-e2e-*"):
        if time.time() - old.stat().st_mtime > 3600:
            shutil.rmtree(old, ignore_errors=True)
    tmp = Path(tempfile.mkdtemp(prefix="mocklc-e2e-"))
    db = (tmp / "e2e.db").resolve()
    if db == REAL_DB:
        print("refusing to use the real practice database", file=sys.stderr)
        return 2

    # Environment variables win over the repo-root .env (pydantic-settings), so these
    # override anything the .env says. The API key is blanked so no request can be billed.
    os.environ.update(
        DATABASE_URL=f"sqlite:///{db.as_posix()}",
        SANDBOX_MODE="local",
        LLM_PROVIDER="gemini" if args.no_ai else "fake",
        LLM_MODEL="",
        ANTHROPIC_API_KEY="",
        OPENAI_API_KEY="",
        GEMINI_API_KEY="",
        OPENAI_COMPATIBLE_API_KEY="",
    )
    sys.path.insert(0, str(BACKEND))

    print(f"[e2e] throwaway database: {db}", flush=True)
    if args.demo:
        copy_content_only(db)
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=BACKEND, check=True, env=os.environ)

    from app.config import get_settings
    from app.content.lld import sync_lld
    from app.content.sync import sync_all
    from app.db.session import SessionLocal

    settings = get_settings()
    assert Path(settings.database_url.removeprefix("sqlite:///")).resolve() == db
    with SessionLocal() as s:
        for only in ([] if args.demo else PROBLEMS):
            summary = sync_all(s, settings.content_dir, mode="local", only=only)
            if summary.failed:
                print(f"[e2e] content {only} failed to validate", file=sys.stderr)
                return 1
        sync_lld(s, settings.content_dir)
    print("[e2e] content loaded", flush=True)

    import uvicorn

    try:
        uvicorn.run("app.main:app", host="127.0.0.1", port=args.port, log_level="warning")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
