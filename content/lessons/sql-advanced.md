# Advanced SQL patterns

These come up in harder interview questions. Each one is a technique you can reuse.

## Recursive CTEs: hierarchies of unknown depth
```sql
WITH RECURSIVE chart(id, name, level) AS (
  SELECT id, name, 1 FROM Employees WHERE manager_id IS NULL      -- start: the top
  UNION ALL
  SELECT e.id, e.name, c.level + 1                                  -- step: one level down
  FROM Employees e JOIN chart c ON e.manager_id = c.id
)
SELECT * FROM chart;
```
The step keeps running on the rows it just produced until it produces none. Use it for org charts,
category trees and "all ancestors". **Trap:** a cycle in the data loops forever, so add a depth limit
when cycles are possible.

## Gaps and islands: consecutive runs
Inside one run of consecutive days, *date − row number* is constant:

| login_date | row number | date − row number |
|---|---|---|
| Jan 1 | 1 | Dec 31 |
| Jan 2 | 2 | Dec 31 |
| Jan 5 | 3 | Jan 2 |

```sql
WITH days AS (SELECT DISTINCT user_id, login_date FROM Logins),
islands AS (
  SELECT user_id,
         julianday(login_date) - ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY login_date) AS grp
  FROM days
)
SELECT user_id, grp, COUNT(*) AS streak FROM islands GROUP BY user_id, grp;
```
Remove duplicates first, or a repeated day breaks the pattern.

## Median without a MEDIAN function
Number the rows and count the group, then average the middle one or two:
```sql
WHERE rn IN ((cnt + 1) / 2, (cnt + 2) / 2)   -- integer division: 5 rows -> 3,3; 6 rows -> 3,4
```

## Pivoting with conditional aggregation
Rows to columns:
```sql
SUM(CASE WHEN quarter = 1 THEN amount ELSE 0 END) AS q1,
SUM(CASE WHEN quarter = 2 THEN amount ELSE 0 END) AS q2
```

## Ratios and retention
- `1.0 * part / whole` avoids integer division.
- In SQLite a boolean expression is 1 or 0, so `SUM(condition)` counts the rows where it is true.
- Handle the empty case: `COALESCE(ROUND(ratio, 2), 0)`.

## Dates in SQLite
Dates are text in `'YYYY-MM-DD'` form, which sorts correctly as text. Useful functions:
`date(d, '+1 day')`, `strftime('%Y-%m', d)` (the month), and `julianday(d)` (a day number you can
subtract).

## Checklist
- Unknown depth? Recursive CTE.
- "Consecutive"? Gaps and islands.
- Rows to columns? CASE inside SUM.
- A ratio? Watch integer division and the empty case.
