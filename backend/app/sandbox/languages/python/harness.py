"""Python test harness. Runs INSIDE the sandbox (Docker container or local job).

Protocol
--------
stdin  : one JSON payload
         {nonce, kind: "function"|"class"|"sql", entry, code, signature, inputs: [...],
          print_limit}
stdout : JSON lines, each prefixed with "@@<nonce> ":
         {"type": "ready"}
         {"type": "load_error", "error": str}
         {"type": "result", "i": int, "status": "ok"|"error"|"memory",
          "value": any, "stdout": str, "error": str|null, "ms": float}
         {"type": "done"}

Expected outputs are never sent here: the host compares results itself.
This file must use only the standard library and stay compatible with the
oldest Python the runner images use.
"""
import io
import json
import os
import sys
import time
import traceback
from collections import deque

# ------------------------------------------------------------------ data types


class ListNode:
    def __init__(self, val=0, next=None):
        self.val = val
        self.next = next

    def __repr__(self):
        return "ListNode(%r)" % (list_to_array(self),)


class TreeNode:
    def __init__(self, val=0, left=None, right=None):
        self.val = val
        self.left = left
        self.right = right

    def __repr__(self):
        return "TreeNode(%r)" % (tree_to_array(self),)


def array_to_list(values):
    dummy = ListNode()
    cur = dummy
    for v in values or []:
        cur.next = ListNode(v)
        cur = cur.next
    return dummy.next


def list_to_array(node, limit=100000):
    out = []
    seen = 0
    while node is not None:
        out.append(node.val)
        node = node.next
        seen += 1
        if seen > limit:
            raise ValueError("linked list too long or contains a cycle")
    return out


def array_to_tree(values):
    """Level-order array with None for missing children."""
    if not values or values[0] is None:
        return None
    root = TreeNode(values[0])
    queue = deque([root])
    i = 1
    while queue and i < len(values):
        node = queue.popleft()
        if i < len(values) and values[i] is not None:
            node.left = TreeNode(values[i])
            queue.append(node.left)
        i += 1
        if i < len(values) and values[i] is not None:
            node.right = TreeNode(values[i])
            queue.append(node.right)
        i += 1
    return root


def tree_to_array(root, limit=200000):
    if root is None:
        return []
    out = []
    queue = deque([root])
    while queue:
        node = queue.popleft()
        if node is None:
            out.append(None)
            continue
        out.append(node.val)
        if len(out) > limit:
            raise ValueError("tree too large or contains a cycle")
        queue.append(node.left)
        queue.append(node.right)
    while out and out[-1] is None:
        out.pop()
    return out


# ------------------------------------------------------------------ conversion


def _inner(type_str):
    return type_str[type_str.index("[") + 1 : -1]


def to_python(type_str, value):
    t = (type_str or "").replace(" ", "")
    if value is None:
        return None
    if t == "ListNode":
        return array_to_list(value)
    if t == "TreeNode":
        return array_to_tree(value)
    if t.startswith("list[") or t.startswith("List["):
        inner = _inner(t)
        return [to_python(inner, v) for v in value]
    return value


def result_to_json(type_str, value):
    """Serialise a return value using the declared return type where it matters."""
    t = (type_str or "").replace(" ", "")
    if value is None and t in ("ListNode", "TreeNode"):
        return []  # an empty list/tree is shown as []
    return to_json(value)


def to_json(value, depth=0):
    if depth > 50:
        raise ValueError("return value nested too deeply")
    if isinstance(value, ListNode):
        return list_to_array(value)
    if isinstance(value, TreeNode):
        return tree_to_array(value)
    if isinstance(value, (list, tuple)):
        return [to_json(v, depth + 1) for v in value]
    if isinstance(value, (set, frozenset)):
        items = [to_json(v, depth + 1) for v in value]
        try:
            return sorted(items)
        except TypeError:
            return items
    if isinstance(value, dict):
        return {str(k): to_json(v, depth + 1) for k, v in value.items()}
    if isinstance(value, float) and (value != value or value in (float("inf"), float("-inf"))):
        return str(value)
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    raise TypeError("cannot serialise return value of type %s" % type(value).__name__)


# ------------------------------------------------------------------ capture


class CappedBuffer(io.TextIOBase):
    def __init__(self, limit):
        self.limit = limit
        self.parts = []
        self.size = 0
        self.truncated = False

    def writable(self):
        return True

    def write(self, s):
        if not isinstance(s, str):
            s = str(s)
        room = self.limit - self.size
        if room > 0:
            self.parts.append(s[:room])
            self.size += min(len(s), room)
        if len(s) > room:
            self.truncated = True
        return len(s)

    def take(self):
        text = "".join(self.parts)
        if self.truncated:
            text += "\n...[output truncated]"
        self.parts, self.size, self.truncated = [], 0, False
        return text


def user_traceback(exc, filename):
    """Keep only frames from the user's own code."""
    tb = traceback.extract_tb(exc.__traceback__)
    frames = [f for f in tb if f.filename == filename]
    lines = []
    if frames:
        lines.append("Traceback (most recent call last):\n")
        lines.extend(traceback.format_list(frames))
    lines.extend(traceback.format_exception_only(type(exc), exc))
    text = "".join(lines)
    return text[-4000:]


# ------------------------------------------------------------------ SQL (kind "sql")

MAX_SQL_ROWS = 5000
# SQLite authorizer action codes (numeric fallbacks for Pythons that don't export them all).
_SQL_ALLOWED = None


def _sql_allowed(sqlite3):
    global _SQL_ALLOWED
    if _SQL_ALLOWED is None:
        _SQL_ALLOWED = {
            getattr(sqlite3, "SQLITE_SELECT", 21),
            getattr(sqlite3, "SQLITE_READ", 20),
            getattr(sqlite3, "SQLITE_FUNCTION", 31),
            getattr(sqlite3, "SQLITE_RECURSIVE", 33),
        }
    return _SQL_ALLOWED


def _sql_value(v):
    if isinstance(v, float):
        # Hide floating-point noise (2.6666666666666665 -> 2.666667) and print whole numbers as
        # ints (AVG gives 3.0, SUM gives 3), so the reference and the student compare equal.
        r = round(v, 6)
        return int(r) if r.is_integer() else r
    if isinstance(v, bytes):
        return v.hex()
    return v


def run_sql(payload, emit):
    """Database problems: the student's code is ONE SQL query (SELECT or WITH ... SELECT).

    Each test input maps table name -> rows. For every test a fresh in-memory database is
    built from signature.tables, filled, then locked with an authorizer that allows only
    reading (no INSERT/UPDATE/DELETE, no ATTACH, no PRAGMA, no new tables), and the query runs.
    The result is the list of rows (each a list), which the host compares like any other value.
    """
    import sqlite3

    tables = (payload.get("signature") or {}).get("tables") or {}
    query = payload["code"].strip()
    while query.endswith(";"):
        query = query[:-1].rstrip()
    allowed = _sql_allowed(sqlite3)

    def fresh():
        conn = sqlite3.connect(":memory:")
        for name, cols in tables.items():
            conn.execute('CREATE TABLE "%s" (%s)' % (name, ", ".join(cols)))
        return conn

    def lock(conn):
        conn.set_authorizer(lambda action, *rest: sqlite3.SQLITE_OK if action in allowed else sqlite3.SQLITE_DENY)

    def message(exc):
        text = str(exc)
        if "not authorized" in text:
            text += " (only reading queries are allowed: SELECT / WITH ... SELECT)"
        return "%s: %s" % (type(exc).__name__, text)

    # "Load" = the query compiles against the empty schema (syntax, unknown columns, one statement).
    if not query:
        emit({"type": "load_error", "error": "Write a SQL query (SELECT ...)."})
        return
    try:
        conn = fresh()
        lock(conn)
        cur = conn.execute(query)
        if cur.description is None:
            emit({"type": "load_error", "error": "The query must return rows: write a SELECT (or WITH ... SELECT)."})
            return
        conn.close()
    except (sqlite3.Error, sqlite3.Warning, ValueError) as exc:
        emit({"type": "load_error", "error": message(exc)})
        return
    emit({"type": "ready"})

    for i, test_input in enumerate(payload["inputs"]):
        start = time.perf_counter()
        status, value, error = "ok", None, None
        try:
            conn = fresh()
            for name, cols in tables.items():
                rows = test_input.get(name) or []
                if rows:
                    marks = ", ".join("?" * len(cols))
                    conn.executemany('INSERT INTO "%s" VALUES (%s)' % (name, marks), rows)
            lock(conn)
            cur = conn.execute(query)
            rows = cur.fetchmany(MAX_SQL_ROWS + 1)
            if len(rows) > MAX_SQL_ROWS:
                raise ValueError("the query returned more than %d rows" % MAX_SQL_ROWS)
            value = [[_sql_value(x) for x in row] for row in rows]
            conn.close()
        except MemoryError:
            status, error = "memory", "MemoryError"
        except (sqlite3.Error, sqlite3.Warning, ValueError) as exc:
            status, error = "error", message(exc)
        emit({"type": "result", "i": i, "status": status, "value": value, "stdout": "",
              "error": error, "ms": round((time.perf_counter() - start) * 1000.0, 3)})
    emit({"type": "done"})


# ------------------------------------------------------------------ main


def main():
    raw = sys.stdin.buffer.read()
    payload = json.loads(raw.decode("utf-8"))
    del raw
    nonce = payload["nonce"]

    # Private copy of the real stdout for protocol lines; user prints are captured.
    proto = os.fdopen(os.dup(1), "w", encoding="utf-8", buffering=1)

    def emit(obj):
        proto.write("@@%s %s\n" % (nonce, json.dumps(obj, separators=(",", ":"))))
        proto.flush()

    capture = CappedBuffer(int(payload.get("print_limit", 16384)))
    sys.stdout = capture
    sys.stderr = capture

    if payload.get("kind") == "sql":  # database problems: the code is SQL, not Python
        run_sql(payload, emit)
        return

    filename = "<solution>"
    namespace = {
        "__name__": "solution",
        "ListNode": ListNode,
        "TreeNode": TreeNode,
    }
    # Common imports users expect to be available, as on most judges.
    exec(
        "from typing import *\nimport collections, heapq, bisect, math, itertools, functools, string\n"
        "from collections import *\nfrom heapq import *\nfrom bisect import *\nfrom functools import *\n"
        "from itertools import *\nfrom math import inf\n",
        namespace,
    )

    try:
        code_obj = compile(payload["code"], filename, "exec")
        exec(code_obj, namespace)
    except MemoryError:
        emit({"type": "load_error", "error": "MemoryError while loading code", "memory": True})
        return
    except BaseException as exc:  # noqa: BLE001 - anything the user's module raises
        emit({"type": "load_error", "error": user_traceback(exc, filename) + capture.take()})
        return

    kind = payload.get("kind", "function")
    entry = payload["entry"]
    signature = payload.get("signature") or {}
    params = signature.get("params") or []
    returns = signature.get("returns")
    mutates = signature.get("mutates")

    target = namespace.get("Solution")
    if kind == "function":
        func = None
        if target is not None and hasattr(target, entry):
            try:
                func = getattr(target(), entry)
            except BaseException as exc:  # noqa: BLE001
                emit({"type": "load_error", "error": user_traceback(exc, filename)})
                return
        elif callable(namespace.get(entry)):
            func = namespace[entry]
        if func is None:
            emit({"type": "load_error", "error": "Could not find function '%s' (or Solution.%s)" % (entry, entry)})
            return
    else:
        cls = namespace.get(entry)
        if not isinstance(cls, type):
            emit({"type": "load_error", "error": "Could not find class '%s'" % entry})
            return

    emit({"type": "ready"})

    for i, test_input in enumerate(payload["inputs"]):
        start = time.perf_counter()
        status, value, error = "ok", None, None
        try:
            if kind == "function":
                args = [to_python(p.get("type"), test_input.get(p["name"])) for p in params]
                result = func(*args)
                if mutates:
                    idx = [p["name"] for p in params].index(mutates)
                    value = result_to_json(params[idx].get("type"), args[idx])
                else:
                    value = result_to_json(returns, result)
            else:
                ops = test_input["operations"]
                op_args = test_input["arguments"]
                outputs = []
                obj = None
                for op, a in zip(ops, op_args):
                    if obj is None:
                        obj = cls(*a)
                        outputs.append(None)
                    else:
                        outputs.append(to_json(getattr(obj, op)(*a)))
                value = outputs
        except MemoryError:
            status, error = "memory", "MemoryError"
        except RecursionError as exc:
            status, error = "error", user_traceback(exc, filename)
        except BaseException as exc:  # noqa: BLE001 - includes SystemExit from user code
            status, error = "error", user_traceback(exc, filename)
        elapsed = (time.perf_counter() - start) * 1000.0
        emit(
            {
                "type": "result",
                "i": i,
                "status": status,
                "value": value,
                "stdout": capture.take(),
                "error": error,
                "ms": round(elapsed, 3),
            }
        )
        del value
    emit({"type": "done"})


if __name__ == "__main__":
    sys.setrecursionlimit(20000)
    main()
