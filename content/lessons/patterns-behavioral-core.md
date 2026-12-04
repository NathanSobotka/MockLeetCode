# Behavioral patterns I

These patterns are about **how objects divide up work and communicate**.

## Strategy
**Intent:** a family of interchangeable algorithms behind one interface, chosen at runtime.
```python
class Standard:  def cost(self, w): return 5 + w
class Express:   def cost(self, w): return 10 + 2 * w

class Checkout:
    def __init__(self, strategy): self.strategy = strategy
    def cost(self, w): return self.strategy.cost(w)     # no if/elif on the method name
```
The `if method == "express"` chain disappears. Choosing the strategy (often through a dict) happens
in one place.

## Observer
**Intent:** subjects notify a list of subscribers when something happens, without knowing who
they are.
```python
class Market:
    def __init__(self): self.observers = []
    def subscribe(self, observer): self.observers.append(observer)
    def update(self, symbol, price):
        return [o.notify(symbol, price) for o in self.observers]
```
Event systems, GUI callbacks and pub/sub all use this pattern. **Trap:** forgetting to unsubscribe,
which keeps dead observers alive.

## Command
**Intent:** turn a request into an object with `execute()`, and usually `undo()`, so requests can
be queued, logged and undone.
```python
class TypeText:
    def __init__(self, doc, text): self.doc, self.text = doc, text
    def execute(self): self.doc.content += self.text
    def undo(self): self.doc.content = self.doc.content[:-len(self.text)]
```
For undo/redo, keep two stacks. Executing a new command clears the redo stack.

## State
**Intent:** an object changes behaviour when its internal state changes, as if it changed class.
Each state is a class that handles the events allowed in that state and returns the next state.
```python
class Draft:
    def submit(self, doc): doc.state = InReview(); return True
    def approve(self, doc): return False
```
This replaces `if self.state == "draft": ... elif self.state == "review": ...` repeated in every method.

## Template Method
**Intent:** a base class defines the *skeleton* of an algorithm and subclasses fill in steps.
```python
class Report:
    def generate(self, rows):
        return self.header() + "".join(self.row(r) for r in rows) + self.footer()
    def footer(self): return ""          # a hook with a default
```
This is inheritance-based, unlike Strategy, which uses composition. Use it when the steps' order is
fixed and only the details vary.

## Iterator
**Intent:** walk through a collection without exposing how it's stored. In Python, implement
`__iter__` / `__next__`, or more simply write a **generator** with `yield`:
```python
def every_other(songs):
    for index in range(0, len(songs), 2):
        yield songs[index]
```
Several traversal orders can live side by side as separate generators or iterator classes.
