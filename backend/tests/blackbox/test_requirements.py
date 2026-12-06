"""Black-box requirement tests: docs/SPECIFICATION.md, checked over HTTP only.

Every test name starts with the requirement IDs it covers (test_REQ_PROB_06_...), which is how
docs/BLACKBOX-REPORT.md maps results back to requirements. The server is a real process
(conftest.py); these tests never import `app`. The only thing read from disk is the problem
files' reference solutions, used as the oracle for "a correct answer" (as a tester would be
handed the right answer for a test case).

Techniques used (named in the report):
- equivalence classes: correct / wrong / crashing / non-terminating / oversized code;
- boundary values: the score bands (15 | 35 | 50 | 75 | 100) around 25, 50 and 75; code just
  over the 64 KB limit; output over the 16 KB print cap;
- state transitions: new -> attempted -> solved; help levels 0 -> 5 with the level-5 gate;
- error guessing: unknown slug, SQL writes, unknown time zone, walkthrough before giving up.

Each test uses its own problem(s) so tests are independent and can run in any order.
Run:  pytest -m blackbox          (about a minute, most of it starting the server)
"""
from __future__ import annotations

import glob
import time
from functools import cache
from pathlib import Path

import httpx
import pytest
import yaml

pytestmark = pytest.mark.blackbox

CONTENT = Path(__file__).resolve().parents[3] / "content" / "problems"


@cache
def reference(slug: str) -> str:
    path = glob.glob(str(CONTENT / f"*-{slug}.yaml"))[0]
    spec = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return next(iter(spec["reference_solution"].values()))  # one language per problem (python or sql)


def session(api: httpx.Client, slug: str) -> int:
    r = api.post(f"/problems/{slug}/session", json={})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def submit(api: httpx.Client, slug: str, code: str, language: str = "python") -> dict:
    r = api.post(f"/problems/{slug}/submit", json={"code": code, "language": language})
    assert r.status_code == 200, r.text
    return r.json()


def run(api: httpx.Client, slug: str, code: str, language: str = "python") -> dict:
    r = api.post(f"/problems/{slug}/run", json={"code": code, "language": language})
    assert r.status_code == 200, r.text
    return r.json()


def help_to(api: httpx.Client, sid: int, level: int) -> None:
    for _ in range(level):
        body = {"confirm_solution": True} if _ == 4 else {}
        assert api.post(f"/sessions/{sid}/help/next", json=body).status_code == 200


def finish(api: httpx.Client, sid: int, outcome: str = "solved", confidence: int | None = None) -> dict:
    body = {"outcome": outcome} | ({"confidence": confidence} if confidence is not None else {})
    r = api.post(f"/sessions/{sid}/finish", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def wrong(fn: str, params: str, value: str) -> str:
    return f"class Solution:\n    def {fn}(self, {params}):\n        return {value}\n"


# ------------------------------------------------------------------ 3.1 problems


def test_REQ_PROB_01_five_tracks_622_problems(api):
    counts = {m: api.get("/problems", params={"mode": m, "page_size": 1}).json()["total"]
              for m in ("solve", "debug", "refactor", "pattern", "sql")}
    assert counts == {"solve": 505, "debug": 30, "refactor": 30, "pattern": 27, "sql": 30}
    assert api.get("/problems", params={"page_size": 1}).json()["total"] == 622


def test_REQ_PROB_02_list_filters(api):
    easy = api.get("/problems", params={"difficulty": "easy", "page_size": 200}).json()["items"]
    assert easy and all(p["difficulty"] == "easy" for p in easy)
    stacks = api.get("/problems", params={"concept": "stacks", "page_size": 200}).json()["items"]
    assert stacks and all(any(c["slug"] == "stacks" for c in p["concepts"]) for p in stacks)
    new = api.get("/problems", params={"status": "new", "page_size": 5}).json()["items"]
    assert all(p["status"] == "new" for p in new)
    for p in easy[:3]:
        assert {"number", "title", "difficulty", "status"} <= set(p)


def test_REQ_PROB_03_05_problem_page_content_and_hidden_tests_stay_hidden(api):
    p = api.get("/problems/pair-to-target").json()
    assert p["description_md"].strip() and p["constraints_md"].strip() and p["examples"]
    assert all({"input", "output"} <= set(e) for e in p["examples"])
    assert "class Solution" in p["starter_code"]["python"]
    assert p["hidden_test_count"] >= 8
    assert not any(t.get("hidden") for t in p["visible_tests"])
    assert "hidden_tests" not in p and "tests" not in p


def test_REQ_PROB_06_run_uses_visible_tests_only(api):
    p = api.get("/problems/mirror-phrase").json()
    out = run(api, "mirror-phrase", p["starter_code"]["python"])
    assert out["mode"] == "run" and out["total"] == len(p["visible_tests"])
    assert not any(c["hidden"] for c in out["cases"])
    assert all({"input", "expected", "actual", "status"} <= set(c) for c in out["cases"])


def test_REQ_PROB_07_08_submit_verdicts_and_hidden_failure_shows_only_that_case(api):
    # Correct except for an empty ledger: every visible test passes, one hidden test fails.
    code = reference("pair-to-target").replace(
        "left, right = 0, len(amounts) - 1", "if not amounts:\n            return [0, 0]\n        left, right = 0, len(amounts) - 1", 1)
    assert "return [0, 0]" in code
    out = submit(api, "pair-to-target", code)
    assert out["verdict"] == "wrong_answer"
    assert out["failing_case"]["hidden"] is True
    assert out["failing_case"]["input"]["amounts"] == []
    assert not any(c["hidden"] for c in out["cases"])          # no other hidden test is listed
    assert submit(api, "pair-to-target", reference("pair-to-target"))["verdict"] == "passed"


def test_REQ_PROB_09_unknown_problem_is_404(api):
    assert api.get("/problems/no-such-problem").status_code == 404
    assert api.post("/problems/no-such-problem/run", json={"code": "x"}).status_code == 404


def test_REQ_PROB_10_code_over_64_kb_is_rejected(api):
    assert api.post("/problems/pair-to-target/run", json={"code": "#" + "x" * (64 * 1024)}).status_code == 422
    assert api.post("/problems/pair-to-target/run", json={"code": "#" + "x" * 1000}).status_code == 200


def test_REQ_PROB_11_practice_tracks_start_points(api):
    debug = api.get("/problems/shift-total").json()
    assert debug["mode"] == "debug"
    assert submit(api, "shift-total", debug["starter_code"]["python"])["verdict"] != "passed"   # the bug is caught
    assert submit(api, "shift-total", reference("shift-total"))["verdict"] == "passed"
    refactor = api.get("/problems", params={"mode": "refactor", "page_size": 1}).json()["items"][0]
    starter = api.get(f"/problems/{refactor['slug']}").json()["starter_code"]["python"]
    assert run(api, refactor["slug"], starter)["verdict"] == "passed"                        # already works


def test_REQ_PROB_12_sql_writes_are_refused(api):
    for query in ("DELETE FROM Customers", "DROP TABLE Customers", "INSERT INTO Customers VALUES (9, 'x', 'y', 'z')"):
        out = run(api, "never-ordered", query, "sql")
        assert out["verdict"] == "runtime_error"
        assert "only reading queries are allowed" in out["message"]
    assert run(api, "never-ordered", reference("never-ordered"), "sql")["verdict"] == "passed"


# ------------------------------------------------------------------ 3.2 sandbox


def test_REQ_SBX_01_print_output_is_capped(api):
    code = wrong("single_number", "nums", "0").replace("return 0", "print('x' * 100000)\n        return 0")
    out = run(api, "single-number", code)
    assert all(len(c["stdout"]) <= 17 * 1024 for c in out["cases"])
    assert any(len(c["stdout"]) >= 16 * 1024 for c in out["cases"])


def test_REQ_SBX_02_infinite_loop_times_out_and_server_stays_up(api):
    t0 = time.time()
    out = run(api, "contains-duplicate", "class Solution:\n    def contains_duplicate(self, nums):\n        while True:\n            pass\n")
    assert out["verdict"] == "time_limit_exceeded"
    assert time.time() - t0 < 15
    t1 = time.time()
    assert api.get("/health").json()["status"] == "ok" and time.time() - t1 < 2


def test_REQ_SBX_06_syntax_error_is_reported_not_a_server_error(api):
    out = run(api, "move-zeroes", "class Solution:\n    def move_zeroes(self, nums)\n        return nums\n")
    assert out["verdict"] == "runtime_error"
    assert "SyntaxError" in out["message"]


# ------------------------------------------------------------------ 3.3 learning engine
# Boundary values: 15 (clean, < 25) | 35 (25-49) | 50 (50-74) | 75 (>= 75) | 100 (gave up)


def test_REQ_LEARN_01_02_failed_submits_and_confidence_clean_solve_14_days(api):
    sid = session(api, "balanced-brackets")
    for _ in range(2):
        assert submit(api, "balanced-brackets", wrong("is_balanced", "snippet", "True"))["verdict"] != "passed"
    assert submit(api, "balanced-brackets", reference("balanced-brackets"))["verdict"] == "passed"
    res = finish(api, sid, confidence=1)
    assert res["breakdown"]["failed"] == 10 and res["breakdown"]["confidence"] == 5
    assert res["struggle"] == 15 and res["clean"] is True and res["interval_days"] == 14


def test_REQ_LEARN_01_runs_never_add_points(api):
    sid = session(api, "climbing-stairs")
    for _ in range(3):
        assert run(api, "climbing-stairs", wrong("climb_stairs", "n", "0"))["verdict"] != "passed"
    assert submit(api, "climbing-stairs", reference("climbing-stairs"))["verdict"] == "passed"
    res = finish(api, sid, confidence=0)
    assert res["struggle"] == 0 and res["interval_days"] == 14


def test_REQ_LEARN_01_02_help_level_2_plus_not_confident_is_35_7_days(api):
    sid = session(api, "house-robber")
    help_to(api, sid, 2)
    assert submit(api, "house-robber", reference("house-robber"))["verdict"] == "passed"
    res = finish(api, sid, confidence=2)
    assert res["breakdown"]["help"] == 20 and res["struggle"] == 35 and res["interval_days"] == 7


def test_REQ_LEARN_01_02_help_level_3_plus_not_confident_is_50_3_days(api):
    sid = session(api, "fewest-coins-for-change")
    help_to(api, sid, 3)
    assert submit(api, "fewest-coins-for-change", reference("fewest-coins-for-change"))["verdict"] == "passed"
    res = finish(api, sid, confidence=2)
    assert res["struggle"] == 50 and res["interval_days"] == 3


def test_REQ_LEARN_01_02_AI_02_level_5_needs_confirmation_and_scores_75_1_day(api):
    sid = session(api, "roman-to-integer")
    help_to(api, sid, 4)
    gate = api.post(f"/sessions/{sid}/help/next", json={})
    assert gate.status_code == 409 and gate.json()["detail"]["code"] == "confirm_required"
    r = api.post(f"/sessions/{sid}/help/next", json={"confirm_solution": True}).json()
    assert r["level"] == 5 and r["solution_confirmed"] is True
    assert [r["level_names"][str(i)] for i in range(1, 6)] == ["Questions", "Nudge", "Steps", "Pseudocode", "Solution"]
    assert submit(api, "roman-to-integer", reference("roman-to-integer"))["verdict"] == "passed"
    res = finish(api, sid, confidence=1)
    assert res["struggle"] == 75 and res["interval_days"] == 1


def test_REQ_LEARN_01_02_giving_up_scores_100_back_tomorrow(api):
    res = finish(api, session(api, "jump-game"), outcome="gave_up")
    assert res["struggle"] == 100 and res["breakdown"]["gave_up"] is True and res["interval_days"] == 1


def test_REQ_LEARN_06_07_recommendation_and_due_reviews_are_served(api):
    assert api.get("/reviews/due").status_code == 200
    dash = api.get("/dashboard").json()
    assert "recommended" in dash and "due_reviews" in dash


# ------------------------------------------------------------------ 3.5 interview prep


def test_REQ_PREP_02_03_06_09_ranked_list_with_companies_and_counts(api):
    d = api.get("/interview-prep").json()
    items, companies = d["items"], d["companies"]
    assert len(items) == 110
    assert [i["rank"] for i in items] == list(range(1, 111))
    assert len({i["slug"] for i in items}) == 110
    assert all(i["companies"] for i in items) and any(len(i["companies"]) > 1 for i in items)
    known = {c["key"] for c in companies}
    assert all(set(i["companies"]) <= known for i in items)
    counts = [c["count"] for c in companies]
    assert counts == sorted(counts, reverse=True)
    for c in companies:
        assert c["count"] == sum(c["key"] in i["companies"] for i in items)
    assert items[0]["slug"] == "two-sum"
    assert any(i["classic"] == "Number of Islands" for i in items)


def test_REQ_PREP_07_progress_is_shared_with_the_problem_list(api):
    sid = session(api, "two-sum")
    assert submit(api, "two-sum", reference("two-sum"))["verdict"] == "passed"
    finish(api, sid, confidence=0)
    prep = {i["slug"]: i for i in api.get("/interview-prep").json()["items"]}
    assert prep["two-sum"]["status"] == "solved"
    assert api.get("/problems/two-sum").json()["progress"]["status"] == "solved"


# ------------------------------------------------------------------ 3.6 autosave


def test_REQ_SAVE_03_07_code_is_stored_server_side_with_a_utc_time(api):
    code = "class Solution:\n    # my work in progress\n    pass\n"
    r = api.put("/problems/merge-sorted-array/code", json={"code": code})
    assert r.status_code == 200 and r.json()["code_saved_at"].endswith("+00:00")
    # A brand-new client (another browser, another day) gets it back from the server.
    with httpx.Client(base_url=str(api.base_url), timeout=30) as other:
        prog = other.get("/problems/merge-sorted-array").json()["progress"]
    assert prog["last_code"] == code and prog["code_saved_at"].endswith("+00:00")


def test_REQ_SAVE_05_opening_a_problem_saves_nothing(api):
    api.get("/problems/invert-binary-tree")
    session(api, "invert-binary-tree")
    prog = api.get("/problems/invert-binary-tree").json()["progress"]
    assert prog["status"] == "new" and prog["last_code"] is None and prog["attempts_count"] == 0


# ------------------------------------------------------------------ 3.8 AI (offline fake provider)


def test_REQ_AI_01_03_review_after_accepted_submit_and_tutor_chat(api):
    sid = session(api, "best-time-to-buy-and-sell-stock")
    ok = submit(api, "best-time-to-buy-and-sell-stock", reference("best-time-to-buy-and-sell-stock"))
    assert ok["verdict"] == "passed"
    review = api.post(f"/submissions/{ok['submission_id']}/review", json={})
    assert review.status_code == 200 and review.json()["summary"]
    chat = api.post(f"/sessions/{sid}/chat", json={"message": "Why a single pass?", "code": ""})
    assert chat.status_code == 200 and chat.json()["messages"][-1]["role"] == "assistant"


def test_REQ_AI_03_walkthrough_opens_after_giving_up(api):
    sid = session(api, "house-robber-ii")
    early = api.post(f"/sessions/{sid}/walkthrough/start", json={"code": ""})
    assert early.status_code >= 400 and early.json()["detail"]["code"] == "not_gave_up"
    finish(api, sid, outcome="gave_up")
    assert api.post(f"/sessions/{sid}/walkthrough/start", json={"code": ""}).status_code == 200


def test_REQ_AI_06_status_reports_keys_by_flag_only(api):
    # The server runs with blank keys, so plant nothing; check the response's SHAPE: each provider
    # says only whether a key is configured and which .env variable name to set, never a value.
    status = api.get("/llm/status").json()
    assert isinstance(status["key_configured"], bool)
    allowed = {"key", "label", "configured", "key_env", "key_url", "default_model", "free_tier"}
    for p in status["providers"]:
        assert set(p) <= allowed, set(p) - allowed
        assert isinstance(p["configured"], bool)
        assert p["key_env"] is None or p["key_env"].isupper()   # a variable NAME like ANTHROPIC_API_KEY


# ------------------------------------------------------------------ 3.9 LLD, 3.10 pages, settings


def test_REQ_LLD_01_seven_software_design_questions(api):
    qs = api.get("/lld/questions").json()
    qs = qs.get("items", qs) if isinstance(qs, dict) else qs
    assert [q["title"] for q in qs] == ["Parking Garage", "Elevator Bank Controller", "Community Library Lending",
                                        "Snack Vending Machine", "API Rate Limiter", "In-Memory Cache with Eviction",
                                        "Two-Player Chess Game"]


def test_REQ_DASH_01_dashboard_content(api):
    d = api.get("/dashboard").json()
    assert {"streak", "acceptance", "resume", "up_next", "due_reviews", "progress"} <= set(d)
    assert len(d["up_next"]) <= 3


def test_REQ_HIST_01_history_lists_and_opens_sessions(api):
    sid = session(api, "majority-element")
    assert submit(api, "majority-element", reference("majority-element"))["verdict"] == "passed"
    finish(api, sid, confidence=0)
    h = api.get("/history").json()
    assert h["total"] >= 1 and h["items"]
    detail = api.get(f"/history/sessions/{sid}").json()
    assert detail["status"] == "solved" and detail["submissions"] and detail["struggle"] == 0


def test_REQ_SET_01_unknown_time_zone_is_rejected(api):
    before = api.get("/settings").json()["timezone"]
    assert api.patch("/settings", json={"timezone": "Mars/Olympus"}).status_code == 422
    assert api.patch("/settings", json={"timezone": "Europe/Berlin"}).json()["timezone"] == "Europe/Berlin"
    api.patch("/settings", json={"timezone": before})


# ------------------------------------------------------------------ 4 non-functional


@pytest.mark.parametrize("path", ["/problems?page_size=200", "/interview-prep", "/dashboard", "/problems/gray-code", "/roadmap"])
def test_REQ_NF_05_pages_answer_within_a_second(api, path):
    api.get(path)  # warm caches the way a second page visit would
    t0 = time.perf_counter()
    assert api.get(path).status_code == 200
    assert time.perf_counter() - t0 < 1.0


# ------------------------------------------------------------------ 3.8 without any AI


def test_REQ_AI_05_everything_but_ai_works_without_a_key_and_ai_says_how_to_set_one_up(api_no_ai):
    """Error guessing: the app on a machine with no AI key at all (server started with --no-ai)."""
    api = api_no_ai
    assert api.get("/llm/status").json()["key_configured"] is False
    # Practice works: open, run, submit.
    sid = session(api, "climbing-stairs")
    assert api.get("/problems/climbing-stairs").status_code == 200
    assert run(api, "climbing-stairs", reference("climbing-stairs"))["verdict"] == "passed"
    ok = submit(api, "climbing-stairs", reference("climbing-stairs"))
    assert ok["verdict"] == "passed"
    # Each AI feature answers with a clear "not set up" error (never a crash, never a hang),
    # naming the .env variable to set. 503 = the service isn't available, code "llm".
    for r in (api.post(f"/sessions/{sid}/help/next", json={}),
              api.post(f"/sessions/{sid}/chat", json={"message": "hint?", "code": ""}),
              api.post(f"/submissions/{ok['submission_id']}/review", json={})):
        assert r.status_code == 503, (r.status_code, r.text)
        detail = r.json()["detail"]
        assert detail["code"] == "llm" and "GEMINI_API_KEY" in detail["message"] and ".env" in detail["message"]
    # ...and the attempt still finishes normally, with a score and a review date.
    assert finish(api, sid, confidence=2)["interval_days"] > 0
    assert api.get("/dashboard").status_code == 200
