# Continuation prompt (paste this into a new Claude Code session in C:\MockLeetCode)

> Updated by Claude after every finished batch. Status line below is the source of truth.

**Latest (2026-12-05, features):** Interview Prep page (/interview-prep; content/interview_prep.yaml, 110 questions with company tags; api/problems.py interview_prep; InterviewPrepView.vue). Editor autosave to browser + DB (useCodeDraft.ts, PUT /problems/{slug}/code, migration 80cdfa2c0f94 adds problem_progress.code_saved_at; DB backup data/app.db.bak-2026-12-05-code-autosave). UTCDateTime is now a TypeDecorator (datetimes were naive on SQLite). README screenshots via `npm run screenshots` (e2e_server.py --demo: content-only copy of app.db). Shared: utils/format.ts DIFF_COLOR/listStatus, global .pill-seg styles.
**Latest (2026-12-05, optimization DONE):** plan in ~/.claude/plans/pasted-content-id-1165-*.md. DB: migration 4c7abcd07b58 (CompressedJSON test_cases, query indexes), SQLITE_PRAGMAS, services/testcases.py (Problem.test_cases lazy=raise), python -m app.db.maintain (42.3->16.2 MB), old backups in data/archive/. Backend: batched learning/stats/history/LLD-list queries (finish_session 30->23 queries, dashboard 26, both guarded by budget tests), problem list load_only, custom Run runs user+reference concurrently, GZip, exception handlers in main.py replace per-endpoint try/except (CoachError/LLMError/ProblemNotFound), services/threads.py shared by coach/lld/walkthrough, sync.py hash dict + one deactivate UPDATE, pytest-xdist (pytest -n 4). Frontend: Monaco lazy (codeEditor.ts -> monacoSetup.ts; entry 4.3 MB -> 148 KB), shared queryClient with staleTime 30s + invalidate-on-write in request(), utils/format.ts shortDate. e2e editor test types at 20 ms/key (Monaco 0.58 drops indent rules at 0 ms). Skipped deliberately: Concept lesson_md deferral (48 KB total), Run stdout trimming (1.1 KB avg), slim Monaco language build, manualChunks, useSubmissions composable, validator thread pool (xdist covers it).
**Latest fixes (2026-12-04):** migration 7b1d2c9e4f05 had cascade-deleted child rows of problems (FK ON during batch rebuild); user DB restored from data/app.db.bak-2026-12-04-databases, env.py now disables FKs during migrations (+ regression test); damaged copy kept as data/app.db.damaged-2026-12-04. Roadmap counts = each problem once under its primary concept within its track (history._primary_counts; tagged_count kept). 'practise' -> 'practice' everywhere.
**Status (2026-12-04):** Databases track DONE: 30 SQL problems (4001-4030, 10/12/8), kind+mode "sql",
6 concepts sql-* (orders 401-406) with lessons, harness run_sql (read-only authorizer), LanguageSpec "sql", migration
7b1d2c9e4f05 (ck_problems_kind adds sql; user DB migrated + synced, backup data/app.db.bak-2026-12-04-databases).
Also: Problems list + concept list scroll inside their cards; LLD added to the main nav. 622 problems total.
Docker runner image must be rebuilt (harness changed) once Docker is installed.
**Earlier status:** ALL PHASES (1-11) COMPLETE + optional timer DONE (2026-12-04). 592 problems: 505 algorithms, 30 debug
(1001-1030), 30 refactor (2001-2030), 27 design patterns (3001-3027, all 23 GoF + DI/Repository/Null Object/
Specification); 28 concepts in 4 tracks with 18 lessons (content/lessons/). User DB migrated to 3920e333ea25 and
synced. NEXT: nothing planned; ask the user. Content generator scripts were scratch-only (not in the repo): to add
more debug/refactor/pattern problems copy an existing YAML (validator checks: debug starter fails a test; refactor
starter passes all; pattern structure_check accepts the reference). PHASE 5 COMPLETE (2026-12-04): 505 problems (475 classics + 30 originals), all validated
(505/505, 323 informational "brute force also fast" warnings) and synced. Coverage in content/COVERAGE.md.
Tests: backend 713 passed / 13 skipped (docker not installed); frontend 54 passed; build OK.
Deferred to an Opus session (need harness support): 141, 142, 160, 138, 237, 173, 297, 133.
Phase 6 (Bento glass redesign, docs/ui-redesign-prompt.md, mockups docs/design/bento/), IN PROGRESS:
  DONE: tokens + shared classes (src/style.css), fonts (index.html), components/bento/{GlassCard,BentoNav,AppHeader,
  AcceptanceRing,monacoTheme.ts}, Dashboard (+ DashboardView.test.ts), backend dashboard fields (acceptance, week_minutes,
  sessions_total, resume, up_next; progress.acceptance), Playwright visual tests (npm run test:visual, Edge channel,
  fixtures in frontend/visual/fixtures, pixel diff vs docs/design/bento/*.png; Dashboard diff 0.22%).
  Pages opt in with route meta {bento: true} (App.vue hides the old top bar for them).
  User approved the Dashboard (2026-12-04): LLD/History not in the 4-item nav is fine; TODAY/TONIGHT by hour is fine;
  fonts are now bundled via @fontsource (offline; visual tests assert no external requests).
  DONE: Problems page (+ProblemListView.test.ts, visual test). Backend: problems.number column (migration 86a934bc2976,
  filled from file names by sync; list sorted by number). User DB backed up to data/app.db.bak-2026-12-04 before migrating.
  DONE: Workspace + Result (WorkspaceView.vue rebuilt on the 3-column Bento grid; result screen =
  components/workspace/SubmissionResult.vue shown after Submit, FIX CODE returns; TestsCard (rows expand, custom
  input), SessionStrip (confidence prompt / finished summary; replaces SessionBar), AiPanel = ASK CLAUDE card
  (ChatPanel restyled, exposes ask(); "Next hint" only opens Need Help). Removed SessionBar/ProblemPanel/ResultsPanel.
  Tests: src/components/workspace/workspace.test.ts; visual/workspace.visual.ts (fixture workspace.json; <3% diff).
  DONE: Roadmap (visual/roadmap.visual.ts) and Progress (rows 1-2 = mockup; row 3 weekly charts/table, totals,
  interview lists; recent attempts link to History; ProgressView.test.ts; chart tokens in charts/viz.css recoloured).
  visual/compare.ts diffRatio(shot, png, tol, rows?) can limit the diff to the top N rows.
  DONE: History, LLD list, LLD workspace (no mockups; same Bento pieces), NotFound; StageStepper/LldTranscript/
  LldComposer/HelpPanel/WalkthroughPanel/LldResult recoloured. Old top bar, route meta.bento, splitpanes (package
  + CSS), SessionBar/ProblemPanel/ResultsPanel/StatTile/MeterRow/ActivityHeatmap/ConceptStatus removed.
  useWorkSession now built on useActiveTime (+ useWorkSession.test.ts). Playwright runs with workers: 1 (parallel
  headless Edge rendered the blurred glass differently under load -> flaky pixel diffs).
  PHASE 6 COMPLETE (2026-12-04): vitest 79/79, vue-tsc + build OK, visual 25/25, backend 208 passed / 13 skipped.
  Dev helpers: visual/_peek.mjs (route screenshot), visual/_peekws.mjs (workspace: Run, optional Submit).
NEXT: Phase 7 (end-to-end tests), see the Phase 7 section below.
  Dev helper: node visual/_peek.mjs <route> <fixture> <width> <out.png> (MSYS_NO_PATHCONV=1 in Git Bash).


---

## Prompt

Continue MockLeetCode Phase 5, then Phase 6. Read `CLAUDE.md`, `content/CLASSICS.md` (roster: done batches,
skipped duplicates) and the plan file in `~/.claude/plans/` before starting. Work through every remaining batch
without stopping between batches; update `content/CLASSICS.md` and this file's Status line after each batch.

### Phase 5: remaining classic problems (~480 total target, batches of ~25, one concept each)
Remaining batch plan (adjust counts so every concept ends with ≥ 20 problems; total ≥ 500 problems):
4 binary search · 5 linked lists · 6–7 trees (incl. BST, trie) · 8 heaps · 9 intervals · 10 greedy ·
11–12 graphs (BFS/DFS, topo sort, shortest paths, union-find) · 13 backtracking · 14–16 dynamic programming
(1D, grid/2D, strings/knapsack) · 17 strings · 18–19 extras (math, bit manipulation, design) to fill concepts.
Concept slugs available (content/concepts.yaml): arrays strings hash-maps two-pointers sliding-window stacks
queues linked-lists binary-search trees heaps intervals greedy graphs backtracking dynamic-programming.

Per-problem workflow (all commands from `backend/` with `.venv/Scripts/python.exe`):
1. Write `content/problems/NNNN-<slug>.yaml` (template: any of 0031–0105). Classic = original wording only,
   `source: classic`, `leetcode: {number, url}`. Never copy LeetCode text, examples or sample tests (check every
   example/hidden input you write is not LeetCode's sample). Include reference, an independent obviously-correct
   `brute_force`, `generator(rng, size)` (small/large/max; compute size-specific values lazily, NOT inside a
   dict literal of rng calls), hints 1–4, ≥ 3 visible-ish + ≥ 8 hidden tests written as one-line `- input: {...}`
   WITHOUT expected.
2. `python -m app.content fill --only NNNN` → computes expected from the brute force, refuses if reference disagrees.
3. `python -m app.content validate --only NNNN` → fix any failure (wrong worked example, generator bug, etc.).
4. After the batch: `python -m app.content sync`, then `pytest -m content -p no:cacheprovider` must be all green.
Formats: in-place problems use `signature.mutates: <param>`; multiple valid answers use
`comparator: {type: checker, code: "def check(input, expected, actual): ..."}` (or `unordered` /
`unordered_nested`); design problems use `kind: class`, `signature.class_name`, inputs
`{operations: [...], arguments: [[...], ...]}`, expected = list of return values with null for constructor.
Interactive problems (isBadVersion, guess API) are skipped or reframed as plain functions.

Duplicates of originals to skip: 125, 167, 643, 20, 2073, 206, 35, 104, 703/215-style k-largest, 252, 49, 340,
739/496 next-greater, 19, 33, 637, 200, 210, 39, 45, 56, 322, 76, 23, 787, 51/52, 72, 84.

At the end of Phase 5: coverage report (problems per concept × difficulty, from the DB), full `pytest` and
`npm test` / `npm run build` in `frontend/`, and a plain-language summary of decisions.

Deferred (needs a harness change: Opus, sandbox work): linked-list problems whose input has a cycle, a shared
tail, or random pointers (141, 142, 160, 138, 237); likewise graph problems whose input is a node object (133 Clone
Graph) and tree problems needing node references (236 LCA uses values, so it is fine). Add an input-construction
option to `harness.py` (e.g. `{values, pos}` for cycles), rebuild the runner image, then author them.

### Phase 6: "Bento glass" UI redesign
Execute `docs/ui-redesign-prompt.md`. Mockups: `docs/design/bento/*.dc.html` + PNGs (1440×960) for Dashboard,
Problems, Workspace, Result, Roadmap, Progress. Restyle every page (including LLD workspace and History, which
have no mockup) without changing behaviour, routes or existing tests. Add frontend tests: Vitest behaviour tests per
restyled screen, plus visual tests (e.g. Playwright) rendering each page at 1440×960 with fixed fake API data and
pixel-diffing against the mockups. Also refactor `useWorkSession` to use the `useActiveTime` composable.
After the phase: run all tests, show how to try it, explain decisions.

### Phase 7: end-to-end tests (user-added)
PHASE 7 COMPLETE (2026-12-04): `npm run test:e2e` (frontend/playwright.e2e.config.ts, tests in frontend/e2e/*.e2e.ts)
starts backend/scripts/e2e_server.py on :8100 (fresh temp DB, problems 0004/0006/0015 + LLD, SANDBOX_MODE=local,
LLM_PROVIDER=fake -> OfflineFakeProvider) and the production build via vite preview on :5180 (API_TARGET proxy).
5 flows pass: solve (Run/Submit/review/confidence -> Progress/History 14 days), fail -> Ask Claude why -> Need Help
-> Give Up -> walkthrough (History 1 day), Roadmap -> Practice, LLD interview graded 50%, Dashboard reflects it.
Real data/app.db verified untouched. Also: vitest 79, visual 17 (desktop widths only), backend 212.
Real-browser Playwright tests of whole flows against the REAL backend + frontend, never the user's data/app.db:
- Throwaway DB: start uvicorn with DATABASE_URL pointing at a temp file, run `alembic upgrade head` + content sync
  (a small `--only` subset is enough) into it; SANDBOX_MODE=local (Docker not installed).
- Mocked LLM: the backend must use a fake provider in this mode (no API key, no network); add a settings switch
  (e.g. LLM_PROVIDER=fake) if none exists, returning canned help/chat/review/grading JSON.
- Separate Playwright project/config (frontend/e2e/, own ports e.g. 8100/5180 so the dev servers keep running).
- Flows: open problem -> Run -> Submit fail -> result screen -> Fix code -> Submit pass -> confidence -> review;
  Need Help levels (only on press) -> Give Up -> walkthrough; Dashboard/Progress/History reflect it; review
  scheduling; LLD session (answer, advance, finish, grade); Roadmap navigation; offline (no external requests).

### Phase 8: multiple AI providers via API keys (user-added 2026-12-04; run on Opus)
API keys only: NO local LLM (user decision 2026-12-04; free API tiers cover that need).
- Providers behind the existing LLMProvider protocol (json(schema) + chat) in backend/app/llm/:
  anthropic (existing), openai, gemini, and openai_compatible (hosted OpenAI-style APIs such as
  OpenRouter or Groq, which offer free models: base URL + key). LLM_PROVIDER selects the default;
  keep "fake" for tests.
- Keys only in the repo-root .env (ANTHROPIC_API_KEY, OPENAI_API_KEY, GEMINI_API_KEY,
  OPENAI_COMPATIBLE_API_KEY + OPENAI_COMPATIBLE_BASE_URL); never sent to or shown in the browser.
- Settings page: lists configured providers (from /api/llm/status, booleans only) and lets you
  pick provider + model, stored in the settings row; falls back to LLM_PROVIDER / LLM_MODEL.
- Structured output: native JSON-schema mode where the provider has it; otherwise schema in the
  prompt + validation + one retry. Map each provider's auth / rate-limit / outage errors to
  LLMUnavailable / LLMRateLimited / LLMError with friendly messages.
- Verify SDK usage against current docs (claude-api skill for Anthropic; official OpenAI and
  Google SDK docs) before writing code. Unit tests with mocked SDK/HTTP; e2e keeps LLM_PROVIDER=fake.
- Update README "AI features" (remove the local-model plan, document each provider's key) and
  .env.example.
PHASE 8 COMPLETE (2026-12-04, Opus):
- backend/app/llm/errors.py (LLMError/Unavailable/RateLimited); openai_compat.py OpenAICompatProvider (official
  openai SDK 2.54 chat.completions; native json_schema, strict only for OpenAI; falls back to schema-in-prompt
  when a service rejects response_format; local validate() + one retry; SDK errors -> friendly messages;
  list_models strips Gemini's "models/" prefix). provider.py: PROVIDERS registry (anthropic, openai, gemini via
  https://generativelanguage.googleapis.com/v1beta/openai/ default gemini-3.8-flash, openai_compatible via
  OPENAI_COMPATIBLE_BASE_URL), current_choice() = Settings-page choice > LLM_PROVIDER/LLM_MODEL > provider
  default (LLM_PROVIDER=fake always wins), client cached per (provider, model), llm_status lists providers
  with configured booleans only. Settings row gained llm_provider/llm_model (migration b7d1e5a0c3f2); loaded
  by a startup hook (uses get_db overrides, so tests read their temp DB).
- API: PUT /api/llm/choice, GET /api/llm/models?provider=, POST /api/llm/test.
- Frontend: /settings (SettingsView.vue: radiogroup of providers, model box + Load models datalist, Test
  connection, Save (disabled without a key), Use .env defaults); "AI settings →" link in every AI error box
  and in the Progress TOTALS card. Nav unchanged (mockup).
- Tests: backend tests/unit/test_providers.py (real SDK over httpx.MockTransport), tests/integration/
  test_llm_settings_api.py; SettingsView.test.ts; e2e/settings.e2e.ts. Totals: backend 235 passed / 13
  skipped, vitest 84, visual 17, e2e 6. User DB backed up to data/app.db.bak-2026-12-04-phase8, migrated.
- Known: the workspace card still says "ASK CLAUDE" (mockup text) whichever provider answers.

### Optional timer (user request 2026-12-04) - DONE
work_sessions.timer_from_seconds (NULL = untimed; migration c4a9f2d81e37, old rows set 0). POST /api/problems/{slug}/session
{timed}; POST /api/sessions/{id}/timer starts it mid-attempt (counts from then, can't be switched off). Struggle overtime
uses only timed seconds (learning/service.py timed_seconds). Frontend: composables/useTimedPref.ts (localStorage
mocklc:timed, default OFF), "⏱ TIMER ON/OFF" on the Problems list head, "⏱ START TIMER" in the workspace header.
Run vs Submit already existed (user asked; Run = visible tests + custom input, unscored).

### Phases 9-11 (user-added 2026-12-04): debugging, refactoring, design patterns (+ learning for each) - DONE
Built: schema/validator/sync/migration 3920e333ea25; services/practice.py scoring (debug 0.5 fix + 0.5 rubric;
refactor 0.4 metrics + 0.6 rubric; pattern 0.4 structure + 0.6 rubric); coach RUBRICS; /api/concepts/{slug},
/api/roadmap?track=, /api/problems?mode=; track totals count problems once by mode (history.MODE_TRACK).
Frontend: Problems TRACK switch, Roadmap track buttons + Learn link, LearnView (/learn/:slug), ModeBanner,
QualityCard on the result screen (updates when the rubric review arrives), RubricView. Schema allows `dict` params.
Tests: e2e debug.e2e.ts (debug flow + roadmap track), practice.test.ts, test_practice*.py.
Original design notes:
User numbered design patterns "Phase 12"; renumbered to 11 (no gap). Opus for the foundation/scoring; content
batches are routine (Sonnet per the model rule; ask before switching).
Shared foundation (build once, Phase 9a):
- ProblemSpec.mode: solve (default) | debug | refactor | pattern -> problems.mode column. Same workspace, Run
  (visible tests) / Submit (all tests), struggle score, reviews, spaced repetition, Need Help levels, walkthrough.
- Tracks: concepts.yaml gains `track: algorithms|debugging|refactoring|patterns` and `lesson` (file under
  content/lessons/<slug>.md: explanation, worked example, checklist, common mistakes). DB concepts.track +
  concepts.lesson_md. Learning UI: /learn/<concept> page (lesson + its practice problems, ordered easy->hard);
  Roadmap shows one section per track; Problems page gets a TRACK segmented control (mode filter in the URL).
- Debug (Phase 9): starter_code = the buggy program (prefilled in the editor). `bug: {lines: [..], summary}`.
  Validator: buggy code loads, FAILS >= 1 test (visible or hidden) and never passes all; reference passes all.
  Scoring = tests (pass/fail as usual) + "lines changed" (difflib vs the buggy code, shown next to the ideal
  fix size; big rewrites are flagged, not failed). Hints: 1 where to look, 2 the symptom, 3 the line, 4 the fix.
  Target ~30 problems (10 easy / 12 medium / 8 hard): off-by-one, wrong comparison, mutable default, aliasing,
  integer division, shadowing, wrong base case, missing return, loop variable capture, mutation while iterating...
- Refactor (Phase 10): starter_code = WORKING but messy code; `refactor_goals: [..]`. Validator: starter passes
  all tests. On Submit (tests must pass): host-side metrics via ast.parse (parse only, never exec): longest
  function, max nesting, branch count (cyclomatic), duplicated lines, one-letter names -> before/after table;
  plus an AI rubric (readability, structure, naming, duplication/goals met; 0-4 each, schema-checked like LLD
  grading). Refactor score 0-100 = 40% metrics improvement + 60% rubric (metrics-only with a note if no AI).
  Stored on the submission (quality_score + quality JSON). ~30 problems.
- Patterns (Phase 11): all 23 GoF patterns (creational 5, structural 7, behavioural 11) at least one problem
  each, plus a few modern ones (dependency injection, repository, strategy-via-functions). `pattern: <slug>`;
  behaviour tests (kind: class); optional trusted host `structure_check(tree, source) -> list[str]` (ast);
  AI rubric (pattern applied correctly, SOLID, readability). Score = tests gate + structure + rubric.
- Learning for all three: one lesson per concept (debugging techniques: reading tracebacks, print/assert
  bisection, invariants, edge-case tables...; refactoring moves: extract function, rename, guard clauses,
  replace conditional with dict/polymorphism, remove duplication, introduce parameter object...; one lesson per
  pattern with intent, UML-ish Mermaid diagram, Python example, when NOT to use it).

### Layout
Desktop only (user decision 2026-12-04): no phone layout work; no 390px tests.

### Rules
- Model: Sonnet for content/pages; if a bug survives two fix attempts, recommend switching to Opus and wait.
- Never print the API key; it lives only in the git-ignored repo-root `.env`.
- Write in-depth explanatory notes (the user is a student).
