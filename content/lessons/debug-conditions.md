# Conditions and logic

Code with a wrong condition runs without errors and gives wrong answers for *some* inputs:
exactly the kind of bug hidden tests find.

## Usual suspects
- **Flipped or loose comparison:** `<` vs `<=`, `>` vs `>=`. Ask: what should happen when the
  two sides are **equal**? Ties are where these bugs live.
- **and / or confusion:** `if x < 0 or x > 10` (outside the range) vs `if x >= 0 and x <= 10`
  (inside). De Morgan: `not (a and b)` is `not a or not b`.
- **Always-true conditions:** `if s == "a" or "b":` is always true (`"b"` is truthy).
  Write `if s in ("a", "b"):`.
- **Order of `if/elif`:** a general case placed before a specific one swallows it.
  `if n % 3 == 0 ... elif n % 15 == 0` never reaches the second branch.
- **Missing case:** a branch for negative numbers, zero, or "not found" that nobody wrote.
- **Truthiness traps:** `if count:` is false for `0`; `if node:` is false for an empty
  container. Use `is not None` when zero or empty is a valid value.

## Technique: a truth table
List the interesting inputs (below, at, above each boundary; each branch), write what the
condition *should* return, then evaluate what it *does* return. The row that differs is the bug.

| x | expected `in_range(x)` | `x > 0 and x < 10` |
|---|---|---|
| 0 | True (inclusive) | **False** ← bug |
| 5 | True | True |
| 10 | True | **False** ← bug |

## Worked example
```python
def grade(score):
    if score > 90:
        return "A"
    elif score > 80:
        return "B"
    ...
```
The spec says 90 is an A. `score > 90` sends 90 to "B". Fix: `>=` in both lines (and check
every threshold the same way).

### Checklist
- [ ] What happens exactly at each boundary value?
- [ ] Every `or`/`and` read aloud matches the spec sentence
- [ ] Specific cases are tested before general ones
- [ ] Zero / empty / None handled on purpose
