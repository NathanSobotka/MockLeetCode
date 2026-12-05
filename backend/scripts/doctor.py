"""Check that the whole MockLeetCode environment works, one PASS/WARN/FAIL line per item.

Usage (from backend/):   .venv/Scripts/python scripts/doctor.py [--build] [--ai]

  --build   also type-check and build the frontend (vue-tsc + vite, about a minute)
  --ai      also send one tiny test request to your chosen AI provider (uses your key, may cost
            a fraction of a cent). Without it, only "is a key set" is checked.

Read-only by design: the database is opened with SQLite's mode=ro, nothing is migrated, synced
or written, and secrets are never printed (only whether a key is set). Exit code: 0 when nothing
FAILed (WARNs are fine), 1 otherwise. Requirement REQ-NF-06 in docs/SPECIFICATION.md.

What it checks, in order:
  Python   version 3.12, running inside backend/.venv, every requirements.txt package installed
  Node     node on PATH (24+), frontend/node_modules present
  Config   repo-root .env present; which AI keys are set (names only)
  Database file exists, Alembic at head, integrity_check + foreign_key_check ok,
           active problems == content/problems/*.yaml, every file's sha256 == the synced hash
  Sandbox  the local runner executes a trivial Solution; Docker daemon + runner image (WARN if
           missing: the app falls back to SANDBOX_MODE=local)
  Servers  backend /api/health on :8000, frontend on :5173, and the /api proxy through :5173;
           the AI status endpoint (key configured for the chosen provider)
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sqlite3
import subprocess
import sys
import urllib.request
from importlib import metadata
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
ROOT = BACKEND.parent
FRONTEND = ROOT / "frontend"
sys.path.insert(0, str(BACKEND))  # run as a script: make `app` importable

RESULTS: list[str] = []


def report(status: str, what: str, detail: str = "") -> None:
    RESULTS.append(status)
    mark = {"PASS": "PASS", "WARN": "WARN", "FAIL": "FAIL"}[status]
    print(f"  [{mark}] {what}" + (f": {detail}" if detail else ""))


def section(name: str) -> None:
    print(f"\n{name}")


def http_json(url: str, timeout: float = 5) -> dict | None:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:  # noqa: S310 - local URLs only
            return json.loads(r.read().decode())
    except Exception:  # noqa: BLE001 - any failure means "not reachable"
        return None


def http_ok(url: str, timeout: float = 5) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:  # noqa: S310
            return r.status == 200
    except Exception:  # noqa: BLE001
        return False


# ------------------------------------------------------------------ checks

def check_python() -> None:
    section("Python")
    v = sys.version_info
    report("PASS" if (v.major, v.minor) == (3, 12) else "WARN", "Python version", f"{v.major}.{v.minor}.{v.micro} (3.12 expected)")
    in_venv = Path(sys.prefix).resolve() == (BACKEND / ".venv").resolve()
    report("PASS" if in_venv else "WARN", "running in backend/.venv", sys.prefix)
    missing = []
    for line in (BACKEND / "requirements.txt").read_text().splitlines():
        line = line.split("#")[0].strip()
        if not line or (";" in line and "win32" in line and sys.platform != "win32"):
            continue
        name = re.split(r"[\[<>=;! ]", line, maxsplit=1)[0]
        try:
            metadata.version(name)
        except metadata.PackageNotFoundError:
            missing.append(name)
    report("FAIL" if missing else "PASS", "requirements.txt packages installed",
           f"missing {missing}: pip install -r requirements-dev.txt" if missing else "all present")


def check_node() -> None:
    section("Node / frontend")
    node = shutil.which("node")
    if not node:
        report("FAIL", "node on PATH", "install Node.js 24")
        return
    ver = subprocess.run([node, "--version"], capture_output=True, text=True).stdout.strip()
    major = int(re.sub(r"\D", "", ver.split(".")[0]) or 0)
    report("PASS" if major >= 24 else "WARN", "Node version", f"{ver} (24+ expected)")
    report("PASS" if (FRONTEND / "node_modules").is_dir() else "FAIL", "frontend/node_modules",
           "present" if (FRONTEND / "node_modules").is_dir() else "run `npm install` in frontend/")


def check_config() -> None:
    section("Config")
    env = ROOT / ".env"
    report("PASS" if env.exists() else "WARN", "repo-root .env", "present" if env.exists() else "missing (AI features off)")
    from app.config import get_settings
    s = get_settings()
    keys = {"ANTHROPIC_API_KEY": s.anthropic_api_key, "OPENAI_API_KEY": s.openai_api_key,
            "GEMINI_API_KEY": s.gemini_api_key, "OPENAI_COMPATIBLE_API_KEY": s.openai_compatible_api_key}
    set_keys = [k for k, v in keys.items() if v]  # names only, never values
    report("PASS" if set_keys else "WARN", "AI keys set", ", ".join(set_keys) or "none (AI features off; everything else works)")
    report("PASS", "sandbox mode setting", s.sandbox_mode)


def check_database() -> None:
    section("Database")
    from app.config import get_settings
    from app.content.validator import file_hash
    url = get_settings().database_url
    path = Path(url.replace("sqlite:///", ""))
    if not path.exists():
        report("FAIL", "database file", f"{path} missing: run `alembic upgrade head` and `python -m app.content sync`")
        return
    report("PASS", "database file", f"{path.name}, {path.stat().st_size / 1e6:.1f} MB")
    con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    try:
        from alembic.config import Config
        from alembic.script import ScriptDirectory
        head = ScriptDirectory.from_config(Config(str(BACKEND / "alembic.ini"))).get_current_head()
        cur = con.execute("SELECT version_num FROM alembic_version").fetchone()
        cur = cur[0] if cur else None
        report("PASS" if cur == head else "FAIL", "migrations at head",
               cur if cur == head else f"database {cur}, code {head}: back up data/app.db, then `alembic upgrade head`")
        ok = con.execute("PRAGMA integrity_check").fetchone()[0]
        report("PASS" if ok == "ok" else "FAIL", "integrity_check", ok)
        fk = con.execute("PRAGMA foreign_key_check").fetchall()
        report("PASS" if not fk else "FAIL", "foreign_key_check", "ok" if not fk else f"{len(fk)} broken references")
        rows = dict(con.execute("SELECT slug, content_hash FROM problems WHERE is_active = 1").fetchall())
        files = {p: p.stem.split("-", 1)[1] for p in (ROOT / "content" / "problems").glob("*.yaml")}
        report("PASS" if len(rows) == len(files) else "FAIL", "problems in DB vs content files",
               f"{len(rows)} active rows, {len(files)} files")
        stale = sorted(slug for p, slug in files.items() if rows.get(slug) != file_hash(p))
        report("PASS" if not stale else "WARN", "every problem file synced",
               "all hashes match" if not stale else
               f"{len(stale)} changed since the last sync ({', '.join(stale[:5])}{'...' if len(stale) > 5 else ''}): "
               "`python -m app.content sync`")
    finally:
        con.close()


def check_sandbox() -> None:
    section("Sandbox")
    from app.sandbox.service import execute_sync
    from app.sandbox.types import RunRequest
    req = RunRequest(language="python", kind="function", entry="add",
                     code="class Solution:\n    def add(self, a, b):\n        return a + b\n",
                     signature={"function": "add", "params": [{"name": "a", "type": "int"}, {"name": "b", "type": "int"}],
                                "returns": "int"},
                     inputs=[{"a": 2, "b": 3}])
    try:
        out = execute_sync(req, mode="local")
        got = out.tests[0].value if out.tests else None
        report("PASS" if got == 5 else "FAIL", "local runner executes code", f"2 + 3 -> {got!r}")
    except Exception as e:  # noqa: BLE001
        report("FAIL", "local runner executes code", f"{type(e).__name__}: {e}")
    from app.config import get_settings
    from app.sandbox.runners.docker import docker_available, image_exists
    if not docker_available():
        report("WARN", "Docker", "not running: code runs in local mode, which is NOT isolated (README)")
        return
    img = get_settings().docker_image_python
    report("PASS" if image_exists(img) else "WARN", "Docker runner image", img if image_exists(img) else
           f"{img} missing: docker build -f docker/python.Dockerfile -t {img} .")


def check_servers(ai: bool) -> None:
    section("Servers")
    health = http_json("http://127.0.0.1:8000/api/health")
    report("PASS" if health else "FAIL", "backend on :8000", f"ok, sandbox_mode={health.get('sandbox_mode')}" if health else
           "not running: `uvicorn app.main:app --reload` in backend/")
    report("PASS" if http_ok("http://127.0.0.1:5173/") else "FAIL", "frontend on :5173",
           "ok" if http_ok("http://127.0.0.1:5173/") else "not running: `npm run dev` in frontend/")
    proxied = http_json("http://127.0.0.1:5173/api/health")
    report("PASS" if proxied else "FAIL", "/api proxy (5173 -> 8000)", "ok" if proxied else "the frontend can't reach the backend")
    status = http_json("http://127.0.0.1:8000/api/llm/status")
    if status is not None:
        report("PASS" if status.get("key_configured") else "WARN", "AI provider",
               f"{status.get('provider')} / {status.get('model')}, key {'set' if status.get('key_configured') else 'NOT set'}")
    if ai and status and status.get("key_configured"):
        try:
            body = json.dumps({"provider": status["provider"], "model": status["model"]}).encode()
            r = urllib.request.Request("http://127.0.0.1:8000/api/llm/test", method="POST", data=body,
                                       headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(r, timeout=60) as resp:  # noqa: S310
                report("PASS", "AI provider answers", f"HTTP {resp.status}")
        except Exception as e:  # noqa: BLE001
            report("FAIL", "AI provider answers", str(e)[:120])


def check_build() -> None:
    section("Frontend build")
    npm = shutil.which("npm")
    r = subprocess.run([npm, "run", "build"], cwd=FRONTEND, capture_output=True, text=True, shell=False)
    report("PASS" if r.returncode == 0 else "FAIL", "npm run build (vue-tsc + vite)",
           "ok" if r.returncode == 0 else (r.stdout + r.stderr)[-300:])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--ai", action="store_true")
    a = ap.parse_args()
    print("MockLeetCode doctor (read-only)")
    for check in (check_python, check_node, check_config, check_database, check_sandbox):
        check()
    check_servers(a.ai)
    if a.build:
        check_build()
    fails, warns = RESULTS.count("FAIL"), RESULTS.count("WARN")
    print(f"\n{RESULTS.count('PASS')} passed, {warns} warnings, {fails} failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
