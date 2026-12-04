# Creational patterns

These patterns are about **how objects get created**, so the code that *uses* objects doesn't
have to know exactly which class to build or how.

## Factory Method
**Intent:** a single function or method decides which class to instantiate.
**Use when:** callers know *what* they want ("an sms sender") but shouldn't depend on the concrete class.

```python
class EmailSender:
    def send(self, to, text): return f"EMAIL to {to}: {text}"

class SmsSender:
    def send(self, to, text): return f"SMS to {to}: {text}"

SENDERS = {"email": EmailSender, "sms": SmsSender}

def create_sender(channel):
    return SENDERS[channel]()      # the one place that knows the classes
```
Adding a channel means adding a class and one registry entry. The callers don't change.

## Abstract Factory
**Intent:** a factory that makes a whole *family* of related objects that belong together
(light-theme button + light-theme checkbox).
**Use when:** mixing products from different families would be a bug.

```python
class DarkTheme:
    def create_button(self): return DarkButton()
    def create_checkbox(self): return DarkCheckbox()
```
Client code receives a factory and only calls `create_*`, so it can never mix themes.

## Builder
**Intent:** build a complex object step by step, often with a fluent API, then `build()` it.
**Use when:** a constructor would need many optional parameters.

```python
class PizzaBuilder:
    def __init__(self): self._size, self._toppings = "medium", []
    def size(self, s): self._size = s; return self
    def add(self, t): self._toppings.append(t); return self
    def build(self): return Pizza(self._size, tuple(self._toppings))

pizza = PizzaBuilder().size("large").add("olives").build()
```
In Python, keyword arguments with defaults often remove the need for a Builder. Use one when the
steps have rules (validation, ordering) or the result should be immutable.

## Prototype
**Intent:** create new objects by **copying** an existing one.
**Use when:** construction is expensive or the object is configured at runtime.

```python
import copy

class Shape:
    def clone(self):
        return copy.deepcopy(self)   # deep: the copy must not share mutable lists
```
**Trap:** a shallow copy shares inner lists, so tagging the copy also tags the original.

## Singleton
**Intent:** exactly one instance, reachable from anywhere.

```python
class Config:
    _instance = None
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance.values = {}
        return cls._instance
```
**Caution:** a Singleton is global state. It hides dependencies and makes tests leak into each
other. In Python a module-level object is already a singleton. Prefer passing the object in
(see Dependency Injection) unless there truly must be only one.
