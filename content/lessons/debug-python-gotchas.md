# Python gotchas

Bugs that come from Python itself behaving differently from what you expected.

| Gotcha | Example | Fix |
|---|---|---|
| `/` always gives a float | `mid = (lo + hi) / 2` then `xs[mid]` → `TypeError` | `//` for integer division |
| `round` uses banker's rounding | `round(2.5) == 2` | decide the rule; `int(x + 0.5)` for positives |
| `is` vs `==` | `if a is 300:` may be False | `is` only for `None`, `True`, `False` |
| Late-binding closures | `[lambda: i for i in range(3)]` all return 2 | `lambda i=i: i` |
| Shadowing built-ins | `list = [...]` then `list(x)` fails | never name variables `list`, `sum`, `max`, `id` |
| Strings vs numbers | `"10" < "9"` is True | convert with `int()` before comparing |
| Sorting strings of numbers | `sorted(["10", "9"]) == ["10", "9"]` | `key=int` |
| `sort()` returns None | `xs = xs.sort()` makes `xs` None | `xs.sort()` or `xs = sorted(xs)` |
| `-1 // 2 == -1` | floor division rounds down, not toward zero | `int(a / b)` to truncate |
| `%` with negatives | `-7 % 3 == 2` | usually what you want for wrapping; know it |
| Copy depth | `copy = grid[:]` copies only the outer list | `[row[:] for row in grid]` |
| `dict.get` with falsy values | `if d.get(k):` is False for `0` | `if k in d:` |

## Worked example
```python
def average(xs):
    return sum(xs) // len(xs)   # 7 // 2 == 3, expected 3.5
```
The spec wants a float average. Fix: `/`. One character, which is why this kind of bug is so
easy to miss when reading quickly.

## How to spot them
When the logic *looks* right, look at the operators and built-ins one by one and ask what type
each value has at that line. A `print(type(x), x)` settles it in seconds.

### Checklist
- [ ] Every `/`, `//`, `%` gives the type and sign the spec expects
- [ ] No `is` with numbers or strings
- [ ] No built-in names reused as variables
- [ ] Mutating methods (`sort`, `append`, `reverse`) not assigned back
