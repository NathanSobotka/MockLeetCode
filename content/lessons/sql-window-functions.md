# Window functions

A window function computes a value for each row from a set of related rows, **without** merging
the rows like `GROUP BY` does.

```sql
function(...) OVER (PARTITION BY <group> ORDER BY <order> [frame])
```
- `PARTITION BY` splits the rows into independent groups (like GROUP BY, but rows are kept).
- `ORDER BY` orders rows inside each partition.
- The frame (optional) limits which neighbouring rows are used.

## Ranking
| Salaries | ROW_NUMBER | RANK | DENSE_RANK |
|---|---|---|---|
| 100 | 1 | 1 | 1 |
| 100 | 2 | 1 | 1 |
| 90 | 3 | 3 | 2 |

- **ROW_NUMBER** for "the first row per group" (always unique: add a tie-break).
- **DENSE_RANK** for "top 3 distinct values".

You can't use a window function in `WHERE` (it runs after `WHERE`). Compute it in a CTE or subquery and
filter outside:
```sql
WITH ranked AS (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY order_date, id) AS rn
  FROM Orders
)
SELECT * FROM ranked WHERE rn = 1;
```

## Looking at neighbours
- `LAG(x)` is the previous row's `x` (NULL for the first row); `LEAD(x)` is the next row's.
- `revenue - LAG(revenue) OVER (ORDER BY month)` gives month-over-month change.

## Running totals and frames
```sql
SUM(amount) OVER (PARTITION BY account_id ORDER BY day, id)                        -- running total
AVG(revenue) OVER (ORDER BY day ROWS BETWEEN 2 PRECEDING AND CURRENT ROW)          -- moving average
COUNT(*) OVER (PARTITION BY dept_id)                                               -- group size on every row
```
With `ORDER BY` and no frame, the default frame runs from the first row up to the current row (and
includes rows tied with it on the ORDER BY columns). Make the order unique, for example `day, id`, so
tied rows don't get the same running total.

## Checklist
- Do I need to keep every row and add a computed column? Window function, not GROUP BY.
- Top-N per group: rank in a CTE, filter outside.
- Which ranking function matches how the question treats ties?
