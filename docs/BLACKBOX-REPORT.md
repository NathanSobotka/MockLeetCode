# Black-box requirements test report

Generated 2026-12-05 by `backend/scripts/requirements_report.py` from the actual test
results; do not edit by hand. Requirements: `docs/SPECIFICATION.md`.

## Summary

**77 PASS, 0 FAIL, 3 INSPECTED, 0 NOT COVERED** of 80 requirements.

| Suite | Passed | Failed | Skipped |
|---|---|---|---|
| pytest | 991 | 0 | 26 |
| vitest | 151 | 0 | 0 |
| e2e | 19 | 0 | 0 |
| browser-req | 11 | 0 | 0 |

- Content validation: `622/622 problems valid  (1073.1s)`
- Content audit: `1096 constraint checks, 0 unparsed; 478 explanations; 0 constraint findings, 55 explanation flags, 0 consistency findings`
- Environment check: `19 passed, 1 warnings, 0 failed`

## How the black-box tests work

The application is tested from the outside only, against a **throwaway server**
(`backend/scripts/e2e_server.py --demo`): the full catalogue copied read-only from `data/app.db`,
none of your activity, the local sandbox and an offline fake AI (no key, nothing billed).
Your practice database is never written by any test.

- **API black box** (`backend/tests/blackbox/`, pytest + httpx): the server runs as a separate
  process and is called over HTTP; nothing from `app` is imported.
- **Browser black box** (`frontend/requirements/`, Playwright + Edge): the production build is
  driven through its UI; any request leaving the machine is blocked and recorded.
- **Techniques:** equivalence classes (correct / wrong / crashing / non-terminating / oversized
  code), boundary values (struggle score bands 15 | 35 | 50 | 75 | 100 around the 25/50/75
  thresholds; 64 KB code limit; 16 KB print cap), state transitions (new -> attempted -> solved;
  help levels 0 -> 5 with the level-5 confirmation gate; give up -> walkthrough), and error
  guessing (unknown pages and problems, SQL writes, unknown time zone, walkthrough too early).
- Existing white-box suites (unit/integration, vitest) and the earlier e2e flows are mapped to
  the same requirement IDs, so each row shows all of its evidence.

## Traceability matrix

| Requirement | Result | Verified by (spec) | Evidence |
|---|---|---|---|
| REQ-PROB-01 | PASS | BB-API, CT | 1/1 tests (pytest); content validation + audit |
| REQ-PROB-02 | PASS | BB-UI | 7/7 tests (browser-req, pytest, vitest) |
| REQ-PROB-03 | PASS | BB-UI, CT | 32/32 tests (pytest); content validation + audit |
| REQ-PROB-04 | PASS | CT | 654/654 tests (pytest); content validation + audit |
| REQ-PROB-05 | PASS | CT, BB-API | 624/624 tests (pytest); content validation + audit |
| REQ-PROB-06 | PASS | BB-UI, BB-API | 2/2 tests (e2e, pytest) |
| REQ-PROB-07 | PASS | BB-API | 17/17 tests (e2e, pytest) |
| REQ-PROB-08 | PASS | BB-API | 2/2 tests (pytest) |
| REQ-PROB-09 | PASS | BB-UI, BB-API | 2/2 tests (browser-req, pytest) |
| REQ-PROB-10 | PASS | BB-API | 1/1 tests (pytest) |
| REQ-PROB-11 | PASS | CT, BB-API | 629/629 tests (e2e, pytest); content validation + audit |
| REQ-PROB-12 | PASS | BB-API, WB | 18/18 tests (pytest) |
| REQ-PROB-13 | PASS | BB-UI | 1/1 tests (browser-req) |
| REQ-PROB-14 | INSPECTED | INS | inspection |
| REQ-SBX-01 | PASS | WB, BB-API | 7/7 tests (pytest) |
| REQ-SBX-02 | PASS | BB-API | 1/1 tests (pytest) |
| REQ-SBX-03 | PASS | WB | 7/7 tests (pytest) |
| REQ-SBX-04 | PASS | WB | 7/7 tests (pytest) |
| REQ-SBX-05 | PASS | WB, INS | 7/7 tests (pytest); inspection |
| REQ-SBX-06 | PASS | BB-API | 1/1 tests (pytest) |
| REQ-LEARN-01 | PASS | WB, BB-API | 83/83 tests (e2e, pytest) |
| REQ-LEARN-02 | PASS | WB, BB-API | 81/81 tests (pytest) |
| REQ-LEARN-03 | PASS | WB | 97/97 tests (pytest) |
| REQ-LEARN-04 | PASS | WB | 76/76 tests (pytest) |
| REQ-LEARN-05 | PASS | WB | 97/97 tests (pytest) |
| REQ-LEARN-06 | PASS | WB, BB-API | 98/98 tests (pytest) |
| REQ-LEARN-07 | PASS | BB-UI, BB-API | 1/1 tests (pytest) |
| REQ-ROAD-01 | PASS | BB-UI | 2/2 tests (browser-req, e2e) |
| REQ-ROAD-02 | PASS | BB-UI | 2/2 tests (browser-req, e2e) |
| REQ-ROAD-03 | PASS | CT, WB | 8/8 tests (pytest); content validation + audit |
| REQ-PREP-01 | PASS | BB-UI | 1/1 tests (browser-req) |
| REQ-PREP-02 | PASS | BB-UI, BB-API | 3/3 tests (browser-req, pytest) |
| REQ-PREP-03 | PASS | BB-UI, BB-API | 4/4 tests (browser-req, e2e, pytest) |
| REQ-PREP-04 | PASS | BB-UI, INS | 1/1 tests (browser-req) |
| REQ-PREP-05 | PASS | BB-UI | 2/2 tests (browser-req, e2e) |
| REQ-PREP-06 | PASS | BB-UI, BB-API | 2/2 tests (browser-req, pytest) |
| REQ-PREP-07 | PASS | BB-UI | 3/3 tests (browser-req, e2e, pytest) |
| REQ-PREP-08 | PASS | BB-UI | 1/1 tests (browser-req) |
| REQ-PREP-09 | PASS | CT, WB | 3/3 tests (pytest); content validation + audit |
| REQ-SAVE-01 | PASS | BB-UI | 1/1 tests (e2e) |
| REQ-SAVE-02 | PASS | BB-UI | 1/1 tests (e2e) |
| REQ-SAVE-03 | PASS | BB-UI, BB-API | 3/3 tests (e2e, pytest) |
| REQ-SAVE-04 | PASS | WB | 9/9 tests (vitest) |
| REQ-SAVE-05 | PASS | BB-API | 10/10 tests (pytest, vitest) |
| REQ-SAVE-06 | PASS | BB-UI | 1/1 tests (browser-req) |
| REQ-SAVE-07 | PASS | BB-API, WB | 2/2 tests (pytest) |
| REQ-EDIT-01 | PASS | BB-UI, WB | 46/46 tests (e2e, vitest) |
| REQ-EDIT-02 | PASS | BB-UI, WB | 46/46 tests (e2e, vitest) |
| REQ-EDIT-03 | PASS | BB-UI | 2/2 tests (e2e) |
| REQ-EDIT-04 | PASS | BB-UI, WB | 46/46 tests (e2e, vitest) |
| REQ-EDIT-05 | PASS | BB-UI | 2/2 tests (e2e) |
| REQ-EDIT-06 | PASS | BB-UI | 1/1 tests (e2e) |
| REQ-EDIT-07 | PASS | BB-UI | 1/1 tests (browser-req) |
| REQ-EDIT-08 | PASS | BB-UI, WB | 45/45 tests (e2e, vitest) |
| REQ-AI-01 | PASS | BB-API (fake provider) | 18/18 tests (e2e, pytest) |
| REQ-AI-02 | PASS | BB-API, WB | 18/18 tests (e2e, pytest) |
| REQ-AI-03 | PASS | BB-API, BB-UI | 8/8 tests (e2e, pytest) |
| REQ-AI-04 | PASS | BB-UI, WB | 29/29 tests (e2e, pytest, vitest) |
| REQ-AI-05 | PASS | BB-UI, BB-API | 10/10 tests (browser-req, e2e, pytest, vitest) |
| REQ-AI-06 | PASS | BB-API, ENV | 5/5 tests (e2e, pytest); doctor PASS |
| REQ-LLD-01 | PASS | BB-API, CT | 20/20 tests (pytest); content validation + audit |
| REQ-LLD-02 | PASS | CT, BB-UI | 20/20 tests (e2e, pytest); content validation + audit |
| REQ-LLD-03 | PASS | WB | 13/13 tests (e2e, pytest) |
| REQ-DASH-01 | PASS | BB-UI, BB-API | 6/6 tests (browser-req, pytest, vitest) |
| REQ-DASH-02 | PASS | BB-UI | 2/2 tests (e2e) |
| REQ-PROG-01 | PASS | BB-UI | 5/5 tests (browser-req, vitest) |
| REQ-HIST-01 | PASS | BB-UI, BB-API | 5/5 tests (e2e, pytest) |
| REQ-SET-01 | PASS | BB-UI, BB-API | 10/10 tests (e2e, pytest, vitest) |
| REQ-NAV-01 | PASS | BB-UI | 1/1 tests (browser-req) |
| REQ-DATA-01 | INSPECTED | INS, BB-UI (offline check) | inspection |
| REQ-DATA-02 | PASS | BB-UI | 2/2 tests (browser-req, e2e) |
| REQ-DATA-03 | PASS | WB, INS | 2/2 tests (pytest); inspection |
| REQ-DATA-04 | PASS | ENV | doctor PASS |
| REQ-NF-01 | INSPECTED | INS | inspection |
| REQ-NF-02 | PASS | INS, CT | 623/623 tests (pytest); content validation + audit; inspection |
| REQ-NF-03 | PASS | WB | 2/2 tests (pytest) |
| REQ-NF-04 | PASS | ENV | 1/1 tests (browser-req) |
| REQ-NF-05 | PASS | BB-API | 5/5 tests (pytest) |
| REQ-NF-06 | PASS | ENV | doctor PASS |
| REQ-NF-07 | PASS | BB-UI, WB | 4/4 tests (browser-req, vitest) |

## Failures

None.

## Known limitations

See `docs/SPECIFICATION.md` section 5 (time limits vs brute force on 324 problems, 100 problems
without a random generator, one-level editor dedent).

## How to reproduce

```powershell
cd backend
.venv\Scripts\python -m pytest -n 4 --junitxml=../.validation/pytest.xml
.venv\Scripts\python -m app.content validate --mode local > ../.validation/validate.txt
.venv\Scripts\python -m app.content.audit > ../.validation/audit.txt
.venv\Scripts\python scripts\doctor.py > ../.validation/doctor.txt      # with both dev servers running
cd ..\frontend
npx vitest run --reporter=json --outputFile=../.validation/vitest.json
$env:PLAYWRIGHT_JSON_OUTPUT_NAME="../.validation/e2e.json"; npx playwright test -c playwright.e2e.config.ts --reporter=json
npm run test:req; copy test-results\requirements.json ..\.validation\req.json
cd ..\backend
.venv\Scripts\python scripts\requirements_report.py
```
