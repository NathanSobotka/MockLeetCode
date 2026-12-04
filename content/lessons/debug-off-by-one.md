# Off-by-one and boundaries

The most common bug in all of programming: a loop or slice that includes one element too many
or too few.

## Know your range
- `range(n)` is `0 .. n-1` (n values). `range(a, b)` stops **before** `b`.
- `xs[a:b]` is also end-exclusive: `b - a` elements.
- `len(xs) - 1` is the **last valid index**, not the count.

```python
for i in range(len(xs) - 1):   # visits all but the last element
    total += xs[i]             # bug if you meant every element
```

## Pairs and neighbours
Comparing `xs[i]` with `xs[i + 1]` needs `range(len(xs) - 1)`; comparing with `xs[i - 1]` needs
`range(1, len(xs))`. Mixing the two forms is a classic `IndexError` or a silently skipped pair.

## Binary search boundaries
Pick one convention and keep it:
- **Closed** `[lo, hi]`: `while lo <= hi`, `hi = mid - 1`.
- **Half-open** `[lo, hi)`: `while lo < hi`, `hi = mid`.
Mixing them gives infinite loops or a missed last element.

## The boundary test table
Before trusting a loop, run it mentally on:

| Input | Why |
|---|---|
| empty | does it crash or return the right "nothing" answer? |
| one element | does the loop run zero or one times? |
| two elements | the smallest case with a neighbour |
| target at the first / last position | do both ends get checked? |

## Worked example
"Count positions where the value is bigger than the previous one."
```python
count = 0
for i in range(len(xs)):        # bug: i = 0 compares xs[0] with xs[-1]
    if xs[i] > xs[i - 1]:
        count += 1
```
Python's `xs[-1]` does not crash, it wraps around to the last element, so the bug hides.
Fix: `range(1, len(xs))`. One line.

### Checklist
- [ ] For each loop: first index? last index? how many iterations?
- [ ] Every `i + 1` / `i - 1` stays inside the list
- [ ] Empty, single and two-element inputs traced
