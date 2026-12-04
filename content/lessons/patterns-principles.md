# Design principles

Design patterns are named solutions to problems that keep coming up in object-oriented code.
They are not rules: each one is a trade-off. Under every pattern sit a few principles, and it's
worth learning those first.

## SOLID
| Letter | Principle | In one line |
|---|---|---|
| **S** | Single Responsibility | A class has one reason to change. |
| **O** | Open/Closed | Add behaviour by adding code (a new class), not by editing working code. |
| **L** | Liskov Substitution | A subclass must work anywhere its parent is expected. |
| **I** | Interface Segregation | Many small interfaces beat one fat one. |
| **D** | Dependency Inversion | Depend on abstractions (what something does), not concrete classes. |

## Composition over inheritance
Inheritance couples a child to every detail of its parent. Composition means an object **has** a
helper object and delegates to it, so you can swap the helper at runtime. Strategy, Decorator,
Bridge and State are all composition.

```python
class Checkout:
    def __init__(self, shipping):     # any object with .cost(weight)
        self.shipping = shipping

    def total(self, price, weight):
        return price + self.shipping.cost(weight)
```

## Program to an interface
In Python an "interface" is usually just a set of method names (duck typing). You can make it
explicit with `abc.ABC` and `@abstractmethod`, or with `typing.Protocol`:

```python
from abc import ABC, abstractmethod

class Shipping(ABC):
    @abstractmethod
    def cost(self, weight: int) -> int: ...
```

## Signs that a pattern might help
- An `if/elif` on a type or mode string appears in several places → Strategy, State, or polymorphism.
- Many places construct the same objects with complex setup → Factory or Builder.
- You need to add behaviour to objects without touching their class → Decorator.
- Two parts of the system shouldn't know about each other → Observer, Mediator, Facade.

## Signs a pattern is overkill
- Only one implementation exists and no second one is coming.
- The pattern adds more classes than the problem has concepts.

## How pattern problems are scored here
1. The **tests** check behaviour through one entry class.
2. A **structure check** reads your code (it never runs it) and looks for the pattern's shape,
   such as "at least three strategy classes with a `cost` method".
3. An **AI review** grades pattern fit, responsibilities, extensibility and readability.
