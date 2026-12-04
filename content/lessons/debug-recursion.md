# Recursion and algorithm bugs

## The three questions for any recursive function
1. **Base case:** is there one, is it correct, and is it reached for *every* input
   (including empty)? A missing or unreachable base case gives `RecursionError`.
2. **Progress:** does each call move toward the base case (smaller list, `n - 1`, a child
   node)? `helper(xs)` instead of `helper(xs[1:])` never shrinks.
3. **Combination:** is the recursive result *used*? The most common silent bug:
   ```python
   def depth(node):
       if not node:
           return 0
       depth(node.left)              # result thrown away
       return 1 + depth(node.right)
   ```
   Fix: `return 1 + max(depth(node.left), depth(node.right))`.

## Missing `return` in a branch
If one path ends without `return`, Python returns `None`. Symptoms: `TypeError: unsupported
operand ... NoneType`, or a search that "finds" nothing although the element exists.

## Memoisation bugs
- The memo key must include **everything** the answer depends on (`(i, j)`, not just `i`).
- Store **before** returning, and return the stored value when present.
- A memo dict defined at module level leaks between test cases: make it local.

## Invariants in classic algorithms
State, in words, what is true at the start of each loop iteration, e.g. "everything left of
`lo` is smaller than the target". Then check each line keeps it true. Typical breakages:
- binary search updating `lo = mid` (infinite loop) instead of `lo = mid + 1`
- BFS marking nodes visited when *popped* instead of when *pushed* (duplicates, slow)
- DP filling a table in an order where a cell reads a value not yet computed
- a sliding window that forgets to shrink, or shrinks before counting

### Checklist
- [ ] Base case correct and reached for the smallest inputs
- [ ] Every path returns a value; recursive results are used
- [ ] Memo key complete; memo local to the call
- [ ] Loop invariant written down and checked line by line
