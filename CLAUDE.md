# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

MockLeetCode: a single-user, local interview-practice app (LeetCode-style problems, concept roadmap, Interview Prep, an LLD interview track, and AI review / Need Help / walkthroughs). Backend: FastAPI + SQLAlchemy/SQLite + a code-execution sandbox + a content pipeline, with routers in `app/api/` (problems, learning, coach, lld, walkthrough). Frontend: Vue 3 + Vite + TypeScript + Monaco in `frontend/` (`npm run dev` on :5173 proxies `/api` to :8000; `npm test` runs vitest; `npm run build` runs vue-tsc and the production build). Versions and setup steps are in `README.md`. Development happens on Windows.

## Working style

While coding, write in-depth notes as you go. For each change, explain what you are doing and why: the design choice, the alternatives you considered, how the piece fits into the rest of the system, and any tricky details or edge cases. Don't hold all the explanation for a short summary at the end. The user is a student and uses this project to learn, so detailed reasoning is wanted, not just the diff.

## Commands

All backend commands run from `backend/` with the venv at `backend/.venv` (`backend\.venv\Scripts\python`). Settings come from env vars or a repo-root `.env` (see `app/config.py`): `SANDBOX_MODE` (`docker` default | `local`), `DATABASE_URL` (default `data/app.db`), `ANTHROPIC_API_KEY`, etc.

```powershell
pip install -r requirements-dev.txt
uvicorn app.main:app --reload            # API on :8000
alembic upgrade head                     # migrate data/app.db
alembic revision --autogenerate -m "..." # after changing app/db/models.py
python -m app.db.maintain                # checkpoint WAL, VACUUM, ANALYZE, integrity check

python -m app.content validate [--only SLUG] [--mode local|docker]
python -m app.content sync     [--only SLUG] [--mode local|docker] [--force]
python -m app.content.audit    [--only PREFIX] [--kind constraint|explanation|consistency] [--unparsed]
python scripts/doctor.py       # read-only PASS/WARN/FAIL check of the whole environment

pytest                                   # all tests
pytest -n 4                              # in parallel (pytest-xdist): ~6 min instead of ~21 min serial
                                         #   (so tests must not depend on other tests' state)
pytest tests/unit/test_checker.py::test_name
pytest -m "not content"                  # skip per-problem validation (slow)
pytest -m "not docker"                   # docker tests also auto-skip if daemon/image missing
pytest -m blackbox                       # requirement tests over HTTP against a throwaway server
```

Build the Docker runner image from the **repo root** (the `.dockerignore` whitelists only `backend/app/sandbox/languages/`):

```powershell
docker build -f docker/python.Dockerfile -t mocklc-runner-python:3.12 .
```

Rebuild it whenever `harness.py` changes, or docker-mode tests will run stale code.

## Architecture

### Sandbox (`app/sandbox/`)
- `service.execute()` / `execute_sync()` is the only entry point; it picks a runner by mode and limits concurrency with a semaphore (`sandbox_max_concurrent`). Each call gets a fresh sandbox instance.
- `runners/base.py` `ProcessSandbox.run()` holds the shared loop: it starts a child running the language **harness**, writes one JSON payload to stdin, and reads JSON-line events from stdout. Only lines prefixed with `@@<random nonce> ` count, so user `print`s can't forge results. A host-side watchdog enforces startup time, per-test time (+`GRACE_MS`) and a stream byte cap. Subclasses implement only `start`, `kill` and `post_mortem`.
- `runners/docker.py`: one locked-down `docker run` per execution (no network, read-only FS, caps dropped, pids/memory limits, code piped via stdin, no mounts). `runners/local.py`: a subprocess with a Windows Job Object (`winjob.py`: memory cap, 1 process, kill on close). **Local mode is not isolated** (it has network and filesystem access); it is the fallback for when Docker isn't available.
- `languages/python/harness.py` runs *inside* the sandbox: stdlib only, and it must stay compatible with the runner image's Python. It converts inputs per the signature (ListNode/TreeNode etc.) and supports `kind: function` (a `Solution` method), `kind: class` (a design problem) and `kind: sql` (Databases track: the code is one SQL query; `run_sql` builds an in-memory SQLite DB per test from `signature.tables`, locks it with a read-only authorizer and returns the rows; the `sql` LanguageSpec reuses this harness). To add a language: a `LanguageSpec` in `languages/__init__.py`, a `docker/<lang>.Dockerfile`, and a harness that speaks the same protocol.
- The sandbox only returns raw `RunOutcome`s; **expected outputs never enter the sandbox** (there is a security test for this). `checker.py` `judge()` compares on the host and assigns the `Verdict`. Comparators: `exact` (bool≠int), `unordered`, `unordered_nested`, `float`, `checker` (author Python `check(input, expected, actual)`).

### Content pipeline (`content/` → `app/content/` → DB)
- Problems are YAML files in `content/problems/NNNN-<slug>.yaml`. The filename slug must match `slug:`, and concepts must exist in `content/concepts.yaml` (a prerequisite graph with tiers and roadmap order). `app/content/schema.py` (`ProblemSpec`, strict pydantic) defines the format; read an existing problem file as a template.
- `validator.py` actually **executes** each problem: the starter code must load, the reference must pass examples and the visible and hidden tests (≥8 hand-written hidden tests required), and the optional `generator` (`generate(rng, size)` with sizes `small`/`large`/`max`) produces extra hidden tests whose expected value is the reference output. The optional `brute_force` is cross-checked against the reference on small inputs, and a speed check runs at `max` size. RNG seeds are derived from the slug, so results are deterministic.
- Trust boundary: generators and `checker` comparators are trusted author code and run **on the host** via `exec`. Reference, brute-force and starter code run in the sandbox.
- `sync.py` writes only problems that validated. It skips files whose sha256 is unchanged (unless `--force`), replaces child rows (tests, hints, concepts, reference solutions) wholesale, and marks problems whose files were removed `is_active=False` instead of deleting them.
- `audit.py` checks prose against data: every example/visible/hidden/generated input must satisfy the `constraints:` lines (bounds, `len(x)`, `x[i]`, relations like `days <= len(weights)`, SQL "at most N rows"), and flags explanation numbers it can't derive from the input/output. `tests/content/test_audit.py` requires zero constraint findings. Explanation flags are heuristic: read them, don't trust them (all 55 current ones were checked by hand: `content/AUDIT-NOTES.md`). `consistency.py` adds input keys vs signature, strict types (bool is not int), tree/list shapes, contradictory tests, untested smallest sizes, that solve descriptions name every parameter, text hygiene (misspellings, bare bracket characters, "Example N" past the last, an explanation naming a character class the description doesn't), and for SQL that graded row order is stated and fully fixed (each reference is re-run with every table stored back to front; any change means an unbroken tie); `test_audit.py` requires zero findings. Constraints written in words are predicates in `consistency.PROSE`, keyed by the exact constraint text: reword one and update its predicate. When writing an explanation, restate the rule exactly as the description does (e.g. "letters and digits", not "letters").

### Database (`app/db/`)
- SQLAlchemy 2.0 models in `models.py`; the schema already covers future phases (progress, submissions, help threads, LLD sessions, spaced-repetition review items, concept stats). SQLite runs with the pragmas in `session.py` `SQLITE_PRAGMAS` (`foreign_keys=ON`, WAL, `synchronous=NORMAL`, busy timeout, cache/mmap sizes).
- `test_cases.input`/`expected` are `CompressedJSON` (`base.py`): a tag byte then JSON, zlib-compressed above 64 bytes (~3x smaller; the column type is BLOB, so SQLite can't coerce `4.0` to `4`). `Problem.test_cases` is `lazy="raise"`: load tests with `app/services/testcases.py` `load_tests(db, problem_id, visibility)` / `hidden_count`, so opening a problem never reads its hidden tests.
- `UTCDateTime` is a TypeDecorator: SQLite drops timezones, and it re-attaches UTC on every read, so the API always sends `+00:00`. (An earlier subclass-with-`result_processor` version never ran on SQLite and sent naive times.)
- Service errors become HTTP errors in one place: `main.py` registers handlers for `CoachError`, `LLMError` and `ProblemNotFound`, so endpoints just call the service (no try/except). Help/tutor/walkthrough threads share `app/services/threads.py`.
- Alembic uses `render_as_batch=True` (needed for SQLite ALTERs). Batch mode rebuilds a table (copy, DROP, rename), and with `foreign_keys=ON` that DROP cascades into every child table, which once wiped tests, hints and progress. So `alembic/env.py` turns foreign keys OFF around migrations and runs `PRAGMA foreign_key_check` afterwards; `tests/integration/test_migration_keeps_data.py` guards this. Always back up `data/app.db` with the SQLite backup API (it includes the WAL) before migrating it. `tests/integration` builds a temp DB through the real migrations and asserts autogenerate finds **no diff**, so every model change needs a matching migration.

### Interview Prep
- LLD prompts (`content/lld/*.yaml`) must name the classes and say "not a database or a UI": `app/content/lld.py` rejects one that doesn't (LLD here means software class design).
- `content/interview_prep.yaml` lists the most commonly reported interview questions (rank = file order) with company tags, most frequent first, and the `classic` name for rewritten problems. It's read by `app/content/interview_prep.py` (pydantic, cached per mtime), not synced into the DB; `GET /api/interview-prep` joins it with progress using the same row helpers as the problem list (`_summary_select`, `_summaries` in `api/problems.py`). `tests/content/test_interview_prep.py` checks every slug is a solve-mode problem.

### Frontend
- Editor code is never lost: `composables/useCodeDraft.ts` saves to localStorage (300 ms) and to the DB (`PUT /api/problems/{slug}/code`, 1.5 s; sets `problem_progress.last_code`/`code_saved_at`), flushes on unmount/`pagehide`, never sends untouched starter code, and on load picks the newer copy. The Workspace only re-loads code when a different problem arrives.
- Paste re-indent (REQ-EDIT-08): `autoIndentOnPaste` is on, and `pythonEditing.ts` `pasteIndentEdits` finishes the job, because Monaco stops early when the first pasted line is already at the right level (the rest stayed at column 0).
- `api/client.ts` `request()` turns an unreachable backend (fetch rejects, or Vite's proxy answers a non-JSON 502/503/504) into one message, `SERVER_DOWN`; components fall back to the same constant.
- Monaco (~4 MB) loads only on editor pages: the Workspace and LLD composer use `components/bento/codeEditor.ts` `CodeEditor`, an async component that imports `monacoSetup.ts` (worker, `registerPythonEditing`, `loader.config({ monaco })` so the library never falls back to a CDN). Don't import `monaco-editor` from `main.ts` or a page module, or it returns to the entry bundle.
- Vue Query: one `queryClient` (`api/queryClient.ts`) with `staleTime: 30_000`. `request()` in `api/client.ts` marks every query stale after any successful non-GET call, so cached pages never hide a write; pages that must update at once still invalidate their own keys.
- Shared formatting lives in `utils/format.ts` (`shortDate` handles bare `YYYY-MM-DD` as a local day).

### Tests
- `tests/conftest.py` `sandbox_modes()` parametrizes tests over `local` and `docker`, and auto-skips docker when the daemon or image is missing. Use it for any behavior that must hold in both runners.
- `tests/content/test_problems.py` validates every problem file in local mode, so adding a problem adds a test.
- Requirements live in `docs/SPECIFICATION.md` (IDs like REQ-PREP-03). Black-box tests name the IDs they cover: `tests/blackbox/` (httpx against `scripts/e2e_server.py --demo` in a subprocess, one server per xdist worker on port 8140+n, plus an `api_no_ai` server on 8160+n started with `--no-ai`: Gemini with a blank key, which fails before any network call (a blank Claude key would still send the request); never import `app` there) and `frontend/requirements/*.req.ts` (`npm run test:req`). `scripts/requirements_report.py` builds `docs/BLACKBOX-REPORT.md` from the result files; regenerate it rather than editing it.
