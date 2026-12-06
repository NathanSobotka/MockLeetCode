# Content audit notes

`python -m app.content.audit` checks every problem's words against its data. This file records
what a human concluded about findings the tool can't decide, so they aren't re-reviewed.

## Explanation flags (55): all reviewed 2026-12-05, all correct

The audit flags numbers in an example's explanation that it can't derive from the example's
input/output with simple arithmetic (sums, running sums, counts, indexes, pairwise +/-/x).
Each of the 55 was recomputed by hand from the example data. None is wrong; they are flagged
because they come from a step the tool doesn't model:

| Why the tool can't trace it | Problems |
|---|---|
| Digits read as a number (lists/strings of digits, binary, Roman, versions) | add-two-numbers (x2), add-two-numbers-ii, sum-root-to-leaf-numbers (x2), convert-binary-number-in-a-linked-list, add-binary, roman-to-integer, compare-version-numbers, excel-sheet-column-title, remove-k-digits, largest-number, count-and-say, decode-ways, count-binary-substrings, gray-code, open-the-lock, binary-watch |
| Intermediate states of a simulation | baseball-game, broken-calculator, dota2-senate, number-of-recent-calls, dungeon-game, n-th-tribonacci-number, happy-number (x2), find-the-winner-of-the-circular-game (x2) |
| Products, squares, divisions, ceilings | sqrt-x, k-closest-points-to-origin, koko-eating-bananas, minimum-speed-to-arrive-on-time, basic-calculator-ii, burst-balloons, max-dot-product-of-two-subsequences, island-perimeter, integer-break, perfect-squares, arranging-coins, combination-sum-iii |
| Character counts / codes | ransom-note, determine-if-two-strings-are-close, sort-characters-by-frequency, minimum-deletions-to-make-character-frequencies-unique, minimum-ascii-delete-sum-for-two-strings (c+a = 99+97, a+d = 97+100) |
| Counting arguments and alternatives | letter-tile-possibilities, count-square-submatrices-with-all-ones, distinct-subsequences, out-of-boundary-paths, knight-probability-in-chessboard, number-of-dice-rolls-with-target-sum (x2), number-of-operations-to-make-network-connected, find-k-pairs-with-smallest-sums, path-sum-ii |

If a new flag appears, recompute it by hand; if it is right, add it to the table above.

## Prose constraints (42 lines in 40 problems)

Constraints written in words ("number of nodes in each list", "p != q; both present") are
restated as predicates in `app/content/consistency.py` `PROSE` and checked against every
example, visible, hidden and generated input. If you reword one of those constraint lines, update
its predicate: the audit reports a rule whose text no longer matches.

## Consistency checks

`app/content/consistency.py` (input keys, types, shapes, contradictory tests, smallest sizes,
text hygiene). On 2026-12-05 it found 54 issues, all fixed:
- 40 solve problems whose description never named a parameter (e.g. "the transactions" for
  `changes`): each description now names it.
- compare-version-numbers: a constraint about `version`, split into `version1` / `version2`.
- word-pattern: no test used a one-character `s`; two hidden tests added.
Debug/refactor/pattern problems are exempt from the parameter-naming check: the student starts
from complete code whose function names every parameter.

Added the same day (text and SQL checks, all 622 problems):
- misspellings (a fixed list of common ones), "Example N" past the last example: none found.
- unbalanced brackets outside code spans and quotes (half-open intervals like `[4, 6)` count
  as balanced): 2 found, both explanations that wrote bracket characters bare ("The ] arrives
  while ( is ..."); now quoted. Explanations are shown as plain text, so quotes, not backticks.
- explanation naming a character class the description doesn't (longest phrase first, so
  "letters and digits" is not also "letters"): 1 found, smallest-string-with-swaps said
  "letters" where the description says "characters"; reworded.
- SQL row order: the 28 `exact` problems all state their order and all use ORDER BY; the 2
  `unordered` ones say "any order". Each reference was also re-run with every table stored
  back to front (rows reversed, PRIMARY KEY dropped so the rowid order flips too): no output
  changed, so no problem leaves a tie that a correct student query could break differently.

## LLD prompts (7): software scope

Only parking-lot said "the classes and their interactions, not a database or a UI". The other
six now say it too, each keeping its own focus (scheduling, move validation, ...).
`app/content/lld.py` rejects a prompt that doesn't name the classes and rule out a database and UI.

## Interview Prep "asked as" names (23): reviewed 2026-12-05

Each `classic:` name in content/interview_prep.yaml was compared with the problem's actual
input, output and core algorithm. 22 are the same task with a new story (some state a detail
the classic leaves implicit, e.g. merge-reservations: adjacent stays don't merge). One was not:
- k-loudest-readings returns the k largest values, sorted; "Kth Largest Element in an Array"
  returns one value. Same technique (size-k heap / quickselect; the k-th largest is the last
  item of the answer), so it stays on the list, labelled "(variant: return all k largest)".
Difficulty can't disagree: the Interview Prep page shows the problem's own difficulty (the
prep file has no difficulty field).
