# Modern patterns

Patterns you will meet constantly in today's application code.

## Dependency Injection
**Intent:** an object receives the things it depends on (its *dependencies*) from outside, usually
through its constructor, instead of creating them itself.
```python
class OrderService:
    def __init__(self, repository, tax, notifier):     # injected
        self.repository, self.tax, self.notifier = repository, tax, notifier
```
- Tests can pass fakes, such as an in-memory repository or a notifier that records messages.
- One **composition root**, usually at startup, builds the real objects and wires them together.
- Signs it's missing: `SomeClass()` constructed deep inside business methods, or globals and
  singletons used for configuration.

## Repository
**Intent:** a collection-like object that hides *how* data is stored. Business code calls
`add`, `get` and `remove`, and never sees SQL, files or dicts.
```python
class BookRepository:
    def __init__(self): self._books = {}
    def add(self, book): self._books[book.isbn] = book
    def get(self, isbn): return self._books.get(isbn)
    def remove(self, isbn): return self._books.pop(isbn, None) is not None
```
Swap the in-memory version for a database version without touching the service.

## Null Object
**Intent:** instead of `None` and `if x is not None:` checks everywhere, use an object with the
same interface that does nothing.
```python
class NullLogger:
    def log(self, message): pass

logger = ConsoleLogger() if verbose else NullLogger()
logger.log("started")          # no None check needed
```

## Specification
**Intent:** business rules as small objects with `is_satisfied_by(item)` that can be combined with
and/or/not.
```python
class Spec:
    def __and__(self, other): return AndSpec(self, other)

class MaxPrice(Spec):
    def __init__(self, limit): self.limit = limit
    def is_satisfied_by(self, product): return product.price <= self.limit

cheap_books = MaxPrice(20) & InCategory("books")
```
Rules become reusable and testable on their own, and new combinations need no new code.

## Choosing
| Smell | Pattern |
|---|---|
| Classes build their own collaborators | Dependency Injection |
| Storage details leak into business logic | Repository |
| `if x is not None` repeated around an optional helper | Null Object |
| Filter conditions copy-pasted and combined by hand | Specification |
