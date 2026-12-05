"""Content audit: catch problems whose WORDS disagree with their DATA.

The validator already proves the data is consistent: every example output and test expectation
is produced by the reference solution. What it can't see is the prose. This module checks two
kinds of mismatch mechanically:

1. Constraints vs tests: a constraint such as `1 <= len(nums) <= 10^5` or
   `-100 <= nums[i] <= 100` is parsed and checked against every example, visible test and hidden
   test (and a few generated inputs). A test that breaks a stated constraint is a contradiction
   the student can't resolve ("the problem says the list is never empty, but test 7 is []").
2. Explanation numbers: every number written in an example's explanation should be traceable to
   that example (its input, output, or simple derived values such as sums, running sums, counts
   and indexes). Unexplained numbers are flagged for a human to read; many are legitimate
   intermediate steps, so this is a pointer, not a verdict.
3. Consistency (consistency.py): input keys vs the signature, value types, tree/list shapes,
   contradictory tests, untested smallest sizes, and text hygiene.

Run:  python -m app.content.audit [--only PREFIX] [--no-generated]
"""
from __future__ import annotations

import argparse
import itertools
import random
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from app.config import get_settings
from app.content import consistency

# ------------------------------------------------------------------ constraint parsing

_NUM = r"-?\d+(?:\.\d+)?(?:\s*\^\s*\d+)?(?:e\d+)?"
_TIMES = "×"  # ×


def _num(text: str) -> float | None:
    t = text.strip().replace(" ", "").replace("·", "*").replace("−", "-").replace(_TIMES, "*")
    if re.fullmatch(r"[-+*^()\d.]+", t) and re.search(r"\d[*^+-]|[*^+-]\d", t.lstrip("-")):
        try:  # arithmetic bounds: 5*10^4, 2^31-1, -2^31
            return float(eval(t.replace("^", "**"), {"__builtins__": {}}))  # noqa: S307 - digits/operators only
        except Exception:  # noqa: BLE001
            return None
    m = re.fullmatch(r"(-?)(\d+(?:\.\d+)?)(?:\^(\d+)|e(\d+))?", t)
    if not m:
        return None
    base = float(m.group(2))
    exp = m.group(3) or m.group(4)
    v = base ** int(exp) if m.group(3) else base * 10 ** int(exp) if m.group(4) else base
    return -v if m.group(1) else v


def _flatten(v: Any, depth: int) -> list:
    if depth == 0:
        return [v]
    if not isinstance(v, list):
        return []
    return [x for item in v for x in _flatten(item, depth - 1)]


def _select(v: Any, keys: list[str]) -> list:
    """Apply an index chain: a digit picks that element (arr[0]); a letter means every element
    (nums[i], mat[i][j])."""
    if not keys:
        return [v]
    if not isinstance(v, list):
        return []
    k, rest = keys[0], keys[1:]
    if k.isdigit():
        return _select(v[int(k)], rest) if len(v) > int(k) else []
    return [x for item in v for x in _select(item, rest)]


def _count_nodes(v: Any) -> int | None:
    # ListNode / TreeNode inputs are level-order lists with None for gaps.
    return sum(1 for x in v if x is not None) if isinstance(v, list) else None


def _fmt(v: float) -> str:
    return str(int(v)) if float(v).is_integer() else str(v)


class Unparsed(Exception):
    pass


def _term_values(term: str, inp: dict) -> list[float] | None:
    """All values a term takes for one input. None = the term mentions nothing in this input
    (skip it); raises Unparsed when the shape isn't understood."""
    t = term.strip().strip("`").strip()
    n = _num(t)
    if n is not None:
        return [n]
    # len(x), len(x[i]), len(x[i][j])
    m = re.fullmatch(r"len\(\s*(\w+)((?:\[\w+\])*)\s*\)", t)
    if m:
        name, idx = m.group(1), m.group(2)
        if name not in inp:
            return None
        items = _flatten(inp[name], idx.count("["))
        return [len(x) for x in items if isinstance(x, (list, str))]
    # x[i], x[i][j], x[i][0]
    m = re.fullmatch(r"(\w+)((?:\[\w+\])+)", t)
    if m:
        name, idx = m.group(1), m.group(2)
        if name not in inp:
            return None
        vals = _select(inp[name], re.findall(r"\[(\w+)\]", idx))
        return [x for x in vals if isinstance(x, (int, float)) and not isinstance(x, bool)]
    # number of nodes / node values (linked lists and trees)
    m = re.fullmatch(r"(?:the\s+)?number of nodes(?: in (?:the )?(\w+))?", t)
    if m:
        lists = [v for k, v in inp.items() if (m.group(1) in (None, k)) and isinstance(v, list)]
        counts = [c for c in (_count_nodes(v) for v in lists) if c is not None]
        return counts or None
    if re.fullmatch(r"node values?|node\.val|val", t):
        lists = [v for v in inp.values() if isinstance(v, list)]
        vals = [x for v in lists for x in v if isinstance(x, (int, float)) and not isinstance(x, bool)]
        if t == "val" and "val" in inp and isinstance(inp["val"], (int, float)):
            vals.append(inp["val"])
        return vals or None
    # plain parameter name
    if re.fullmatch(r"\w+", t):
        if t not in inp:
            return None
        v = inp[t]
        if isinstance(v, bool):
            raise Unparsed(t)
        if isinstance(v, (int, float)):
            return [v]
        if isinstance(v, list):  # e.g. "0 <= values <= 1000": every element
            return [x for x in _flatten(v, 1) if isinstance(x, (int, float)) and not isinstance(x, bool)]
        raise Unparsed(t)
    # small arithmetic over len()/names, e.g. "len(a) * len(b)", "min(10^4, len(a) × len(b))"
    expr = t.replace(_TIMES, "*").replace("·", "*").replace("^", "**")
    names = set(re.findall(r"[A-Za-z_]\w*", expr)) - {"len", "min", "max", "sum"}
    if names and names <= set(inp) and re.fullmatch(r"[\w\s()*+\-,.]+", expr):
        try:
            v = eval(expr, {"__builtins__": {}, "len": len, "min": min, "max": max, "sum": sum}, dict(inp))  # noqa: S307
        except Exception as exc:  # noqa: BLE001
            raise Unparsed(t) from exc
        if isinstance(v, (int, float)):
            return [v]
    raise Unparsed(t)


def _split_top(text: str, sep: str) -> list[str]:
    depth, cur, parts = 0, "", []
    for ch in text:
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        if ch == sep and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    parts.append(cur)
    return [p.strip() for p in parts if p.strip()]


def _cmp_split(seg: str) -> list[str]:
    # '==' / '=' inside a chain ("1 <= len(s) == len(t) <= 50000") are checked as '<=' (weaker, still useful).
    return [p.strip() for p in re.split(r"\s*(?:<=?|==?)\s*", seg)]


def _chains(text: str) -> list[list[str]]:
    """Chains of terms from a constraint line.

    '1 <= n, k <= 30; 1 <= target <= 1000'   -> [1, n, 30], [1, k, 30], [1, target, 1000]
    '1 <= n <= 10^5, 0 <= profits[i] <= 10^4' -> [1, n, 10^5], [0, profits[i], 10^4]
    Parts are split on ';' and on top-level commas. A comma segment with two comparisons is a
    chain of its own; 'LOW <= a', 'b', 'c <= HIGH' segments are merged into one chain whose middle
    term has several options. Segments without '<' are prose and dropped."""
    out: list[list[str]] = []
    t = text.replace("≤", "<=").replace("−", "-").replace("·", "*").replace("`", "")
    t = re.sub(r"(\d)\s*\*\s*(\d)", lambda m: m.group(1) + "*" + m.group(2), t)  # keep '5 * 10^4' one token
    for part in t.split(";"):
        pending: list | None = None  # [low, [middles]]
        for seg in _split_top(part.strip().rstrip("."), ","):
            n = len(re.findall(r"<=?|==?", seg))
            if n >= 2:
                pending = None
                out.append(_cmp_split(seg))
            elif n == 1:
                a, b = _cmp_split(seg)
                if pending is None and _num(a) is not None:   # "LOW <= x" opens a group
                    pending = [a, [b]]
                elif pending is not None:                     # "y <= HIGH" closes it
                    pending[1].append(a)
                    out.extend([pending[0], mid, b] for mid in pending[1])
                    pending = None
                else:
                    out.append([a, b])
            elif pending is not None and re.fullmatch(r"[\w\[\]()]+", seg):
                pending[1].append(seg)                         # a bare middle name
        if pending is not None:
            out.extend([pending[0], mid] for mid in pending[1])
    return out


@dataclass
class Finding:
    slug: str
    kind: str      # constraint | explanation | consistency
    where: str
    detail: str


@dataclass
class Report:
    findings: list[Finding] = field(default_factory=list)
    constraints_checked: int = 0
    constraints_unparsed: list[tuple[str, str]] = field(default_factory=list)
    explanations: int = 0


def _inputs(spec: dict, with_generated: bool) -> list[tuple[str, dict]]:
    items = [(f"example {i + 1}", e["input"]) for i, e in enumerate(spec["examples"])]
    items += [(f"visible test {i + 1}", t["input"]) for i, t in enumerate(spec["tests"]["visible"])]
    items += [(f"hidden test {i + 1}", t["input"]) for i, t in enumerate(spec["tests"]["hidden"])]
    if with_generated and spec.get("generator"):
        ns: dict = {}
        exec(compile(spec["generator"], "<generator>", "exec"), ns)  # trusted content
        for size in ("small", "large", "max"):
            rng = random.Random(f"audit-{spec['slug']}-{size}")
            try:
                items.append((f"generated ({size})", ns["generate"](rng, size)))
            except Exception:  # noqa: BLE001 - a broken generator is the validator's job
                pass
    return items


def check_constraints(spec: dict, rep: Report, with_generated: bool = True) -> None:
    if spec.get("kind") == "class":
        return  # operations/arguments: constraints describe calls, not a flat input
    if spec.get("kind") == "sql":
        limit = next((int(m.group(1)) for c in spec.get("constraints", [])
                      for m in [re.search(r"at most (\d+) rows", str(c))] if m), None)
        if limit:
            rep.constraints_checked += 1
            for where, inp in _inputs(spec, False):
                for table, rows in inp.items():
                    if len(rows) > limit:
                        rep.findings.append(Finding(spec["slug"], "constraint", where,
                                                    f"{table} has {len(rows)} rows (constraint: at most {limit})"))
        return
    inputs = _inputs(spec, with_generated)
    for text in spec.get("constraints", []):
        chains = _chains(str(text))
        if not chains:
            continue
        for chain in chains:
            try:
                bad = []
                for where, inp in inputs:
                    vals = [_term_values(term, inp) for term in chain]
                    for (a, va), (b, vb) in zip(zip(chain, vals), zip(chain[1:], vals[1:])):
                        if va is None or vb is None or not va or not vb:
                            continue
                        ia, ib = re.findall(r"\[(\w+)\]", a), re.findall(r"\[(\w+)\]", b)
                        if ia and ia == ib and not a.startswith("len(") and len(va) == len(vb):
                            pairs = [(x, y) for x, y in zip(va, vb) if x > y]   # same position
                            if pairs:
                                bad.append(f"{where}: {a} = {_fmt(pairs[0][0])} > {b} = {_fmt(pairs[0][1])}")
                        elif max(va) > min(vb):
                            bad.append(f"{where}: {a} = {_fmt(max(va))} > {b} = {_fmt(min(vb))}")
                rep.constraints_checked += 1
                for b in bad[:3]:
                    rep.findings.append(Finding(spec["slug"], "constraint", str(text), b))
                if len(bad) > 3:
                    rep.findings.append(Finding(spec["slug"], "constraint", str(text), f"... and {len(bad) - 3} more"))
            except Unparsed:
                if str(text) not in consistency.PROSE.get(spec["slug"], {}):  # else check_prose covers it
                    rep.constraints_unparsed.append((spec["slug"], str(text)))


def check_prose(spec: dict, rep: Report, with_generated: bool = True) -> None:
    """Constraints written in words, checked through their predicates in consistency.PROSE."""
    rules = consistency.PROSE.get(spec["slug"], {})
    if not rules:
        return
    texts = {str(t) for t in spec.get("constraints", [])}
    inputs = _inputs(spec, with_generated)
    for text, ok in rules.items():
        if text not in texts:  # the problem's wording changed: the predicate must be updated too
            rep.findings.append(Finding(spec["slug"], "constraint", text, "PROSE rule no longer matches any constraint line"))
            continue
        rep.constraints_checked += 1
        for where, inp in inputs:
            if not ok(inp):
                rep.findings.append(Finding(spec["slug"], "constraint", text, f"{where} breaks it"))


# ------------------------------------------------------------------ explanation numbers


def _numbers_in(v: Any) -> set[float]:
    out: set[float] = set()
    if isinstance(v, bool):
        return out
    if isinstance(v, (int, float)):
        out.add(float(v))
    elif isinstance(v, str):
        out |= {float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", v)}
        out.add(float(len(v)))
    elif isinstance(v, list):
        out.add(float(len(v)))
        out |= set(map(float, range(len(v) + 1)))  # indexes and positions
        nums = [x for x in v if isinstance(x, (int, float)) and not isinstance(x, bool)]
        if nums:
            run = 0.0
            for x in nums:  # running sums, the most common intermediate
                run += x
                out.add(run)
            out |= {float(sum(nums)), float(max(nums)), float(min(nums))}
            out |= {float(a + b) for a, b in itertools.combinations(nums[:60], 2)}
            out |= {float(a - b) for a, b in itertools.permutations(nums[:60], 2)}
            out |= {float(a * b) for a, b in itertools.combinations(nums[:60], 2)}
        for x in v:
            out |= _numbers_in(x)
    elif isinstance(v, dict):
        for x in v.values():
            out |= _numbers_in(x)
    return out


def check_explanations(spec: dict, rep: Report) -> None:
    for i, ex in enumerate(spec["examples"]):
        text = ex.get("explanation")
        if not text:
            continue
        rep.explanations += 1
        known = _numbers_in(ex["input"]) | _numbers_in(ex.get("output")) | {0.0, 1.0, 2.0}
        said = re.findall(r"(?<![\w.])-?\d+(?:\.\d+)?(?![\w])", str(text))
        odd = sorted({s for s in said if float(s) not in known and -float(s) not in known}, key=float)
        if odd:
            rep.findings.append(Finding(spec["slug"], "explanation", f"example {i + 1}",
                                        f"numbers not traceable to the example: {', '.join(odd)}"))


# ------------------------------------------------------------------ driver


def audit(only: str | None = None, with_generated: bool = True) -> Report:
    rep = Report()
    folder = Path(get_settings().content_dir) / "problems"
    for path in sorted(folder.glob("*.yaml")):
        if only and not path.name.startswith(only):
            continue
        spec = yaml.safe_load(path.read_text(encoding="utf-8"))
        check_constraints(spec, rep, with_generated)
        check_prose(spec, rep, with_generated)
        check_explanations(spec, rep)
        for check, where, detail in consistency.check(spec):
            rep.findings.append(Finding(spec["slug"], "consistency", where, f"[{check}] {detail}"))
    return rep


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--only")
    ap.add_argument("--no-generated", action="store_true")
    ap.add_argument("--kind", choices=["constraint", "explanation", "consistency"])
    ap.add_argument("--unparsed", action="store_true", help="list constraints the checker could not read")
    a = ap.parse_args()
    rep = audit(a.only, not a.no_generated)
    for f in rep.findings:
        if not a.kind or f.kind == a.kind:
            print(f"[{f.kind}] {f.slug} | {f.where} | {f.detail}")
    if a.unparsed:
        for slug, text in rep.constraints_unparsed:
            print(f"[unparsed] {slug} | {text}")
    print(f"\n{rep.constraints_checked} constraint checks, {len(rep.constraints_unparsed)} unparsed; "
          f"{rep.explanations} explanations; {sum(f.kind == 'constraint' for f in rep.findings)} constraint findings, "
          f"{sum(f.kind == 'explanation' for f in rep.findings)} explanation flags, "
          f"{sum(f.kind == 'consistency' for f in rep.findings)} consistency findings")


if __name__ == "__main__":
    main()
