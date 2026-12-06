# MockLeetCode: Requirements Specification

Version 1.1 (2026-12-05; 1.1 adds REQ-EDIT-08 and REQ-NF-07). This document is the single statement of **what the app must do**,
gathered from the README, CLAUDE.md and every request made while building it. Each requirement
has an ID, a testable "shall" statement, and the way it is verified:

- **BB-UI**: black-box test through the browser (Playwright, `frontend/requirements/*.req.ts` and `frontend/e2e/`).
- **BB-API**: black-box test through HTTP only (`backend/tests/blackbox/`, a real server process).
- **WB**: white-box test (unit/integration tests that import the code).
- **CT**: content validation (`python -m app.content validate`, `python -m app.content.audit`).
- **ENV**: the environment check (`python scripts/doctor.py`, from `backend/`).
- **INS**: inspection (read the code or docs; not automatable).

The pass/fail result of every requirement is in `docs/BLACKBOX-REPORT.md` (the traceability
matrix). If behaviour and this document disagree, one of them is a bug: fix the code or update
this document on purpose, never silently.

---

## 1. Scope and users

MockLeetCode is a **single-user, local** interview-practice app. One person runs the backend and
frontend on their own Windows (or Linux) desktop and practises coding-interview problems.
Not in scope: multiple accounts, hosting it for others, phones and small screens,
languages other than Python (plus SQL for the Databases track).

## 2. Definitions

| Term | Meaning |
|---|---|
| Problem | One exercise: description, examples, constraints, starter code, reference solution, tests. Stored as `content/problems/NNNN-slug.yaml`. |
| Track | The kind of practice: Algorithms, Debugging, Refactoring, Design patterns, Databases. |
| Run | Executes your code on the visible tests (or your own input). Free practice; never counts against you. |
| Submit | Executes your code on visible **and hidden** tests and gives the final verdict. |
| Session | One sitting on one problem, from opening it to finishing (solved / gave up). |
| Struggle score | 0-100: how hard the problem was for you this session. |
| Review | A problem scheduled to come back on a date, chosen from the struggle score. |
| Concept | A topic on the roadmap (e.g. hash maps). Problems have one primary concept. |
| LLD | Low-level design: designing the classes of a piece of software. |

---

## 3. Functional requirements

### 3.1 Problems and tracks (REQ-PROB)

| ID | Requirement | Verified by |
|---|---|---|
| REQ-PROB-01 | The app shall offer five tracks: Algorithms (505), Debugging (30), Refactoring (30), Design patterns (27), Databases (30), 622 problems in total. | BB-API, CT |
| REQ-PROB-02 | The Problems page shall list every active problem with number, title, difficulty and your status, filterable by track, difficulty, concept and status. | BB-UI |
| REQ-PROB-03 | Each problem shall show a description, at least one example (input, output, explanation), constraints, and starter code in the editor. | BB-UI, CT |
| REQ-PROB-04 | Every example's output shall equal what the reference solution returns for that input, and every test input shall satisfy the stated constraints. | CT |
| REQ-PROB-05 | Each problem shall have at least 8 hand-written hidden tests. Hidden tests shall never be sent when a problem is opened or Run; only their count is shown. | CT, BB-API |
| REQ-PROB-06 | Run shall execute the code on the visible tests only and report per-test pass/fail with your output and the expected output. | BB-UI, BB-API |
| REQ-PROB-07 | Submit shall execute visible and hidden tests and report one verdict: `passed`, `wrong_answer`, `runtime_error`, `time_limit_exceeded`, `memory_limit_exceeded` or `internal_error`. | BB-API |
| REQ-PROB-08 | When a Submit fails, the app shall show the first failing test (even a hidden one, as LeetCode does, so it can be debugged) and no other hidden test. | BB-API |
| REQ-PROB-09 | An unknown page shall show "PAGE NOT FOUND"; an unknown problem shall show "COULD NOT LOAD THIS PROBLEM" with a link back (UI) and return 404 (API). | BB-UI, BB-API |
| REQ-PROB-10 | Submitted code longer than 64 KB shall be rejected with a clear error. | BB-API |
| REQ-PROB-11 | Debugging problems shall start from buggy code that fails at least one test; Refactoring problems shall start from working code; Databases problems take one read-only SQL query. | CT, BB-API |
| REQ-PROB-12 | A Databases query that tries to modify data (INSERT/UPDATE/DELETE/DROP) shall be rejected, not executed. | BB-API, WB |
| REQ-PROB-13 | You shall be able to star a problem and see the star in the lists. | BB-UI |
| REQ-PROB-14 | Every problem's text shall be original (rewritten), never copied from LeetCode. | INS |

### 3.2 Sandbox (REQ-SBX)

| ID | Requirement | Verified by |
|---|---|---|
| REQ-SBX-01 | User code shall run in a separate process with limits: 2 s per test (+0.75 s grace), 256 MB memory, 16 KB of captured print output per test, 16 MB total output. | WB, BB-API |
| REQ-SBX-02 | An infinite loop shall end with `time_limit_exceeded`, and the server shall stay responsive. | BB-API |
| REQ-SBX-03 | Expected outputs shall never enter the sandbox; judging happens on the host. | WB |
| REQ-SBX-04 | User `print` output shall not be able to forge a result (nonce-prefixed protocol lines). | WB |
| REQ-SBX-05 | In Docker mode the code runs with no network, a read-only filesystem, dropped capabilities and process/memory limits. Local mode (fallback) is documented as **not isolated**. | WB, INS |
| REQ-SBX-06 | A syntax error in the code shall be reported as an error with the message, not as a server failure. | BB-API |

### 3.3 Learning engine: struggle score and reviews (REQ-LEARN)

Values come from `backend/app/learning/config.yaml`.

| ID | Requirement | Verified by |
|---|---|---|
| REQ-LEARN-01 | Each finished session shall get a struggle score = help points (by highest help level: 0/10/20/35/50/70) + 5 per failed Submit (max 20) + overtime (up to 15, full at 2x target: easy 20, medium 35, hard 50 min) + confidence (0/5/15), capped at 100. Giving up scores 100. Run never adds points. | WB, BB-API |
| REQ-LEARN-02 | The next review shall be: score >= 75 -> 1 day; 50-74 -> 3 days; 25-49 -> 7 days; < 25 (clean) -> 14, then 30, then 60 days for consecutive clean solves. | WB, BB-API |
| REQ-LEARN-03 | A problem shall count as mastered after 3 clean solves in a row. | WB |
| REQ-LEARN-04 | A concept's score shall be a recency-weighted average of (100 - struggle) over its last 10 attempts; below 60 it is "weak". | WB |
| REQ-LEARN-05 | When a concept is weak, the app shall also schedule a *different* problem of the same concept (a variant), at most one open per concept. | WB |
| REQ-LEARN-06 | The app shall recommend a next problem, stepping up a difficulty after 2 clean solves at the current one within a concept. | WB, BB-API |
| REQ-LEARN-07 | Reviews that are due shall appear on the dashboard and through `/api/reviews/due`. | BB-UI, BB-API |

### 3.4 Roadmap and lessons (REQ-ROAD)

| ID | Requirement | Verified by |
|---|---|---|
| REQ-ROAD-01 | The Roadmap page shall show the concepts of each track in teaching order with your mastery of each. | BB-UI |
| REQ-ROAD-02 | Concepts with a lesson (the 24 Debugging, Refactoring, Patterns and Databases concepts) shall open it at `/learn/<concept>`. | BB-UI |
| REQ-ROAD-03 | Every concept referenced by a problem shall exist; the prerequisite graph shall have no cycles. | CT, WB |

### 3.5 Interview Prep (REQ-PREP)

| ID | Requirement | Verified by |
|---|---|---|
| REQ-PREP-01 | An "Interview Prep" item in the top navigation shall open `/interview-prep`. | BB-UI |
| REQ-PREP-02 | The page shall list the 110 most commonly reported interview questions, ranked (#1 = most common). | BB-UI, BB-API |
| REQ-PREP-03 | Each question shall show the companies it is reported at; the first, highlighted tag is the company that asks it most. A question may list several companies. | BB-UI, BB-API |
| REQ-PREP-04 | When the app's title differs from the interview name, the row shall show "ASKED AS: <classic name>". The classic name shall describe the same task (reviewed by hand; a variant says so, e.g. "Kth Largest Element in an Array (variant: return all k largest)"). The difficulty shown is the problem's own, so the two cannot disagree. | BB-UI, INS |
| REQ-PREP-05 | You shall be able to filter by company and by difficulty; filters live in the URL (survive reload). | BB-UI |
| REQ-PREP-06 | Each company shall show how many of its questions you have solved. | BB-UI, BB-API |
| REQ-PREP-07 | Clicking a question shall open the normal workspace; progress is shared with the Problems page. | BB-UI |
| REQ-PREP-08 | The page shall state that the data comes from public reports and is a study guide, not official company data. | BB-UI |
| REQ-PREP-09 | Every listed question shall be an existing solve-mode problem, listed once, with only known companies. | CT, WB |

### 3.6 Code autosave (REQ-SAVE)

| ID | Requirement | Verified by |
|---|---|---|
| REQ-SAVE-01 | Code typed in the editor shall be kept when you leave the problem and come back. | BB-UI |
| REQ-SAVE-02 | Leaving immediately after typing shall not lose the last keystrokes (pending saves are flushed on leave / tab close). | BB-UI |
| REQ-SAVE-03 | Code shall be kept in a brand-new browser profile (no local storage), i.e. after closing the browser, clearing site data, or restarting both servers on another day: it is stored in the database. | BB-UI, BB-API |
| REQ-SAVE-04 | When the browser copy and the database copy differ, the newer one shall win. | WB |
| REQ-SAVE-05 | Merely opening a problem (untouched starter code) shall not save anything or mark the problem attempted. | BB-API |
| REQ-SAVE-06 | Reset shall restore the starter code. | BB-UI |
| REQ-SAVE-07 | Stored times shall be UTC and sent with an explicit offset (`+00:00`). | BB-API, WB |

### 3.7 Editor (REQ-EDIT)

| ID | Requirement | Verified by |
|---|---|---|
| REQ-EDIT-01 | After a line ending in `:` (def, class, if/elif/else, for, while, try/except/finally, with), Enter shall indent one level deeper. | BB-UI, WB |
| REQ-EDIT-02 | After `return`, `pass`, `break`, `continue`, `raise`, Enter shall dedent one level. | BB-UI, WB |
| REQ-EDIT-03 | On an ordinary line, Enter shall keep the same indentation. | BB-UI |
| REQ-EDIT-04 | Typing `else:` / `elif ...:` / `except ...:` / `finally:` inside a block body shall move that line one level left (under its `if`/`try`), like VS Code. Known limit (same in VS Code): right after a nested block closed by hand with Shift+Tab, it may stay one level too deep. | BB-UI, WB |
| REQ-EDIT-05 | Indentation shall be 4 spaces; Tab/Shift+Tab indent and dedent. | BB-UI |
| REQ-EDIT-06 | The SQL editor (Databases track) shall not apply the Python indent rules. | BB-UI |
| REQ-EDIT-07 | The code editor (Monaco) shall load only on editor pages; other pages shall not download it. | BB-UI |
| REQ-EDIT-08 | Pasting several lines of Python shall place the block at the cursor's level and keep its own nesting (e.g. an unindented `for` loop pasted into a method body lands inside it, its body one level deeper). | BB-UI, WB |

### 3.8 AI features (REQ-AI)

| ID | Requirement | Verified by |
|---|---|---|
| REQ-AI-01 | After an accepted Submit you can request an AI code review. | BB-API (fake provider) |
| REQ-AI-02 | Need Help shall give help in 5 increasing levels: 1 Questions, 2 Nudge, 3 Steps, 4 Pseudocode, 5 Solution (level 5 only after confirming). The level used feeds the struggle score. | BB-API, WB |
| REQ-AI-03 | A tutor chat shall be available during a session. The step-by-step walkthrough shall open only after you give up on an attempt (before that the API refuses with `not_gave_up`). Both exist for coding problems and LLD questions. | BB-API, BB-UI |
| REQ-AI-04 | Supported providers: Claude, OpenAI, Gemini, OpenAI-compatible; chosen in Settings. | BB-UI, WB |
| REQ-AI-05 | Without any AI configured, everything else (problems, Run/Submit, progress, reviews) shall still work, and AI buttons explain how to set up a key. | BB-UI, BB-API |
| REQ-AI-06 | API keys shall live only in the repo-root `.env`; the API shall report only *whether* a key is set, never its value. | BB-API, ENV |

### 3.9 Low-level design (REQ-LLD)

| ID | Requirement | Verified by |
|---|---|---|
| REQ-LLD-01 | The LLD section shall offer 7 software class-design interview questions: Parking Garage, Elevator Bank Controller, Community Library Lending, Snack Vending Machine, API Rate Limiter, In-Memory Cache with Eviction, Two-Player Chess Game. | BB-API, CT |
| REQ-LLD-02 | Each question asks you to design classes and their interactions (not a database or UI) and runs through the stages clarify -> classes -> relationships -> patterns (and further stages per question). | CT, BB-UI |
| REQ-LLD-03 | The AI interviewer scores five categories (requirements, class design, SOLID, extensibility, edge cases) 0-4 each; the result feeds the struggle score and review schedule. | WB |

### 3.10 Dashboard, Progress, History, Settings (REQ-DASH, REQ-PROG, REQ-HIST, REQ-SET)

| ID | Requirement | Verified by |
|---|---|---|
| REQ-DASH-01 | The dashboard shall show solved counts by difficulty, current streak, acceptance rate, a "resume" card, up to 3 "up next" problems and reviews due. | BB-UI, BB-API |
| REQ-DASH-02 | Solving a problem shall be reflected on the dashboard (solved count) after finishing. | BB-UI |
| REQ-PROG-01 | The Progress page shall show an activity heatmap, weekly charts, list progress and concept scores. | BB-UI |
| REQ-HIST-01 | History shall list past sessions (paged), each openable with its submissions and score breakdown. | BB-UI, BB-API |
| REQ-SET-01 | Settings shall let you pick the AI provider and model. The time zone used for "days" (streaks, heatmap) is a setting through `PATCH /api/settings`; an unknown zone is rejected with 422. | BB-UI, BB-API |
| REQ-NAV-01 | The top navigation shall show Home, Problems, Interview Prep, LLD, Roadmap and Progress. History is reached from Progress ("HISTORY ->"), Settings from Progress and every AI error ("AI settings ->"). | BB-UI |

### 3.11 Data (REQ-DATA)

| ID | Requirement | Verified by |
|---|---|---|
| REQ-DATA-01 | All data shall be stored locally in `data/app.db` (SQLite); nothing about you is sent anywhere except the code/problem text sent to your chosen AI provider when you use an AI feature. | INS, BB-UI (offline check) |
| REQ-DATA-02 | The app shall work fully offline when AI is not used (no external requests from the browser). | BB-UI |
| REQ-DATA-03 | Schema changes shall go through Alembic migrations that never lose data; back up with the SQLite backup API before migrating. | WB, INS |
| REQ-DATA-04 | The database shall pass `integrity_check` and `foreign_key_check`; its problem set shall match the YAML files. | ENV |

## 4. Non-functional requirements (REQ-NF)

| ID | Requirement | Verified by |
|---|---|---|
| REQ-NF-01 | Desktop only (designed for 1440x960 and up); no phone layout. | INS |
| REQ-NF-02 | Solutions in Python 3.12 only (plus SQLite SQL for Databases). | INS, CT |
| REQ-NF-03 | The dashboard shall be served with a bounded number of SQL queries (budget test), and opening a problem shall not load its hidden tests. | WB |
| REQ-NF-04 | The initial JavaScript bundle shall stay small (Monaco excluded, ~150 KB). | ENV |
| REQ-NF-05 | Pages shall load and API calls on the problem list respond in under 1 s on the full catalogue. | BB-API |
| REQ-NF-06 | Setup shall be checkable with one command that reports PASS/FAIL per component without printing secrets. | ENV |
| REQ-NF-07 | When the backend is unreachable, pages and buttons shall say so in one plain message ("Could not reach the server. Is the backend running?"), never a raw browser or proxy error such as "Failed to fetch" or "Bad Gateway". | BB-UI, WB |

## 5. Known limitations (accepted)

- **Time limits vs. brute force.** For 324 problems a brute-force solution also finishes the
  largest generated input within the time limit (validator warning), so the limit does not
  force the optimal algorithm. Python's speed makes inputs big enough to separate them slow to
  generate and judge. Complexity is taught through the hints, the AI review and the reference
  complexity instead.
- **100 problems have no random generator** (mostly SQL, design and practice-track problems):
  they rely on their 8+ hand-written hidden tests.
- **Editor dedent (REQ-EDIT-04)** works one level at a time relative to the line above, like
  VS Code's built-in rules.
- **Pasted code (REQ-EDIT-08)** is placed by the first pasted line and the indent rules; the
  editor cannot know where a block copied from an unusual depth "should" go beyond that, so a
  rare paste may still need one Tab or Shift+Tab.

## 6. Out of scope
Accounts and logins, multi-user, contests, community solutions, mobile, languages beyond Python/SQL,
official company question data.
