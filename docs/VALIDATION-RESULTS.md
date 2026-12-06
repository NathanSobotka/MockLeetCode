# Validation results (2026-12-05)

One-page summary of every check run on MockLeetCode. Full detail: [BLACKBOX-REPORT.md](BLACKBOX-REPORT.md) · requirements: [SPECIFICATION.md](SPECIFICATION.md)

## At a glance

| | Result |
|---|---|
| ✅ Requirements | **77 / 80 pass by test** · 3 checked by reading · **0 fail** |
| ✅ Tests run | **1,172 passed · 0 failed** |
| ✅ Problems | **622 / 622 valid** |
| ✅ Content audit | **0 findings** (1,096 constraint checks) |
| ✅ Environment | **19 PASS · 0 FAIL** · 1 warning (Docker off) |
| 🐞 Found and fixed | **3** app bugs · **52** content issues |
| 🔒 Your practice data | **untouched** (4 submissions, 1 session, before and after) |

## Requirements

```mermaid
pie showData title 80 requirements
    "Pass (automated test)" : 77
    "Pass (checked by reading)" : 3
    "Fail" : 0
```

| Area | Reqs | Result |
|---|---:|---|
| Problems, sandbox, learning engine | 27 | ✅ all pass |
| Roadmap, Interview Prep, autosave | 19 | ✅ all pass |
| Editor (indent, paste, SQL) | 8 | ✅ all pass |
| AI, LLD, pages, settings, data | 19 | ✅ all pass |
| Non-functional (speed, offline errors) | 7 | ✅ all pass |

## Tests

| Suite | Passed | Failed | Skipped | Time |
|---|---:|---:|---:|---:|
| Backend (pytest, incl. black-box) | **991** | 0 | 26 (need Docker) | 6 min 27 s |
| Frontend unit (vitest) | **151** | 0 | 0 | ~30 s |
| End-to-end (browser) | **19** | 0 | 0 | ~2 min |
| Requirement tests (browser) | **11** | 0 | 0 | ~1 min |
| **Total** | **1,172** | **0** | 26 | |

## Problem content

```mermaid
xychart-beta
    title "Problems checked by track (all valid)"
    x-axis ["Solve", "Debug", "Refactor", "SQL", "Pattern"]
    y-axis "Problems" 0 --> 550
    bar [505, 30, 30, 30, 27]
```

| Check | Count | Result |
|---|---:|---|
| Problems executed (reference passes every test) | 622 | ✅ 622 valid |
| Constraint checks on every test input | 1,096 | ✅ 0 violations, 0 unreadable |
| Consistency (names, types, shapes, edges, text, SQL order) | 622 | ✅ 0 findings |
| Example explanations re-checked by hand | 55 | ✅ all correct |
| LLD questions | 7 | ✅ valid, all state "classes, not a database or UI" |
| Interview Prep "asked as" names reviewed | 23 | ✅ 22 match · 1 relabelled as a variant |

## What was found and fixed

```mermaid
xychart-beta
    title "Issues fixed, by kind"
    x-axis ["Unnamed params", "LLD scope", "Text", "Tests/constraints", "App bugs", "Prep label"]
    y-axis "Issues" 0 --> 45
    bar [40, 6, 3, 2, 3, 1]
```

| Fix | Where |
|---|---|
| 🐞 **Paste lost indentation**: pasted lines landed at column 0 | Editor (`pythonEditing.ts`) |
| 🐞 **Backend down showed "Bad Gateway"**: now one clear message | All pages (`api/client.ts`) |
| 🐞 `else:` / `except:` didn't snap back while typing | Editor |
| 40 descriptions never named their input | Problem text |
| 6 LLD prompts didn't rule out database/UI design | LLD |
| 3 explanations: bare brackets, mismatched wording | Problem text |
| 2 tests and constraints: a missing one-letter test, a constraint naming a wrong input | Problems |
| 1 Interview Prep label overclaimed ("Kth Largest") | Interview Prep |

## Environment check (`scripts/doctor.py`)

| Component | Status |
|---|---|
| Python, Node, packages | ✅ |
| `.env` (key names only, never values) | ✅ |
| Database (migrations, integrity, 622 synced) | ✅ |
| Sandbox (local mode) | ✅ |
| Docker sandbox | ⚠️ not running: local mode is **not isolated** |
| Backend :8000, frontend :5173, proxy | ✅ |

## How it was tested

| Method | What it means | Used for |
|---|---|---|
| **Black box (API)** | Real server process, HTTP only, no internal code | Scores, verdicts, limits, no-AI mode |
| **Black box (browser)** | Real browser clicking the real UI | Pages, filters, editor, error messages |
| **Boundary values** | Test right at each limit | Score bands 15/35/50/75/100, 64 KB code, 16 KB output |
| **Error guessing** | Try what could break | Backend down, no AI key, unknown pages, SQL `DROP` |
| **Content validation** | Run every problem's reference solution | All 622 problems |

Every test ran on a **throwaway copy** of the database, and no request left the machine.

## Known limits (accepted)

| Limit | Why |
|---|---|
| 324 problems: brute force also beats the time limit | Python too slow to generate separating inputs |
| 100 problems have no random-test generator | Mostly SQL/design: 8+ hand-written hidden tests instead |
| Docker sandbox not running | Local mode works but isn't isolated |
| Editor dedent is one level relative to the line above | Same as VS Code |
