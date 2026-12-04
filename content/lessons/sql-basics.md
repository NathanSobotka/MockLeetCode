# SELECT basics

A SQL query describes **what** rows you want, not how to find them. The database decides how.

## The shape of a query
```sql
SELECT name, salary          -- 5. which columns to return
FROM Employees               -- 1. which table
WHERE salary >= 80000        -- 2. which rows to keep
ORDER BY salary DESC, name   -- 6. how to sort them
LIMIT 3;                     -- 7. how many to return
```
The numbers show the order the database works in. That is why a column alias defined in `SELECT`
can be used in `ORDER BY` but not in `WHERE`: `WHERE` runs first.

## Sorting and ties
`ORDER BY a DESC, b` sorts by `a`, highest first, and uses `b` only to break ties in `a`. If an
interview question says "in name order when salaries are equal", it is asking for that second key.
Without a tie-break, two equal rows can come back in either order, and `LIMIT` might cut off a
different row each time.

## DISTINCT
`SELECT DISTINCT city FROM Customers` keeps one copy of each distinct row. It applies to the
whole row: `SELECT DISTINCT city, name` removes only rows where both values repeat.

## NULL: the most common trap
`NULL` means "unknown". Any comparison with it gives `NULL`, which `WHERE` treats as false:

| Expression | Result |
|---|---|
| `email = NULL` | NULL (so the row is never kept, even when email is NULL) |
| `email IS NULL` | true or false |
| `NULL = NULL` | NULL |
| `COALESCE(email, 'none')` | email, or 'none' when it is NULL |

Use `IS NULL` / `IS NOT NULL` to test for missing values.

## CASE: if/else per row
```sql
SELECT name,
       CASE
         WHEN price < 20  THEN 'budget'
         WHEN price < 100 THEN 'standard'
         ELSE 'premium'
       END AS band
FROM Products;
```
The first `WHEN` that is true wins, so order the conditions carefully. Without `ELSE`, rows that
match no branch get `NULL`.

## Checklist
- Which table holds each column I need?
- Does the question say "at least" (`>=`) or "more than" (`>`)?
- Could the column be NULL? Then use `IS NULL`, not `= NULL`.
- Is the ORDER BY complete, so that ties are broken the way the question asks?
