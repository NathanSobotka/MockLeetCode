# State and mutation

These bugs depend on *history*: the code is fine on the first call and wrong on the second, or
fine until two variables secretly share one list.

## Aliasing: two names, one object
```python
row = [0] * 3
grid = [row] * 3      # three references to the SAME list
grid[0][0] = 1        # changes every row
```
Fix: `grid = [[0] * 3 for _ in range(3)]`. Same trap: `best = current` for a list you keep
modifying. Copy it: `best = current[:]` or `list(current)`.

## Mutable default arguments
```python
def add(item, bag=[]):   # the list is created ONCE, when the function is defined
    bag.append(item)
    return bag
```
The second call sees the first call's items. Fix: `bag=None` then `if bag is None: bag = []`.
In this app's design problems, the same thing happens with **class attributes**:
`class Cache: items = {}` is shared by every instance; set `self.items = {}` in `__init__`.

## Mutating while iterating
Removing from a list while looping over it skips elements; changing a dict's size while
iterating raises `RuntimeError`. Build a new list (`[x for x in xs if keep(x)]`) or iterate
over a copy.

## State that should be reset
Counters, `visited` sets or running totals created **outside** the loop or function that should
own them carry values from one run into the next. Ask: "Where should this start fresh?"

## Technique: print identities
`print(id(a), id(b))`: equal ids mean one object. Or `a is b`.

### Checklist
- [ ] Every list/dict that is copied is really copied (not just re-named)
- [ ] No mutable defaults, no shared class-level containers
- [ ] Nothing is added/removed from a collection while looping over it
- [ ] Accumulators are created where their lifetime begins
