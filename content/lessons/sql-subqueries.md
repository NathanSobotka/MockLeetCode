# Subqueries and CTEs

A subquery is a query inside another query. A CTE (`WITH`) gives a subquery a name so you can read
the query top to bottom.

## Scalar subquery: one value
```sql
SELECT (SELECT DISTINCT salary FROM Employees ORDER BY salary DESC LIMIT 1 OFFSET 1);
```
A subquery used as a value must return at most one row and one column. If it returns no rows, the
value is NULL. That is exactly what "return NULL if there is no second-highest salary" needs.

## Correlated subquery: once per outer row
```sql
SELECT name, salary FROM Employees e
WHERE salary > (SELECT AVG(salary) FROM Employees x WHERE x.dept_id = e.dept_id);
```
The inner query refers to `e` from the outer query, so it is evaluated for every employee. It is easy
to write but can be slow on big tables; a join to precomputed results is usually faster.

## CTE: name the steps
```sql
WITH avg_pay AS (
  SELECT dept_id, AVG(salary) AS avg_salary
  FROM Employees
  GROUP BY dept_id
)
SELECT e.name, e.salary
FROM Employees e
JOIN avg_pay a ON a.dept_id = e.dept_id
WHERE e.salary > a.avg_salary;
```
Several CTEs can follow each other (`WITH a AS (...), b AS (... FROM a ...)`), and each can use
the ones before it. Interviewers like CTEs because each step can be explained on its own.

## EXISTS and NOT EXISTS
`EXISTS (subquery)` is true if the subquery returns any row. Combine two `NOT EXISTS` for
"for all" questions (relational division):
```sql
-- students missing no course = students who took every course
SELECT s.name FROM Students s
WHERE NOT EXISTS (
  SELECT 1 FROM Courses c
  WHERE NOT EXISTS (SELECT 1 FROM Enrollments e WHERE e.student_id = s.id AND e.course_id = c.id)
);
```

## Checklist
- Can I describe the answer as steps? Make each step a CTE.
- Does a scalar subquery really return at most one row?
- "Every" / "all" questions: double NOT EXISTS, or compare counts.
