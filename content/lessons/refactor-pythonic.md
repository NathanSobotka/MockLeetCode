# Pythonic idioms

Python has built-ins and idioms for the loops everyone writes. Using them makes the *intent*
visible at a glance.

| Hand-rolled | Pythonic |
|---|---|
| `i = 0; while i < len(xs): ... xs[i] ...; i += 1` | `for x in xs:` |
| `for i in range(len(xs)): print(i, xs[i])` | `for i, x in enumerate(xs):` |
| `for i in range(len(a)): f(a[i], b[i])` | `for x, y in zip(a, b):` |
| accumulate into a list with `append` | list comprehension `[f(x) for x in xs if ok(x)]` |
| `total = 0; for x in xs: total += x` | `sum(xs)` |
| a flag set inside a loop | `any(...)` / `all(...)` |
| track the best so far by hand | `max(xs, key=...)` / `min(...)` |
| `if k in d: d[k] += 1 else: d[k] = 1` | `collections.Counter` or `d.get(k, 0) + 1` |
| `if k not in d: d[k] = []` then append | `collections.defaultdict(list)` |
| sort then reverse | `sorted(xs, reverse=True)` |
| manual string building with `+=` | `", ".join(parts)` / f-strings |

## Truthiness
`if items:` instead of `if len(items) > 0:`; `if name:` instead of `if name != "":`.

## Unpacking
`first, *rest = values`; `for name, score in pairs:`; swap with `a, b = b, a`.

## When not to
A comprehension with three nested loops and two conditions is *less* readable than a plain loop.
Pythonic means clear, not clever.
