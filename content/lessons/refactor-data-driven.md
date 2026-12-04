# Replace conditionals with data

Long `if/elif` chains that map an input to a value or a rule are really a *table* written as code.

## Lookup tables
```python
if grade == "A":
    points = 4
elif grade == "B":
    points = 3
elif grade == "C":
    points = 2
else:
    points = 0
```
becomes
```python
GRADE_POINTS = {"A": 4, "B": 3, "C": 2}
points = GRADE_POINTS.get(grade, 0)
```
Adding a grade is now a one-line data change, and the branch count drops to zero.

## Ranges and thresholds
Sorted thresholds replace `if x >= 90 ... elif x >= 80 ...`:
```python
BANDS = [(90, "A"), (80, "B"), (70, "C")]
def letter(score):
    return next((g for limit, g in BANDS if score >= limit), "F")
```

## Dispatch dictionaries
When each case does something different, map keys to functions:
```python
HANDLERS = {"add": lambda a, b: a + b, "mul": lambda a, b: a * b}
result = HANDLERS[op](a, b)
```

## Polymorphism
When several functions all switch on the same `kind`, make one small class per kind with the same
method names. Each class holds its own rule; adding a kind means adding a class, not editing every
`if`. (The Strategy and State patterns in the Design Patterns track are this idea, named.)

## Keep behaviour identical
Check the default case (`else`) and the order of overlapping conditions: a table must give exactly
the same answer for every input the chain did.
