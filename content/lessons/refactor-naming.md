# Names and readability

Refactoring means **changing how code is written without changing what it does**. The tests are
your safety net: run them before you start and after every small step.

## Why names come first
Most of the time spent on code is spent *reading* it. A good name removes the need for a comment.

| Instead of | Write | Why |
|---|---|---|
| `d`, `tmp`, `x2` | `days_late`, `subtotal` | says what the value *means* |
| `data`, `info`, `stuff` | `orders`, `scores_by_student` | says what is inside |
| `flag` | `is_member`, `has_discount` | booleans read as yes/no questions |
| `process()` | `apply_late_fee()` | functions are verbs that say what they do |

## Magic numbers
```python
if total > 50:          # 50 what? Why 50?
    total *= 0.9
```
becomes
```python
FREE_SHIPPING_THRESHOLD = 50
MEMBER_DISCOUNT = 0.9
if total > FREE_SHIPPING_THRESHOLD:
    total *= MEMBER_DISCOUNT
```

## Small readability wins
- Return a condition directly: `return age >= 18`, not `if age >= 18: return True else: return False`.
- Compare to the thing you mean: `if not items:` instead of `if len(items) == 0:`.
- Delete code that never runs and comments that repeat the code.

## How refactor problems are scored here
1. **The tests must still pass**, so behaviour is unchanged.
2. **Measured part:** longest function, deepest nesting, branch count, duplicated lines and
   one-letter names, before vs after. Line count is *not* a measure: clear code is sometimes longer.
3. **AI review:** readability, structure, naming, duplication and the problem's own goals.

Work in small steps and press **Run** after each one.
