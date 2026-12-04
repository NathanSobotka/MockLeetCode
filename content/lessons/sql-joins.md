# Joins

A join combines rows from two tables using a matching condition.

## INNER JOIN
```sql
SELECT o.id, c.name, o.amount
FROM Orders o
JOIN Customers c ON c.id = o.customer_id;
```
Only pairs that satisfy `ON` survive. An order whose customer doesn't exist disappears, and so does
a customer with no orders.

## LEFT JOIN
```sql
SELECT e.name, d.name
FROM Employees e
LEFT JOIN Departments d ON d.id = e.dept_id;
```
Every row of the **left** table is kept. Where nothing matches, the right side's columns are NULL.
Use it whenever "every employee must appear".

**Trap:** a condition on the right table in `WHERE` turns a LEFT JOIN back into an inner join,
because the NULL rows fail it. Put such conditions in `ON` instead:
```sql
LEFT JOIN Orders o ON o.customer_id = c.id AND o.amount > 100
```

## Anti-join: rows with no match
"Customers who never ordered":
```sql
SELECT c.id, c.name
FROM Customers c
LEFT JOIN Orders o ON o.customer_id = c.id
WHERE o.id IS NULL;              -- the unmatched rows

-- or, often clearer:
SELECT id, name FROM Customers c
WHERE NOT EXISTS (SELECT 1 FROM Orders o WHERE o.customer_id = c.id);
```
Avoid `NOT IN (SELECT customer_id FROM Orders)` when that column can be NULL: one NULL makes
`NOT IN` return no rows at all.

## Self-join
Managers are employees too, so join the table to itself with two aliases:
```sql
SELECT e.name AS employee, m.name AS manager
FROM Employees e
LEFT JOIN Employees m ON m.id = e.manager_id;
```

## Watch the row count
Joining one customer to five orders gives five rows. If you then `SUM` a customer column you
count it five times. Aggregate in a subquery or CTE first when the tables are at different levels.

## Checklist
- Must unmatched rows survive? LEFT JOIN. Must they be the answer? Anti-join.
- Am I filtering the right table of a LEFT JOIN in WHERE by mistake?
- Can the join multiply rows that I later sum?
