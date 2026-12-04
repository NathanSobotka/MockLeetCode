# Reading errors

Debugging is not guessing. It is a loop: **reproduce → locate → explain → fix → confirm**.
Most time is lost by skipping straight to "fix".

## 1. Reproduce with the smallest input
A failing test tells you *an* input that breaks the code. Shrink it: remove elements until it
stops failing, then add the last one back. A 3-element failure is far easier to trace by hand
than a 300-element one. In this app, **Run** with **custom input** is your reproduction lab.

## 2. Read the traceback from the bottom
```
Traceback (most recent call last):
  File "solution.py", line 9, in total
    return values[i] + values[i + 1]
IndexError: list index out of range
```
- The **last line** is the error type and message: what went wrong.
- The **line above it** is where it happened, in *your* code.
- Lines higher up are the path of calls that got there.

| Error | Usually means |
|---|---|
| `IndexError` | an index one past the end (look at loop bounds and `+ 1`) |
| `KeyError` | reading a dict key that was never set (use `.get` or check first) |
| `TypeError: ... NoneType` | a function returned `None` (a missing `return`) |
| `RecursionError` | the base case is never reached |
| `ZeroDivisionError` | an empty input reached a division |

## 3. A wrong answer has no traceback: make one
When the output is just wrong, compare **expected vs actual** and ask *which step first
diverges*. Add a `print` of the key variables inside the loop (prints show up under the test
in this app) and trace the small input by hand next to the printout. The first line where your
hand-trace and the printout disagree is the bug.

## 4. Fix the cause, not the symptom
If `total` is off by the last element, adding `+ values[-1]` at the end "passes" but leaves the
real bug (a loop that stops early). Fix the loop. A good fix is usually **one or two lines**;
the debug score rewards small, focused fixes.

## 5. Confirm
Run again, then think of one input that would have caught this bug (empty list? one item?
duplicates?) and run that too.

### Checklist
- [ ] Smallest failing input found
- [ ] Error line / first diverging step identified
- [ ] Can explain the bug in one sentence before changing code
- [ ] Fix touches the cause; re-ran visible tests and an edge case
