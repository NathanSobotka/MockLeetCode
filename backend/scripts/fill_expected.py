"""Authoring helper: fill `expected: "?"` placeholders in a problem YAML.

Answers come from the problem's brute_force solution (an independent, simple
implementation), so `app.content validate` still genuinely checks the
reference solution against them. Run on files you wrote yourself only: the
brute force runs on this machine, not in the sandbox.

    python scripts/fill_expected.py ../content/problems/0013-anagram-buckets.yaml
"""
import json
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.sandbox.languages.python import harness as h  # noqa: E402

PLACEHOLDER = 'expected: "?"'


def solver(spec: dict):
    code = (spec.get("brute_force") or spec["reference_solution"])["python"]
    ns = {"ListNode": h.ListNode, "TreeNode": h.TreeNode}
    exec(
        "from typing import *\nimport collections, heapq, bisect, math, itertools, functools\n"
        "from collections import *\nfrom heapq import *\nfrom functools import *\nfrom itertools import *\n",
        ns,
    )
    exec(code, ns)
    sig = spec["signature"]
    params = sig.get("params", [])

    def solve(inp: dict):
        if spec.get("kind", "function") == "class":
            cls = ns[sig["class_name"]]
            out, obj = [], None
            for op, a in zip(inp["operations"], inp["arguments"]):
                if obj is None:
                    obj = cls(*a)
                    out.append(None)
                else:
                    out.append(h.to_json(getattr(obj, op)(*a)))
            return out
        fn_name = sig["function"]
        fn = getattr(ns["Solution"](), fn_name) if "Solution" in ns else ns[fn_name]
        args = [h.to_python(p["type"], inp[p["name"]]) for p in params]
        res = fn(*args)
        if sig.get("mutates"):
            i = [p["name"] for p in params].index(sig["mutates"])
            return h.result_to_json(params[i]["type"], args[i])
        return h.result_to_json(sig.get("returns"), res)

    return solve


def main(path: str) -> None:
    p = Path(path)
    text = p.read_text(encoding="utf-8")
    spec = yaml.safe_load(text)
    tests = spec["tests"]["visible"] + spec["tests"].get("hidden", [])
    todo = [t for t in tests if t["expected"] == "?"]
    if not todo:
        print(f"{p.name}: nothing to fill")
        return
    solve = solver(spec)
    answers = [json.dumps(solve(t["input"])) for t in todo]
    it = iter(answers)
    new = re.sub(re.escape(PLACEHOLDER), lambda _m: f"expected: {next(it)}", text)
    p.write_text(new, encoding="utf-8")
    print(f"{p.name}: filled {len(answers)}")
    for t, a in zip(todo, answers):
        print(f"   {json.dumps(t['input'])[:90]} -> {a[:60]}")


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        main(arg)
