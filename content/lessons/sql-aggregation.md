# Grouping and aggregates

Aggregate functions turn many rows into one value: `COUNT`, `SUM`, `AVG`, `MIN`, `MAX`.

## GROUP BY
```sql
SELECT customer_id, COUNT(*) AS orders, SUM(amount) AS total
FROM Orders
GROUP BY customer_id;
```
`GROUP BY customer_id` puts all rows with the same customer into one group, and every aggregate is
then computed once per group. Each output row is one group.

**Rule:** every column in `SELECT` must either be in `GROUP BY` or be inside an aggregate. Most
databases reject `SELECT customer_id, amount ... GROUP BY customer_id` because "which amount?" has
no answer. SQLite allows it but returns an arbitrary row's value, so don't rely on it.

## WHERE vs HAVING
| | Filters | Runs | Can use aggregates? |
|---|---|---|---|
| `WHERE` | rows | before grouping | no |
| `HAVING` | groups | after grouping | yes |

```sql
SELECT dept_id, SUM(salary)
FROM Employees
WHERE dept_id IS NOT NULL      -- drop rows first
GROUP BY dept_id
HAVING SUM(salary) > 200000;   -- then drop small groups
```

## COUNT variants
| Expression | Counts |
|---|---|
| `COUNT(*)` | rows |
| `COUNT(email)` | rows where email is not NULL |
| `COUNT(DISTINCT city)` | different non-NULL cities |

Aggregates skip NULLs: `AVG(bonus)` averages only the rows that have a bonus.

## Averages and rounding
- `AVG(grade)` already returns a decimal number.
- `SUM(a) / COUNT(*)` with whole numbers does **integer division** in SQLite (7 / 2 = 3). Write
  `1.0 * SUM(a) / COUNT(*)` to get 3.5.
- `ROUND(x, 2)` keeps two decimal places.

## Checklist
- What is one output row? That's your GROUP BY.
- Is the filter about single rows (WHERE) or about a group's total (HAVING)?
- Is there an integer division hiding in a ratio?
