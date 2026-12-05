# MockLeetCode

A personal interview-practice app: problems, a sandboxed checker, struggle-based
spaced repetition, AI coaching and low level design practice.

## What it is

MockLeetCode is a single-user app that runs on your own machine. You solve
coding problems in a browser editor. The backend runs your code safely in a
sandbox against visible and hidden tests. Problems are tied to a roadmap of
concepts (arrays → hash maps → two pointers, ...), and the app tracks where you
struggle so it can schedule reviews. An AI coach (Claude, OpenAI, Gemini, ...)
reviews your code and helps when you're stuck (see "AI features" below).

Practice tracks (switch on the Problems page and the Roadmap; each has lessons):

| Track | Problems | You write |
|---|---|---|
| Algorithms | 505 | Python solutions from scratch |
| Debugging | 30 | a fix for a buggy Python program |
| Refactoring | 30 | a cleaner version of working Python code |
| Design patterns | 27 | a design built with a named pattern |
| Databases | 30 | one SQL query (SQLite), run against each test's tables |

Low level design (LLD) mock interviews are under **LLD** in the top navigation.

**Interview Prep** (top navigation) lists the 110 coding questions most often reported in
tech-company interviews, most common first. Each question is tagged with the companies it's
reported at (Google, Amazon, Meta, Microsoft, Apple, Bloomberg, Uber, LinkedIn, Adobe,
Airbnb); the highlighted tag is where it's asked most. Filter by company or difficulty and
open any question to solve it. The list is `content/interview_prep.yaml`: a study guide built
from public interview reports, not official company data.

Your code is saved as you type, both in the browser and in the database, so it is still
there when you come back to a problem: after visiting other pages, after closing the
browser, or after stopping both servers and starting them again another day.

## Screenshots

| | |
|---|---|
| ![Dashboard](docs/screenshots/dashboard.png) | ![Interview Prep](docs/screenshots/interview-prep.png) |
| **Dashboard**: today's focus, streak, acceptance, what's next and reviews due | **Interview Prep**: the most-asked questions with the companies that ask them |
| ![Workspace](docs/screenshots/workspace.png) | ![Problems](docs/screenshots/problems.png) |
| **Workspace**: the problem, the editor (autosaved), tests and the AI coach | **Problems**: every problem by track, difficulty, concept and status |
| ![Roadmap](docs/screenshots/roadmap.png) | ![Progress](docs/screenshots/progress.png) |
| **Roadmap**: concepts in order, with lessons and mastery | **Progress**: activity heatmap, weekly charts, lists and concepts |
| ![LLD](docs/screenshots/lld.png) | |
| **LLD**: low level design mock interviews | |

Taken by `npm run screenshots` (in `frontend/`), against a throwaway copy of the content with
none of your own activity.

- **Backend** (`backend/`): Python FastAPI API, SQLite database (SQLAlchemy +
  Alembic), the code sandbox (Docker or local), and the problem-content pipeline.
- **Frontend** (`frontend/`): Vue 3 single-page app with a Monaco code editor.
- **Content** (`content/`): problems and concepts as YAML files.

## Versions

| | Version |
|---|---|
| MockLeetCode | 0.1.0 (early development) |
| Python (backend) | 3.12 (venv built with 3.12.10) |
| Python (sandbox runner image) | 3.12 (`python:3.12-slim`) |
| FastAPI / SQLAlchemy / Pydantic | 0.165 / 2.1 / 2.14 |
| Node.js (frontend tooling) | 24 (tested on 24.16.0) |
| Vue / Vite / TypeScript | 3.5 / 8.4 / 6.0 |
| Docker | Docker Desktop (Windows) or Docker Engine (Linux), only needed for `SANDBOX_MODE=docker` |
| OS | Windows 10/11 or Linux |

Solutions can be written in Python 3 only for now. The sandbox is built so
other languages (for example C# or C) can be added later.

## Running it

Run the backend and the frontend in two terminals. Start the backend first,
then open http://127.0.0.1:5173. The frontend dev server forwards `/api`
requests to the backend on port 8000.

## Backend setup (Python 3.12)

### Windows (PowerShell)

```powershell
cd backend
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
copy ..\.env.example ..\.env        # then edit SANDBOX_MODE / keys
.venv\Scripts\alembic upgrade head  # create data/app.db
.venv\Scripts\python -m app.content sync
.venv\Scripts\uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### Linux (bash)

Needs Python 3.12 with venv support (e.g. `sudo apt install python3.12 python3.12-venv`
on Debian/Ubuntu). `pywin32` is Windows-only and is skipped automatically.

```bash
cd backend
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
cp ../.env.example ../.env           # then edit SANDBOX_MODE / keys
.venv/bin/alembic upgrade head       # create data/app.db
.venv/bin/python -m app.content sync
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

You can also `source .venv/bin/activate` once and then drop the `.venv/bin/`
prefix from every command.

## Frontend (Vue 3 + Vite)

```powershell
cd frontend
npm install
npm run dev        # http://127.0.0.1:5173  (proxies /api to the backend on :8000)
npm test           # unit tests
npm run build      # type check + production build
```

## Check your setup

With both servers running, one read-only command checks everything (Python and packages, Node,
`.env` keys by name only, the database's migrations/integrity/sync state, the sandbox, Docker,
both servers and the `/api` proxy) and prints PASS / WARN / FAIL with a fix for each problem:

```powershell
cd backend
.venv\Scripts\python scripts\doctor.py            # add --build to also build the frontend,
                                                  # --ai to send one tiny test request to your AI provider
```

## Sandbox

Two modes, set with `SANDBOX_MODE` in `.env`:

- `docker` (default): every run is a fresh container with no network, 256 MB
  memory, 64 processes, read-only filesystem, non-root user, no capabilities.
  Build the runner image once from the repo root:

  ```bash
  docker build -f docker/python.Dockerfile -t mocklc-runner-python:3.12 .
  ```

  The command is the same on Windows and Linux. On Linux, either add your user
  to the `docker` group (`sudo usermod -aG docker $USER`, then log out and back in)
  or the backend won't be able to call `docker` without sudo.

- `local`: limits memory, child processes and time. On Windows it uses a Job
  Object; on Linux it uses `setrlimit` and a separate process group.
  **Not isolated**: no network or file protection. Use it until Docker is set up.

## Problems

One YAML file per problem in `content/problems/`. To add one:

```powershell
.venv\Scripts\python -m app.content validate --only my-slug   # runs it in the sandbox
.venv\Scripts\python -m app.content sync
```

```bash
.venv/bin/python -m app.content validate --only my-slug       # Linux
.venv/bin/python -m app.content sync
```

Validation fails unless the reference solution passes every test, agrees with
the brute force on hundreds of random small inputs, and finishes max-size
inputs within the time limit. See `content/problems/0004-pair-to-target.yaml`
for a complete example.

Authoring tip: write hidden tests as `expected: "?"` and run
`.venv\Scripts\python scripts/fill_expected.py ..\content\problems\<file>.yaml`
(Linux: `.venv/bin/python scripts/fill_expected.py ../content/problems/<file>.yaml`)
to fill them from the brute-force solution (only for files you wrote yourself:
it runs that code directly on your machine).

## Tests

```powershell
cd backend
.venv\Scripts\python -m pytest                  # everything (Docker tests skip if Docker is absent)
.venv\Scripts\python -m pytest -n 4             # the same in parallel: ~6 min instead of ~21
.venv\Scripts\python -m pytest -m "not content" # skip validating every problem
.venv\Scripts\python -m pytest -m docker        # only the Docker security tests
```

```bash
cd backend
.venv/bin/python -m pytest                      # Linux, same options as above
.venv/bin/python -m pytest -m "not content"
.venv/bin/python -m pytest -m docker
```

Frontend (from `frontend/`):

```powershell
npm test               # Vitest behaviour tests
npm run build          # type check + production build
npm run test:visual    # pixel-compares pages with the mockups (needs the dev servers running)
npm run test:e2e       # end-to-end: real backend on a throwaway database + offline fake AI
npm run screenshots    # retake the README screenshots (docs/screenshots/)
```

`test:e2e` starts its own backend (port 8100) and frontend (port 5180), so your normal dev
servers can keep running. It never opens `data/app.db` and never calls a real AI.

## AI features (code review, Need Help, tutor chat, LLD interviewer)

All AI calls go through the backend (`backend/app/llm/provider.py`). API keys live only in
the repo-root `.env` file, which is git-ignored. The backend reads them; they are never sent
to the browser, and `/api/llm/status` only says *whether* a key is set.
Without any AI set up, everything else (problems, Run/Submit, progress, reviews) still works.

You can use any of these, each with its own API key:

| Provider | Key in `.env` | Free tier? | Model examples |
|---|---|---|---|
| Claude (Anthropic) | `ANTHROPIC_API_KEY` | no (paid per use) | `claude-sonnet-5-5` (default), `claude-haiku-5-5`, `claude-opus-5-5` |
| OpenAI | `OPENAI_API_KEY` | no | pick from the list on the Settings page |
| Google Gemini | `GEMINI_API_KEY` | yes, with rate limits | `gemini-3.8-flash` (default) |
| OpenAI-compatible services (OpenRouter, Groq, Together, DeepSeek, ...) | `OPENAI_COMPATIBLE_API_KEY` + `OPENAI_COMPATIBLE_BASE_URL` | several offer free models | whatever the service lists |

### Step 1: put a key in `.env`

Open the repo-root `.env` (copy `.env.example` if you don't have one) and add the key for the
provider you want. You can add several; only the chosen one is used.

```
ANTHROPIC_API_KEY=sk-ant-...        # https://platform.claude.com/settings/keys
OPENAI_API_KEY=sk-...               # https://platform.openai.com/api-keys
GEMINI_API_KEY=...                  # https://aistudio.google.com/apikey
OPENAI_COMPATIBLE_API_KEY=...       # e.g. from openrouter.ai or console.groq.com
OPENAI_COMPATIBLE_BASE_URL=https://openrouter.ai/api/v1    # Groq: https://api.groq.com/openai/v1
```

Then **restart the backend** (Ctrl+C on `uvicorn`, start it again): `.env` is read once at start-up.

Notes on the Claude key: it comes from a Claude Console account, separate from a claude.ai
subscription; API usage is billed to the Console account.

### Step 2: pick the provider and model

**Easiest: the Settings page** (`/settings`, linked from the Progress page and from any AI error
message). It lists the providers, shows which ones have a key (never the key itself), and lets you:
- pick a provider and a model (**Load models** fetches the names your key can use),
- **Test connection** (sends one tiny request, so a typo shows up right away),
- **Save**: the choice is stored in your local database and applies to the next AI request,
  no restart needed. **Use .env defaults** clears it.

**Or in `.env`:** `LLM_PROVIDER` (`anthropic` | `openai` | `gemini` | `openai_compatible`) and
`LLM_MODEL`. These are the defaults whenever nothing is saved on the Settings page.
Without `LLM_MODEL`, Claude and Gemini use the default model shown above; OpenAI and
OpenAI-compatible services need a model picked.

`LLM_CALLS_PER_MINUTE` (default 20) caps calls, so a stuck button can't run up a bill.

**Switching to a different key** (another account, or a new key after revoking the old one):
replace the value in `.env` and restart the backend. Nothing else stores keys. Never paste a key
into the app, a chat or any file other than `.env`.

**Free and smaller models** are weaker at code review and LLD grading. Services that don't force
the answer's JSON shape get the shape described in the prompt; the backend checks every answer
and retries once if it comes back malformed. Free tiers allow only a few requests per minute;
the app tells you when you hit that limit.

### Trying the app without any AI

```
LLM_PROVIDER=fake
```
The backend then answers every AI request with offline canned text (marked "offline test
mode" / "Offline fake AI"). Nothing leaves your PC and nothing is billed. It is what the
automated tests use; it is handy for clicking through the AI panels, but the answers are not
real coaching.
