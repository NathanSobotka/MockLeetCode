# Behavioral patterns II

## Chain of Responsibility
**Intent:** pass a request along a chain of handlers until one handles it.
```python
class Handler:
    def __init__(self, successor=None): self.successor = successor
    def handle(self, request):
        if self.can_handle(request):
            return self.process(request)
        return self.successor.handle(request) if self.successor else "unhandled"
```
The sender doesn't know which handler will answer. Handlers can be reordered or added without
changing the others. Examples: middleware, support escalation, event bubbling.

## Mediator
**Intent:** objects talk to a central mediator instead of to each other, so N objects need N links
instead of N² links.
```python
class ChatRoom:
    def __init__(self): self.members = {}
    def send(self, sender, text):
        return [m.receive(sender, text) for name, m in self.members.items() if name != sender]
```
The users only know the room. **Trap:** the mediator itself can grow into a "god object", so keep
its responsibilities narrow.

## Memento
**Intent:** capture an object's state in a snapshot so it can be restored later, without exposing
its internals.
```python
class Snapshot:
    def __init__(self, x, y, items): self.x, self.y, self.items = x, y, frozenset(items)

class Game:
    def save(self): return Snapshot(self.x, self.y, self.items)
    def restore(self, s): self.x, self.y, self.items = s.x, s.y, set(s.items)
```
Copy mutable state into the snapshot. Otherwise later changes leak into the saved game.

## Visitor
**Intent:** add new operations over a fixed set of node classes without editing those classes.
Each node has `accept(visitor)` which calls `visitor.visit_<node>(self)`. This is called double dispatch.
```python
class Add:
    def __init__(self, left, right): self.left, self.right = left, right
    def accept(self, v): return v.visit_add(self)

class Evaluate:
    def visit_num(self, n): return n.value
    def visit_add(self, n): return n.left.accept(self) + n.right.accept(self)
```
A new operation (printing, type checking) is a new visitor class. The trade-off: a new *node* type
means updating every visitor.

## Interpreter
**Intent:** represent each grammar rule of a small language as a class with `interpret(context)`;
a sentence is a tree of those objects.
```python
class Greater:
    def __init__(self, name, limit): self.name, self.limit = name, limit
    def interpret(self, ctx): return ctx.get(self.name, 0) > self.limit

class And:
    def __init__(self, *parts): self.parts = parts
    def interpret(self, ctx): return all(p.interpret(ctx) for p in self.parts)
```
It suits small rule or filter languages. For anything big, use a real parser.
