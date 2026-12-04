# Structural patterns

These patterns are about **how classes and objects are combined** into larger structures while
staying flexible.

## Adapter
**Intent:** make an existing class fit the interface your code expects, without editing it.
```python
class FahrenheitAdapter:
    def __init__(self, legacy):            # legacy has read_f10() -> tenths of °F
        self.legacy = legacy
    def celsius(self):
        return (self.legacy.read_f10() / 10 - 32) * 5 / 9
```
The rest of the code only ever calls `celsius()`.

## Bridge
**Intent:** split one hierarchy into two that vary independently, for example *shapes* and
*renderers*. A shape **has** a renderer instead of there being one class per combination
(`AsciiCircle`, `SvgCircle`, ...). Two shapes × three renderers = 5 classes, not 6, and the gap grows fast.

## Composite
**Intent:** treat single objects and groups of objects through the same interface.
```python
class File:
    def __init__(self, size): self._size = size
    def size(self): return self._size

class Folder:
    def __init__(self): self.children = []
    def size(self): return sum(child.size() for child in self.children)
```
The caller asks anything for its `size()` and the tree recursion happens by itself.

## Decorator
**Intent:** wrap an object to add behaviour, keeping the same interface. Wrappers can stack.
```python
class Milk:
    def __init__(self, inner): self.inner = inner
    def cost(self): return self.inner.cost() + 50
    def description(self): return self.inner.description() + " + milk"

drink = Milk(Syrup(Latte()))
```
(Python's `@decorator` syntax for functions is the same idea applied to functions.)

## Facade
**Intent:** one simple front door to a complicated subsystem. `HomeTheater.watch(movie)` turns on
the amplifier, the projector and the lights in the right order. Callers don't need to know the
steps. The subsystem classes remain available for advanced use.

## Flyweight
**Intent:** share immutable objects instead of storing a copy in each user.
**Use when:** you have very many small objects with repeated state, such as text styles shared by
millions of characters.
```python
class StyleFactory:
    def __init__(self): self._cache = {}
    def get(self, font, size):
        key = (font, size)
        if key not in self._cache:
            self._cache[key] = Style(font, size)
        return self._cache[key]
```
Shared flyweights must be **immutable**, or changing one changes everyone's.

## Proxy
**Intent:** a stand-in with the same interface that controls access to the real object:
- **lazy** proxies create the real object only when it's first needed;
- **caching** proxies remember results;
- **protection** proxies check permissions.
```python
class LazyImage:
    def __init__(self, name): self.name, self._real = name, None
    def display(self):
        if self._real is None:
            self._real = RemoteImage(self.name)   # the expensive load happens once
        return self._real.display()
```
