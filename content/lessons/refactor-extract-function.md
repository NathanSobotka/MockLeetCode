# Extract function

A function that does five things is hard to read, test and change. Pull each *step* out into its
own small function whose name explains the step.

## Spotting the seams
Look for:
- a comment that labels a block (`# validate input`, `# compute totals`): the comment is the name
  of the function you should extract;
- blank lines separating "paragraphs" of code;
- a block that uses only a few variables and produces one result.

## The steps
1. Pick one block. Note which variables it **reads** (become parameters) and which it **produces**
   (become the return value).
2. Move it into `def step_name(params) -> result:`.
3. Replace the block with a call. **Run the tests.**
4. Repeat.

```python
def report(orders):
    # total of paid orders
    total = 0
    for o in orders:
        if o["paid"]:
            total += o["amount"]
    # format
    return f"Paid: {total:.2f}"
```
becomes
```python
def paid_total(orders):
    return sum(o["amount"] for o in orders if o["paid"])

def report(orders):
    return f"Paid: {paid_total(orders):.2f}"
```

## Helpers inside a class
In these problems your code lives in `class Solution`. Helpers can be extra methods
(`self._paid_total(orders)`), `@staticmethod`s, or plain functions defined above the class.
Keep the required method name and signature unchanged: the tests call it.

## A good size
A function you can read without scrolling, ideally under ~15 lines, with one level of abstraction:
either it does the detailed work or it coordinates other functions, not both.
