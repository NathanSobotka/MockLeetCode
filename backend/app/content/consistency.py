"""Consistency checks: the parts of a problem file that must agree with each other.

The validator (validator.py) proves the reference solution produces every expected output, and
audit.py checks constraints and explanation numbers. Neither looks at these, which a student
would trip over just as badly:

1. keys     every example/test input has exactly the signature's parameter names, so the
            description, examples and the method the student writes all use the same names.
2. types    every input value and expected output has the declared type. `bool` is checked
            strictly (True is not an int), like the `exact` comparator (checker.py), because a
            problem promising an int and expecting True would fail every correct solution.
3. shapes   ListNode inputs are flat lists, TreeNode inputs are valid level-order arrays (no
            children listed under a missing node).
4. clashes  two tests with the same input but different expected outputs, under a comparator
            that has only one right answer (exact/float). The student can't pass both.
5. edges    when a constraint allows an empty list/string (`0 <= len(x)`) or a single element
            (`1 <= len(x)`), some test should use that smallest size: off-by-one bugs live there.
6. text     repeated words ("the the"), known misspellings, unbalanced backticks and brackets,
            "Example N" past the last example, explanations naming a character class the
            description doesn't ("letters" vs "letters and digits"), constraints naming
            something that isn't a parameter, and parameters the description never mentions.
7. sql      row order is graded (comparator exact) only when the description states it, and
            then the reference's order must not depend on insertion order (no unbroken ties);
            "any order" is said whenever it isn't graded.

Every finding is reported with kind="consistency" through audit.py
(`python -m app.content.audit --kind consistency`). tests/content/test_audit.py requires zero.
Intentional exceptions are listed in content/AUDIT-NOTES.md and in ALLOW below, with a reason.
"""
from __future__ import annotations

import json
import re
from typing import Any

# (slug, check) pairs that were reviewed by hand and are correct as written. Each one is
# explained in content/AUDIT-NOTES.md. Keep this short: fix the content when you can.
ALLOW: set[tuple[str, str]] = set()


# ------------------------------------------------------------------ types

def type_ok(value: Any, typ: str) -> bool:
    """Does `value` (as stored in the YAML) fit the declared signature type?"""
    typ = typ.strip()
    if typ in ("", "Any", "None"):
        return True
    if typ == "dict":
        return isinstance(value, dict)
    if typ == "int":
        return isinstance(value, int) and not isinstance(value, bool)
    if typ == "float":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if typ == "bool":
        return isinstance(value, bool)
    if typ == "str":
        return isinstance(value, str)
    if typ == "list":
        return isinstance(value, list)
    if typ == "ListNode":  # a linked list is written as its values, [] for an empty list
        return value is None or (isinstance(value, list) and all(not isinstance(v, list) for v in value))
    if typ == "TreeNode":  # level order with nulls; [] / null for an empty tree
        return value is None or (isinstance(value, list) and tree_ok(value))
    m = re.fullmatch(r"list\[(.*)\]", typ)
    if m:
        return isinstance(value, list) and all(type_ok(v, m.group(1)) for v in value)
    m = re.fullmatch(r"Optional\[(.*)\]", typ)
    if m:
        return value is None or type_ok(value, m.group(1))
    return True  # a type this check doesn't know: don't guess


def tree_ok(level: list) -> bool:
    """A LeetCode-style level-order array: children are listed only for present nodes."""
    if not level:
        return True
    if level[0] is None:
        return len(level) == 1
    present, i = 1, 1  # nodes whose children are still to be read
    while i < len(level):
        if present == 0:
            return False  # values left over with no parent to hang them on
        kids = level[i:i + 2]
        present -= 1
        present += sum(k is not None for k in kids)
        i += 2
    return True


# ------------------------------------------------------------------ helpers

def _all_cases(spec: dict) -> list[tuple[str, dict, Any]]:
    cases = [(f"example {i + 1}", e["input"], e.get("output")) for i, e in enumerate(spec["examples"])]
    for vis in ("visible", "hidden"):
        cases += [(f"{vis} test {i + 1}", t["input"], t.get("expected"))
                  for i, t in enumerate(spec["tests"].get(vis, []))]
    return cases


def _comparator(spec: dict) -> str:
    c = spec.get("comparator", "exact")
    return c if isinstance(c, str) else c.get("type", "exact")


_WORD_REPEAT = re.compile(r"\b([A-Za-z]{2,})\s+\1\b", re.IGNORECASE)
# Repeats that are real English or code ("that that", "had had") are rare in problem text;
# the ones below show up legitimately in examples.
_REPEAT_OK = {"is", "no", "very", "bye", "ha", "go"}


def _text_of(spec: dict) -> str:
    parts = [spec.get("description", "")]
    parts += [str(e.get("explanation", "")) for e in spec["examples"]]
    return "\n".join(parts)


# Misspellings that a quick read misses. A short fixed list, not a dictionary: a full spell
# checker would flag every identifier and made-up name in the stories.
TYPOS = set("""teh recieve recieved seperate occured lenght retrun wich untill accross begining
neccessary occurence existant paramter arguement sucessful succesful adress enviroment definately
independant refered transfered thier acheive beleive calender goverment grammer reciept tommorow
truely wierd alot arrray amoung esle""".split())

# Character classes an explanation might restate. If an explanation uses one, the description
# (or a constraint) must use the same words: "keep only letters" in an explanation of a rule that
# says "letters and digits" teaches the wrong rule (CLAUDE.md, the Wording_bug case).
CHAR_CLASSES = ("letters and digits", "alphanumeric", "lowercase letters", "uppercase letters",
                "lowercase english letters", "digits", "vowels", "consonants", "letters",
                "whitespace", "spaces", "punctuation")


def _unbalanced_brackets(text: str) -> list[str]:
    """Brackets left over after removing code spans, quoted text and matched pairs.

    Any opener matches any closer, so half-open intervals like [4, 6) count as balanced.
    Text that talks *about* a bracket character should quote it ("the ] arrives") so a reader
    can tell the character from punctuation; this finds the places that don't.
    """
    t = re.sub(r"`[^`]*`", "", text)
    t = re.sub(r'"[^"\n]*"', "", t)
    prev = None
    while prev != t:
        prev, t = t, re.sub(r"[\[(][^\[\]()]*[\])]", "", t)
    return re.findall(r"[\[\]()]", t)


def _text_checks(spec: dict) -> list[tuple[str, str, str]]:
    out: list[tuple[str, str, str]] = []
    n = len(spec["examples"])
    explanations = [(f"example {i + 1}", str(e.get("explanation") or "")) for i, e in enumerate(spec["examples"])]
    pieces = [("title", spec.get("title", "")), ("description", spec.get("description", ""))] + explanations \
        + [("constraints", str(c)) for c in spec.get("constraints", [])]
    for where, text in pieces:
        for word in re.findall(r"[A-Za-z]+", text):
            if word.lower() in TYPOS:
                out.append(("text", where, f"misspelling: '{word}'"))
        for m in re.finditer(r"\bExample\s+(\d+)", text):
            if not 1 <= int(m.group(1)) <= n:
                out.append(("text", where, f"'{m.group(0)}' but the problem has {n} examples"))
    for where, text in [("description", spec.get("description", ""))] + explanations:
        left = _unbalanced_brackets(text)
        if left:
            out.append(("text", where, f"unbalanced bracket(s) {''.join(left)}: quote a bracket character you write about"))
    rule = _classes(spec.get("description", "") + " " + " ".join(map(str, spec.get("constraints", []))))
    for where, text in explanations:
        for cls in sorted(_classes(text) - rule):
            out.append(("text", where, f"explanation says '{cls}', which the description never does: restate the rule exactly"))
    return out


def _classes(text: str) -> set[str]:
    """The character classes a text names, longest phrase first: "letters and digits" counts as
    that one class, so its "letters" doesn't also count as plain "letters". Line breaks are
    ignored (a description may wrap in the middle of "letters and\\ndigits")."""
    t, found = " ".join(text.lower().split()), set()
    for cls in sorted(CHAR_CLASSES, key=len, reverse=True):
        t, n = re.subn(rf"\b{cls}\b", " ", t)
        if n:
            found.add(cls)
    return found


# ------------------------------------------------------------------ SQL ordering

_ORDER_BOILERPLATE = "Return the rows in exactly the order described"
_STATES_ORDER = re.compile(r"\b(sort|sorted|ascending|descending|order by|in [\w` ]+ order|[\w`]+ order\b|"
                           r"highest|lowest|A to Z|first)\b", re.IGNORECASE)


def _run_sql(tables: dict, inp: dict, query: str, reverse: bool) -> list[list]:
    """The reference query on an in-memory DB, rows inserted as written or reversed.

    reverse=True stores each table back to front: rows inserted in reverse order and PRIMARY KEY
    dropped (an INTEGER PRIMARY KEY is the rowid, and SQLite scans by rowid, so without dropping
    it reversing the inserts changes nothing). Whatever a query leaves unordered, such as ties in
    its ORDER BY, then comes out the other way round. (PRAGMA reverse_unordered_selects doesn't
    reach ties inside an ORDER BY sort, so it can't be used for this.)

    Runs on the host: the reference is trusted author content, the database is in memory and
    holds only the test's rows, and the authorizer allows reads only (like harness.run_sql).
    """
    import sqlite3
    conn = sqlite3.connect(":memory:")
    try:
        for name, cols in tables.items():
            if reverse:
                cols = [re.sub(r"\s+PRIMARY\s+KEY\b", "", c, flags=re.IGNORECASE) for c in cols]
            conn.execute('CREATE TABLE "%s" (%s)' % (name, ", ".join(cols)))
            rows = list(inp.get(name) or [])
            if reverse:
                rows.reverse()
            if rows:
                conn.executemany('INSERT INTO "%s" VALUES (%s)' % (name, ", ".join("?" * len(cols))), rows)
        reads = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, 33}  # 33 = RECURSIVE
        conn.set_authorizer(lambda action, *_: sqlite3.SQLITE_OK if action in reads else sqlite3.SQLITE_DENY)
        return [list(r) for r in conn.execute(query.strip().rstrip(";")).fetchall()]
    finally:
        conn.close()


def _sql_checks(spec: dict, cases: list) -> list[tuple[str, str, str]]:
    """Row order is graded only when the description says what it is, and then it is fully fixed.

    comparator exact     = row order is graded. The description must state the order, and the
                           reference's output must not depend on the order rows were inserted:
                           if it does, ties are left to SQLite's whim and a correct student query
                           that breaks them differently would fail. Checked by inserting every
                           table's rows backwards and comparing.
    comparator unordered = row order is not graded, and the description must say "any order".
    """
    out: list[tuple[str, str, str]] = []
    desc = spec.get("description", "")
    comp = _comparator(spec)
    if comp == "unordered":
        if not re.search(r"\bany order\b", desc, re.IGNORECASE):
            out.append(("sql", "description", "rows are compared in any order, but the description doesn't say so"))
        return out
    if comp != "exact":
        return out
    most = max((len(exp) for _, _, exp in cases if isinstance(exp, list)), default=0)
    if most > 1 and not _STATES_ORDER.search(desc.replace(_ORDER_BOILERPLATE, "")):
        out.append(("sql", "description", "row order is graded, but the description never states it"))
    query = next(iter(spec["reference_solution"].values()))
    tables = spec["signature"].get("tables", {})
    for where, inp, _ in cases:
        if isinstance(inp, dict) and _run_sql(tables, inp, query, False) != _run_sql(tables, inp, query, True):
            out.append(("sql", where, "the reference's row order depends on insertion order: add a tie-breaker to ORDER BY"))
    return out


# ------------------------------------------------------------------ the checks

def check(spec: dict) -> list[tuple[str, str, str]]:
    """All consistency findings for one problem, as (check, where, detail)."""
    out: list[tuple[str, str, str]] = []
    kind = spec.get("kind", "function")
    sig = spec["signature"]
    cases = _all_cases(spec)

    # 6. text hygiene (every kind)
    text = _text_of(spec)
    for m in _WORD_REPEAT.finditer(text):
        if m.group(1).lower() not in _REPEAT_OK:
            out.append(("text", "description", f"repeated word: '{m.group(0)}'"))
    if spec.get("description", "").count("`") % 2:
        out.append(("text", "description", "odd number of backticks (unclosed code span)"))
    out += _text_checks(spec)

    if kind == "sql":
        out += _sql_checks(spec, cases)
    if kind != "function":
        return out  # class problems take operation lists; sql takes tables (own checks)

    params = [p["name"] for p in sig.get("params", [])]
    types = {p["name"]: p["type"] for p in sig.get("params", [])}
    ret = sig.get("returns", "")

    # 6b. every parameter is named in the description. Not for debug/refactor/pattern problems:
    # there the student starts from complete code whose function already names every parameter,
    # and the description is about the code, not the inputs.
    desc = spec.get("description", "")
    for p in params if spec.get("mode", "solve") == "solve" else []:
        if not re.search(rf"\b{re.escape(p)}\b", desc):
            out.append(("text", "description", f"parameter `{p}` is never mentioned in the description"))

    # 6c. constraints only talk about parameters (and simple words)
    for c in spec.get("constraints", []):
        for name in re.findall(r"len\((\w+)\)|(\w+)\[i\]", str(c)):
            name = next(n for n in name if n)
            if name not in params:
                out.append(("text", "constraints", f"'{c}' refers to `{name}`, which is not a parameter"))

    # 1-3. keys, types and shapes of every case
    for where, inp, expected in cases:
        if not isinstance(inp, dict):
            out.append(("keys", where, "input is not a mapping of parameter -> value"))
            continue
        if set(inp) != set(params):
            missing, extra = sorted(set(params) - set(inp)), sorted(set(inp) - set(params))
            out.append(("keys", where, f"input keys differ from the signature: missing {missing}, extra {extra}"))
        for name, value in inp.items():
            if name in types and not type_ok(value, types[name]):
                out.append(("types", where, f"`{name}` should be {types[name]}, got {json.dumps(value)[:60]}"))
        if ret and ret != "None" and not type_ok(expected, ret):
            out.append(("types", where, f"expected output should be {ret}, got {json.dumps(expected)[:60]}"))

    # 4. the same input with two different answers (when only one answer can be right)
    if _comparator(spec) in ("exact",) or _comparator(spec).startswith("float"):
        seen: dict[str, tuple[str, Any]] = {}
        for where, inp, expected in cases:
            key = json.dumps(inp, sort_keys=True)
            if key in seen and seen[key][1] != expected:
                out.append(("clash", where, f"same input as {seen[key][0]} but a different expected output"))
            seen.setdefault(key, (where, expected))

    # 5. the smallest allowed size is tested
    for c in spec.get("constraints", []):
        m = re.match(r"\s*([01])\s*<=\s*len\((\w+)\)", str(c))
        if not m or m.group(2) not in params:
            continue
        smallest, name = int(m.group(1)), m.group(2)
        sizes = {len(inp[name]) for _, inp, _ in cases
                 if isinstance(inp, dict) and isinstance(inp.get(name), (list, str))}
        if sizes and smallest not in sizes:
            out.append(("edges", "tests", f"'{c}' allows len({name}) == {smallest}, but no example or test uses it"))
    return [f for f in out if (spec["slug"], f[0]) not in ALLOW]


# ------------------------------------------------------------------ prose constraints
# Constraint lines written in words ("number of nodes in each list", "both present") that the
# formula parser in audit.py can't read. Each is restated here as a predicate over one input,
# so it is still checked against every example, test and generated input (audit.check_prose).
# The key is the constraint text exactly as written in the problem file.

def _nodes(level) -> list:
    return [v for v in (level or []) if v is not None]


def _is_prime(x: int) -> bool:
    return x > 1 and all(x % d for d in range(2, int(x ** 0.5) + 1))


def _distinct(pairs) -> bool:
    return len({tuple(p) for p in pairs}) == len(pairs)


def _tree_present(i, *keys) -> bool:
    vals = _nodes(i["root"])
    return len(set(vals)) == len(vals) and len({i[k] for k in keys}) == len(keys) and all(i[k] in vals for k in keys)


def _sorted_disjoint(lst) -> bool:
    return all(0 <= s <= e <= 10**9 for s, e in lst) and all(a[1] < b[0] for a, b in zip(lst, lst[1:]))


PROSE: dict[str, dict[str, Any]] = {
    "reverse-a-playlist": {"0 <= number of songs <= 5000": lambda i: len(i["head"] or []) <= 5000},
    "drop-kth-car-from-end": {
        "1 <= number of cars <= 10000": lambda i: 1 <= len(i["head"] or []) <= 10000,
        "1 <= k <= number of cars": lambda i: 1 <= i["k"] <= len(i["head"] or []),
    },
    "course-unlock-order": {"0 <= a, b < n and a != b":
                            lambda i: all(0 <= a < i["n"] and 0 <= b < i["n"] and a != b for a, b in i["unlocks"])},
    "merge-k-sorted-feeds": {"0 <= total number of stories <= 100000":
                             lambda i: sum(len(f or []) for f in i["feeds"]) <= 100000},
    "cheapest-route-k-transfers": {"0 <= from, to < n, from != to, no duplicate (from, to) pairs":
                                   lambda i: all(0 <= a < i["n"] and 0 <= b < i["n"] and a != b for a, b, _ in i["routes"])
                                   and _distinct([r[:2] for r in i["routes"]])},
    "top-k-frequent-elements": {"1 <= k <= number of distinct values": lambda i: 1 <= i["k"] <= len(set(i["nums"]))},
    "single-number": {"1 <= len(nums) <= 30001 (always odd)": lambda i: 1 <= len(i["nums"]) <= 30001 and len(i["nums"]) % 2 == 1},
    "asteroid-collision": {"-1000 <= asteroids[i] <= 1000, asteroids[i] != 0":
                           lambda i: all(-1000 <= a <= 1000 and a != 0 for a in i["asteroids"])},
    "median-of-two-sorted-arrays": {"0 <= m, n <= 1000, 1 <= m + n":
                                    lambda i: len(i["nums1"]) <= 1000 and len(i["nums2"]) <= 1000 and len(i["nums1"]) + len(i["nums2"]) >= 1},
    "find-peak-element": {"nums[i] != nums[i + 1]": lambda i: all(a != b for a, b in zip(i["nums"], i["nums"][1:]))},
    "single-element-in-a-sorted-array": {"1 <= len(nums) <= 10^5 (odd)": lambda i: 1 <= len(i["nums"]) <= 10**5 and len(i["nums"]) % 2 == 1},
    "merge-two-sorted-lists": {"0 <= length of each list <= 50": lambda i: len(i["list1"] or []) <= 50 and len(i["list2"] or []) <= 50},
    "add-two-numbers": {"1 <= number of nodes in each list <= 100": lambda i: all(1 <= len(i[k] or []) <= 100 for k in ("l1", "l2"))},
    "add-two-numbers-ii": {"1 <= number of nodes in each list <= 100": lambda i: all(1 <= len(i[k] or []) <= 100 for k in ("l1", "l2"))},
    "reverse-linked-list-ii": {"1 <= number of nodes n <= 500": lambda i: 1 <= len(i["head"] or []) <= 500},
    "find-the-duplicate-number": {"1 <= n <= 10^5, len(nums) == n + 1": lambda i: 2 <= len(i["nums"]) <= 10**5 + 1},
    "same-tree": {"0 <= number of nodes in each tree <= 100": lambda i: len(_nodes(i["p"])) <= 100 and len(_nodes(i["q"])) <= 100},
    "subtree-of-another-tree": {"1 <= nodes in root <= 2000, 1 <= nodes in sub_root <= 1000":
                                lambda i: 1 <= len(_nodes(i["root"])) <= 2000 and 1 <= len(_nodes(i["sub_root"])) <= 1000},
    "lowest-common-ancestor-of-a-bst": {"values distinct; p != q; both present": lambda i: _tree_present(i, "p", "q")},
    "lowest-common-ancestor-of-a-binary-tree": {"values distinct; p != q; both present": lambda i: _tree_present(i, "p", "q")},
    "merge-two-binary-trees": {"0 <= nodes in each tree <= 2000": lambda i: all(len(_nodes(i[k])) <= 2000 for k in ("root1", "root2"))},
    "word-search-ii": {"1 <= len(words) <= 3 * 10^4, 1 <= word length <= 10":
                       lambda i: 1 <= len(i["words"]) <= 30000 and all(1 <= len(w) <= 10 for w in i["words"])},
    "replace-words": {"1 <= len(dictionary) <= 1000, 1 <= root length <= 100":
                      lambda i: 1 <= len(i["dictionary"]) <= 1000 and all(1 <= len(r) <= 100 for r in i["dictionary"])},
    "cousins-in-binary-tree": {"1 <= val <= 100, distinct; x != y, both present":
                               lambda i: all(1 <= v <= 100 for v in _nodes(i["root"])) and _tree_present(i, "x", "y")},
    "leaf-similar-trees": {"1 <= nodes in each tree <= 200": lambda i: all(1 <= len(_nodes(i[k])) <= 200 for k in ("root1", "root2"))},
    "top-k-frequent-words": {"1 <= k <= number of distinct words": lambda i: 1 <= i["k"] <= len(set(i["words"]))},
    "kth-smallest-prime-fraction": {
        "arr[0] == 1; the rest are distinct primes <= 3 * 10^4, increasing":
            lambda i: i["arr"][0] == 1 and all(_is_prime(x) and x <= 30000 for x in i["arr"][1:])
            and all(a < b for a, b in zip(i["arr"], i["arr"][1:])),
        "1 <= k <= n(n − 1) / 2": lambda i: 1 <= i["k"] <= len(i["arr"]) * (len(i["arr"]) - 1) // 2,
    },
    "interval-list-intersections": {"0 <= start <= end <= 10^9; end of one interval < start of the next in the same list":
                                    lambda i: _sorted_disjoint(i["first"]) and _sorted_disjoint(i["second"])},
    "word-ladder": {"1 <= len(word_list) <= 5000; begin_word != end_word; words in the list are distinct":
                    lambda i: 1 <= len(i["word_list"]) <= 5000 and i["begin_word"] != i["end_word"]
                    and len(set(i["word_list"])) == len(i["word_list"])},
    "01-matrix": {"1 <= rows, cols; rows · cols <= 10^4": lambda i: len(i["mat"]) >= 1 and len(i["mat"][0]) >= 1
                  and len(i["mat"]) * len(i["mat"][0]) <= 10**4},
    "course-schedule": {"all pairs are distinct; a != b": lambda i: _distinct(i["prerequisites"]) and all(a != b for a, b in i["prerequisites"])},
    "path-with-maximum-probability": {"0 <= succ_prob[i] <= 1; start_node != end_node; no repeated edges":
                                      lambda i: all(0 <= p <= 1 for p in i["succ_prob"]) and i["start_node"] != i["end_node"]
                                      and len({frozenset(e) for e in i["edges"]}) == len(i["edges"])},
    "minimum-number-of-vertices-to-reach-all-nodes": {"2 <= n <= 10^5; 1 <= len(edges) <= min(10^5, n(n−1)/2)":
        lambda i: 2 <= i["n"] <= 10**5 and 1 <= len(i["edges"]) <= min(10**5, i["n"] * (i["n"] - 1) // 2)},
    "find-the-town-judge": {"pairs are distinct and a != b": lambda i: _distinct(i["trust"]) and all(a != b for a, b in i["trust"])},
    "number-of-operations-to-make-network-connected": {"1 <= n <= 10^5; 1 <= len(connections) <= min(n(n−1)/2, 10^5)":
        lambda i: 1 <= i["n"] <= 10**5 and 1 <= len(i["connections"]) <= min(i["n"] * (i["n"] - 1) // 2, 10**5)},
    "bus-routes": {"1 <= len(routes) <= 500; total stops across routes <= 10^5":
                   lambda i: 1 <= len(i["routes"]) <= 500 and sum(map(len, i["routes"])) <= 10**5},
    "shortest-path-in-a-grid-with-obstacles-elimination": {"1 <= rows, cols <= 40; 1 <= k <= rows · cols":
        lambda i: 1 <= len(i["grid"]) <= 40 and 1 <= len(i["grid"][0]) <= 40 and 1 <= i["k"] <= len(i["grid"]) * len(i["grid"][0])},
    "unique-paths-iii": {"1 <= rows · cols <= 20; exactly one start and one end":
        lambda i: 1 <= len(i["grid"]) * len(i["grid"][0]) <= 20
        and sum(r.count(1) for r in i["grid"]) == 1 and sum(r.count(2) for r in i["grid"]) == 1},
    "n-th-tribonacci-number": {"0 <= n <= 37 (the answer fits in a 32-bit integer)": lambda i: 0 <= i["n"] <= 37},
    "frog-jump": {"2 <= len(stones) <= 2000; 0 = stones[0] < stones[1] < … <= 2^31 − 1":
        lambda i: 2 <= len(i["stones"]) <= 2000 and i["stones"][0] == 0
        and all(a < b for a, b in zip(i["stones"], i["stones"][1:])) and i["stones"][-1] <= 2**31 - 1},
}
