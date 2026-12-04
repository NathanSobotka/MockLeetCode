"""Backend for the end-to-end tests (Phase 7). Never touches your practice data.

1. Makes a brand-new SQLite file in a temp folder and points DATABASE_URL at it.
   Refuses to run if that somehow resolves to data/app.db.
2. Migrates it (alembic upgrade head) and loads a few problems plus the LLD questions.
   Problems are validated on the way in, so the reference solutions run in the local sandbox.
3. Starts uvicorn with SANDBOX_MODE=local and LLM_PROVIDER=fake: no Docker, no API key,
   no network calls, the same AI answers every run.

Usage (from backend/):  .venv/Scripts/python scripts/e2e_server.py [--port 8100]
Playwright starts it for you (frontend/playwright.e2e.config.ts).
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
REAL_DB = (BACKEND.parent / "data" / "app.db").resolve()

# Small, fast set: an easy two-pointer, a stack problem, and the stack problem used by the
# visual tests. Matched as substrings of the file names (content/problems/NNNN-slug.yaml).
PROBLEMS = ["0004-", "0006-", "0015-", "1001-", "4010-"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8100)
    args = ap.parse_args()

    # Playwright stops this process by killing it, so the cleanup at the bottom may not run:
    # remove leftovers from earlier runs first.
    for old in Path(tempfile.gettempdir()).glob("mocklc-e2e-*"):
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
        LLM_PROVIDER="fake",
        ANTHROPIC_API_KEY="",
        OPENAI_API_KEY="",
        GEMINI_API_KEY="",
        OPENAI_COMPATIBLE_API_KEY="",
    )
    sys.path.insert(0, str(BACKEND))

    print(f"[e2e] throwaway database: {db}", flush=True)
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=BACKEND, check=True, env=os.environ)

    from app.config import get_settings
    from app.content.lld import sync_lld
    from app.content.sync import sync_all
    from app.db.session import SessionLocal

    settings = get_settings()
    assert Path(settings.database_url.removeprefix("sqlite:///")).resolve() == db
    with SessionLocal() as s:
        for only in PROBLEMS:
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
