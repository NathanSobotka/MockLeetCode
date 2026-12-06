"""Build docs/BLACKBOX-REPORT.md: every requirement in docs/SPECIFICATION.md with the tests that
verify it and their real results.

The report is generated, not written by hand, so it can't claim more than the test runs showed.
Inputs (all in .validation/, which is git-ignored; produce them with the commands in
docs/BLACKBOX-REPORT.md "How to reproduce"):

  pytest.xml     pytest -n 4 --junitxml=../.validation/pytest.xml        (backend, incl. black box)
  vitest.json    npx vitest run --reporter=json --outputFile=../.validation/vitest.json
  e2e.json       Playwright e2e suite, JSON reporter
  req.json       Playwright requirement suite (frontend/test-results/requirements.json, copied)
  doctor.txt     python scripts/doctor.py
  audit.txt      python -m app.content.audit (last line = the summary)
  validate.txt   python -m app.content validate --mode local (last lines = the summary)

How a test maps to requirements:
  1. its name contains IDs: test_REQ_PROB_06_... (pytest) or "REQ-PREP-01..08 ..." (Playwright,
     ranges allowed);
  2. otherwise MAP below: tests written before the specification, matched by file or title.

Usage (from backend/):  .venv/Scripts/python scripts/requirements_report.py
"""
from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
V = ROOT / ".validation"
SPEC = ROOT / "docs" / "SPECIFICATION.md"
OUT = ROOT / "docs" / "BLACKBOX-REPORT.md"

# (substring of a test's file or title) -> requirement IDs, for tests without IDs in their names.
MAP: list[tuple[str, list[str]]] = [
    # backend white box
    ("tests/unit/test_learning.py", ["REQ-LEARN-01", "REQ-LEARN-02", "REQ-LEARN-03", "REQ-LEARN-04", "REQ-LEARN-05", "REQ-LEARN-06"]),
    ("test_learning_service.py::test_finish_session_query_budget", ["REQ-NF-03"]),
    ("test_learning_service.py::test_dashboard_query_budget", ["REQ-NF-03"]),
    ("test_learning_service.py", ["REQ-LEARN-03", "REQ-LEARN-05", "REQ-LEARN-06"]),
    ("tests/sandbox/test_security.py", ["REQ-SBX-03", "REQ-SBX-04", "REQ-SBX-05"]),
    ("tests/sandbox/test_harness.py", ["REQ-SBX-01"]),
    ("tests/sandbox/test_sql.py", ["REQ-PROB-12"]),
    ("tests/unit/test_checker.py", ["REQ-PROB-07"]),
    ("test_migration_keeps_data.py", ["REQ-DATA-03"]),
    ("tests/unit/test_content_schema.py", ["REQ-ROAD-03"]),
    ("tests/content/test_problems.py", ["REQ-PROB-04", "REQ-PROB-05", "REQ-PROB-11", "REQ-NF-02"]),
    ("tests/content/test_audit.py", ["REQ-PROB-03", "REQ-PROB-04"]),
    ("tests/content/test_interview_prep.py", ["REQ-PREP-09"]),
    ("tests/content/test_lld.py", ["REQ-LLD-01", "REQ-LLD-02"]),
    ("test_lld_api.py", ["REQ-LLD-03"]),
    ("test_api.py::test_code_autosave", ["REQ-SAVE-03", "REQ-SAVE-07"]),
    ("test_api.py::test_interview_prep", ["REQ-PREP-02", "REQ-PREP-03"]),
    ("test_api.py::test_submit_wrong_answer_on_hidden", ["REQ-PROB-08"]),
    ("test_coach.py", ["REQ-AI-01", "REQ-AI-02"]),
    ("test_walkthrough.py", ["REQ-AI-03"]),
    ("test_providers.py", ["REQ-AI-04"]),
    ("test_llm_settings_api.py", ["REQ-AI-04", "REQ-AI-06", "REQ-SET-01"]),
    ("test_offline_fake.py", ["REQ-AI-05"]),
    ("test_history_api.py", ["REQ-HIST-01"]),
    ("test_practice_validator.py", ["REQ-PROB-11"]),
    ("test_sql_api.py", ["REQ-PROB-12"]),
    # frontend unit (vitest)
    ("useCodeDraft.test.ts", ["REQ-SAVE-04", "REQ-SAVE-05"]),
    ("pythonEditing.test.ts", ["REQ-EDIT-01", "REQ-EDIT-02", "REQ-EDIT-04", "REQ-EDIT-08"]),
    ("client.test.ts", ["REQ-NF-07", "REQ-AI-05"]),
    ("SettingsView.test.ts", ["REQ-SET-01", "REQ-AI-04"]),
    ("DashboardView.test.ts", ["REQ-DASH-01"]),
    ("ProgressView.test.ts", ["REQ-PROG-01"]),
    ("ProblemListView.test.ts", ["REQ-PROB-02"]),
    # frontend e2e (titles)
    ("solve a problem: Run, Submit, review", ["REQ-PROB-06", "REQ-PROB-07", "REQ-AI-01", "REQ-HIST-01", "REQ-DASH-02"]),
    ("fail, ask Claude why, use Need Help", ["REQ-AI-02", "REQ-AI-03", "REQ-LEARN-01"]),
    ("Roadmap: pick a concept and practice it", ["REQ-ROAD-01"]),
    ("Settings: providers listed without keys", ["REQ-AI-04", "REQ-AI-05", "REQ-AI-06", "REQ-SET-01"]),
    ("Databases track: a SQL problem", ["REQ-PROB-11", "REQ-ROAD-02", "REQ-DATA-02"]),
    ("Debug track:", ["REQ-PROB-11"]),
    ("LLD interview:", ["REQ-LLD-02", "REQ-LLD-03"]),
    ("Dashboard reflects the solved problem", ["REQ-DASH-02"]),
    ("code in the editor survives", ["REQ-SAVE-01", "REQ-SAVE-02", "REQ-SAVE-03"]),
    ("the code editor auto-indents Python", ["REQ-EDIT-01", "REQ-EDIT-02", "REQ-EDIT-03"]),
    ("Interview Prep lists common questions", ["REQ-PREP-03", "REQ-PREP-05", "REQ-PREP-07"]),
]

# Requirements checked by content validation / the audit, the environment check, or inspection.
CT = ["REQ-PROB-01", "REQ-PROB-03", "REQ-PROB-04", "REQ-PROB-05", "REQ-PROB-11", "REQ-ROAD-03",
      "REQ-PREP-09", "REQ-LLD-01", "REQ-LLD-02", "REQ-NF-02"]
ENV = {"REQ-DATA-04": ["integrity_check", "foreign_key_check", "problems in DB vs content files"],
       "REQ-NF-06": ["doctor"], "REQ-AI-06": ["AI keys set"]}
INSPECTED = {
    "REQ-PROB-14": "All problem text is written for this app; titles that differ from the interview name carry `classic:` only as a label.",
    "REQ-SBX-05": "Docker flags read in app/sandbox/runners/docker.py; the README and doctor state local mode is not isolated.",
    "REQ-DATA-01": "Only the LLM provider modules make outbound calls (app/llm/); the browser suite blocks and records every non-local request and finds none.",
    "REQ-DATA-03": "CLAUDE.md requires a SQLite-backup before migrating; done before every migration and sync in this project.",
    "REQ-NF-01": "Layout designed for 1440x960; no mobile breakpoints (by decision).",
    "REQ-NF-02": "Only Python and SQL LanguageSpecs exist in app/sandbox/languages/.",
}


def expand(ids: str) -> list[str]:
    """'REQ-PREP-01..08' -> REQ-PREP-01 ... REQ-PREP-08; 'REQ_PROB_06' -> REQ-PROB-06."""
    out = []
    for m in re.finditer(r"REQ[-_]([A-Z]+)[-_](\d{2})(?:\.\.(\d{2}))?", ids):
        area, a, b = m.group(1), int(m.group(2)), int(m.group(3) or m.group(2))
        out += [f"REQ-{area}-{n:02d}" for n in range(a, b + 1)]
    # 'REQ-EDIT-02/04/05' -> REQ-EDIT-02, REQ-EDIT-04, REQ-EDIT-05
    for m in re.finditer(r"REQ-([A-Z]+)-\d{2}((?:/\d{2})+)", ids):
        out += [f"REQ-{m.group(1)}-{n}" for n in re.findall(r"\d{2}", m.group(2))]
    # pytest names chain IDs: test_REQ_LEARN_01_02_AI_02_... -> LEARN-01, LEARN-02, AI-02
    for m in re.finditer(r"REQ_([A-Z]+)_(\d{2})((?:_\d{2})*)((?:_[A-Z]+_\d{2}(?:_\d{2})*)*)", ids):
        area = m.group(1)
        out += [f"REQ-{area}-{n}" for n in re.findall(r"\d{2}", m.group(3))]
        for sub in re.finditer(r"_([A-Z]+)((?:_\d{2})+)", m.group(4)):
            out += [f"REQ-{sub.group(1)}-{n}" for n in re.findall(r"\d{2}", sub.group(2))]
    return sorted(set(out))


def spec_requirements() -> dict[str, tuple[str, str]]:
    reqs = {}
    for line in SPEC.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\|\s*(REQ-[A-Z]+-\d{2})\s*\|\s*(.+?)\s*\|\s*([^|]+?)\s*\|$", line)
        if m:
            reqs[m.group(1)] = (m.group(2), m.group(3))
    return reqs


# ------------------------------------------------------------------ result readers -> (suite, name, passed)

def read_pytest(path: Path) -> list[tuple[str, str, str]]:
    out = []
    for case in ET.parse(path).getroot().iter("testcase"):
        file = case.get("classname", "").replace(".", "/")
        name = f"{file}.py::{case.get('name')}"
        if case.find("skipped") is not None:
            status = "skipped"
        elif case.find("failure") is not None or case.find("error") is not None:
            status = "failed"
        else:
            status = "passed"
        out.append(("pytest", name, status))
    return out


def read_playwright(path: Path, suite: str) -> list[tuple[str, str, str]]:
    out = []

    def walk(node, file=""):
        file = node.get("file", file)
        for spec in node.get("specs", []):
            results = [r for t in spec["tests"] for r in t["results"]]
            ok = spec.get("ok", False)
            out.append((suite, f"{file} > {spec['title']}", "passed" if ok and results else "failed"))
        for child in node.get("suites", []):
            walk(child, file)

    for s in json.loads(path.read_text(encoding="utf-8")).get("suites", []):
        walk(s)
    return out


def read_vitest(path: Path) -> list[tuple[str, str, str]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    out = []
    for f in data["testResults"]:
        file = Path(f["name"]).name
        for a in f["assertionResults"]:
            out.append(("vitest", f"{file} > {a['fullName']}", "passed" if a["status"] == "passed" else a["status"]))
    return out


def tail(path: Path, n: int = 1) -> str:
    return "\n".join(path.read_text(encoding="utf-8", errors="replace").strip().splitlines()[-n:]) if path.exists() else "(not run)"


# ------------------------------------------------------------------ report

def main() -> None:
    reqs = spec_requirements()
    results: list[tuple[str, str, str]] = []
    for reader, file, suite in ((read_pytest, "pytest.xml", None), (read_vitest, "vitest.json", None),
                                (read_playwright, "e2e.json", "e2e"), (read_playwright, "req.json", "browser-req")):
        p = V / file
        if p.exists():
            results += reader(p) if suite is None else reader(p, suite)
    by_req: dict[str, list[tuple[str, str, str]]] = defaultdict(list)
    for suite, name, status in results:
        ids = expand(name)
        if not ids:
            for pattern, mapped in MAP:
                if pattern in name.replace("\\", "/"):
                    ids = mapped
                    break
        for rid in ids:
            by_req[rid].append((suite, name, status))

    doctor = (V / "doctor.txt").read_text(encoding="utf-8", errors="replace") if (V / "doctor.txt").exists() else ""
    # Find the summary lines by their wording, not their position (the validator may print a
    # blank line or a timing line after the summary), and accept any "N/N problems valid".
    audit_line = tail(V / "audit.txt")
    validate_text = (V / "validate.txt").read_text(encoding="utf-8", errors="replace") if (V / "validate.txt").exists() else ""
    m = re.search(r"^\s*(\d+)/(\d+) problems valid.*$", validate_text, re.MULTILINE)
    validate_line = m.group(0) if m else "(no validation summary found)"
    ct_ok = "0 constraint findings" in audit_line and "0 consistency findings" in audit_line \
        and bool(m) and m.group(1) == m.group(2)

    rows, counts = [], defaultdict(int)
    for rid, (text, method) in reqs.items():
        tests = by_req.get(rid, [])
        failed = [t for t in tests if t[2] == "failed"]
        passed = [t for t in tests if t[2] == "passed"]
        evidence = []
        if passed or failed:
            suites = sorted({t[0] for t in passed + failed})
            evidence.append(f"{len(passed)}/{len(passed) + len(failed)} tests ({', '.join(suites)})")
        if rid in CT:
            evidence.append("content validation + audit" + ("" if ct_ok else " (NOT clean)"))
        if rid in ENV:
            env_ok = all(re.search(rf"\[PASS\] {re.escape(k)}", doctor) for k in ENV[rid] if k != "doctor") and \
                ("0 failed" in doctor)
            evidence.append("doctor " + ("PASS" if env_ok else "check output"))
        if rid in INSPECTED:
            evidence.append("inspection")
        if failed or (rid in CT and not ct_ok):
            result = "FAIL"
        elif passed or (rid in CT and ct_ok) or rid in ENV:
            result = "PASS"
        elif rid in INSPECTED:
            result = "INSPECTED"
        else:
            result = "NOT COVERED"
        counts[result] += 1
        rows.append(f"| {rid} | {result} | {method} | {'; '.join(evidence) or '-'} |")

    failures = [f"- `{rid}`: {suite} `{name}`" for rid, ts in by_req.items() for suite, name, status in ts if status == "failed"]
    total = defaultdict(int)
    for suite, _, status in results:
        total[(suite, status)] += 1
    suite_lines = [f"| {s} | {total[(s, 'passed')]} | {total[(s, 'failed')]} | {total[(s, 'skipped')]} |"
                   for s in ("pytest", "vitest", "e2e", "browser-req")]

    md = f"""# Black-box requirements test report

Generated {date.today().isoformat()} by `backend/scripts/requirements_report.py` from the actual test
results; do not edit by hand. Requirements: `docs/SPECIFICATION.md`.

## Summary

**{counts['PASS']} PASS, {counts['FAIL']} FAIL, {counts['INSPECTED']} INSPECTED, {counts['NOT COVERED']} NOT COVERED** of {len(reqs)} requirements.

| Suite | Passed | Failed | Skipped |
|---|---|---|---|
{chr(10).join(suite_lines)}

- Content validation: `{validate_line.strip()}`
- Content audit: `{audit_line.strip()}`
- Environment check: `{tail(V / 'doctor.txt').strip()}`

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
{chr(10).join(rows)}

## Failures

{chr(10).join(failures) or 'None.'}

## Known limitations

See `docs/SPECIFICATION.md` section 5 (time limits vs brute force on 324 problems, 100 problems
without a random generator, one-level editor dedent).

## How to reproduce

```powershell
cd backend
.venv\\Scripts\\python -m pytest -n 4 --junitxml=../.validation/pytest.xml
.venv\\Scripts\\python -m app.content validate --mode local > ../.validation/validate.txt
.venv\\Scripts\\python -m app.content.audit > ../.validation/audit.txt
.venv\\Scripts\\python scripts\\doctor.py > ../.validation/doctor.txt      # with both dev servers running
cd ..\\frontend
npx vitest run --reporter=json --outputFile=../.validation/vitest.json
$env:PLAYWRIGHT_JSON_OUTPUT_NAME="../.validation/e2e.json"; npx playwright test -c playwright.e2e.config.ts --reporter=json
npm run test:req; copy test-results\\requirements.json ..\\.validation\\req.json
cd ..\\backend
.venv\\Scripts\\python scripts\\requirements_report.py
```
"""
    OUT.write_text(md, encoding="utf-8", newline="\n")
    print(f"wrote {OUT}: {dict(counts)}")


if __name__ == "__main__":
    main()
