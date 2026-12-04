# Remove duplication

Copy-pasted code means every future change must be made in several places, and sooner or later one
copy gets missed. **Give each piece of knowledge one home.**

## Find what varies
Put the copies side by side and mark the differences:

```python
def cost_small(qty):
    price = qty * 2.0
    if qty > 100:
        price *= 0.9
    return round(price, 2)

def cost_large(qty):
    price = qty * 3.5
    if qty > 100:
        price *= 0.9
    return round(price, 2)
```
Only the unit price differs, so it becomes a parameter:
```python
BULK_QTY, BULK_DISCOUNT = 100, 0.9

def cost(qty, unit_price):
    price = qty * unit_price
    if qty > BULK_QTY:
        price *= BULK_DISCOUNT
    return round(price, 2)
```

## Tools
- **Parameters** for values that vary.
- **A loop over data** when the same code runs for each of several fields or names.
- **Passing a function** (`key=`, a small lambda) when the varying part is behaviour.
- **A shared helper** for a repeated sequence of steps.

## Don't over-merge
Two pieces of code that *look* alike but change for different reasons can stay separate. If a
merged function needs a boolean flag that switches half of its body, the merge went too far.

The metric to watch is **duplicated lines** (repeated non-trivial lines). Aim for zero.
