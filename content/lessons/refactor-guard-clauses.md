# Flatten nesting with guard clauses

Deeply nested code makes the reader keep every condition in their head at once:

```python
def shipping(order):
    if order is not None:
        if order["items"]:
            if order["country"] == "US":
                return 5
            else:
                return 15
        else:
            return 0
    else:
        return 0
```

## Guard clauses
Handle the special cases **first** and return early. What's left is the main path, unindented:

```python
def shipping(order):
    if order is None or not order["items"]:
        return 0
    if order["country"] == "US":
        return 5
    return 15
```

## Techniques
- **Invert the condition**: `if valid: <long block>` becomes `if not valid: return ...` followed by the block.
- **`continue` in loops**: skip uninteresting items at the top of the loop body instead of wrapping
  the body in an `if`.
- **No `else` after `return`**: once a branch returns, the `else` only adds indentation.
- **Combine conditions** that lead to the same result with `or` / `and`, or name them:
  `is_empty = order is None or not order["items"]`.

## Watch out
Changing the order of checks can change behaviour when conditions overlap. Keep the original order
of the checks that return different results, and let the tests confirm it.

The metric to watch here is **deepest nesting**; aim for 2 levels or fewer inside a function.
