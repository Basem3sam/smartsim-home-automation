# Architecture & Concept Mapping

This document explains how SmartSim's internal design maps to core
concepts from Dynamic Programming Languages.

## 1. High-Level Flow

```
Browser (UI)
   │  POST /add_rule  { "rule": "IF temp > 28 THEN turn_on(AC)" }
   │  POST /run       { "command": "turn_on(hallway_light)" }   ← every button
   │  POST /simulate, /tick, /reset
   ▼
Flask app.py
   │
   ▼
core/language/lexer.py       → tokenizes the text
   │
   ▼
core/language/parser.py      → builds an AST (parse() for a rule,
   │                            parse_command() for one action)
   ▼
core/language/validator.py   → checks every name and argument count
   │
   ▼
core/language/interpreter.py → walks the AST (Visitor Pattern) and
   │                            runs the action on the devices
   ▼
core/devices/*.py            → device state changes (e.g. Light turns on)
   │
   ▼
JSON response: { state, explain } → JavaScript redraws the plan and adds
                                     an entry to the Interpreter panel
```

`explain` comes from `core/language/explain.py` and `TracingInterpreter`:
the tokens, the AST as nested objects and one record per `visit_` call.

## 2. Module Breakdown

### `core/devices/` — Object Models & Polymorphism (Lab 6)

- `base_device.py` defines an abstract `Device` class with `turn_on()`,
  `turn_off()`, `get_state()`.
- Subclasses (`Light`, `Thermostat`, `Lock`, `MotionSensor`) override these
  methods — classic polymorphism / dynamic dispatch.
- The interpreter never checks `isinstance()` — it just calls
  `device.turn_on()` and lets Python resolve the right method (duck typing).

### `core/language/` — Interpreter Design (Lab 8 & 9)

- `lexer.py`: converts a raw rule string into tokens (keywords,
  identifiers, numbers, operators). Operators and punctuation are looked up
  in the `SYMBOLS` dispatch table instead of an `if/elif` chain.
- `ast_nodes.py`: defines node types — `Condition`, `BinOp`, `Action`,
  `FunctionCall`. `to_source()` turns a tree back into rule text through
  the `SOURCE_WRITERS` dispatch table.
- `parser.py`: recursive descent parser building the AST from tokens.
- `interpreter.py`: a `NodeVisitor` that walks the AST using
  `getattr(self, f'visit_{type(node).__name__}')` — runtime
  introspection in action (Lab 6 concept reused here).
  `TracingInterpreter` subclasses it, overrides `visit()` and calls
  `super().visit()`, recording each step for the UI.
- `explain.py`: builds what the Interpreter panel shows (tokens, tree,
  the condition of every rule after a change).

### `core/registry.py` — First-Class Functions & Decorators (Lab 5)

- Devices and actions register themselves via decorators:
  `@register_device("light")`, `@register_action("turn_on")`.
- This builds a dispatch table at import time instead of long
  `if/elif` chains.

### `core/scheduler.py` — Closures (Lab 5)

- `every(minutes)` returns a closure that remembers when it last ran
  (`nonlocal last_run`), and `log_activity` is a decorator built with
  `functools.wraps`.

### `core/memory_demo.py` — Memory Management (Lab 4)

- Demonstrates `id()`, shallow vs deep copy when duplicating a room's
  device configuration — showing how aliasing can cause unintended
  shared state.

### `core/dynamic_factory.py` — Metaprogramming (Lab 7)

- Uses `type(name, bases, dict)` to create new device types at runtime
  without modifying existing source code, shows `exec`, a `@time_it`
  decorator and monkey-patching an instance and a class.

## 3. Why No External Parsing Library?

The rule parser is built entirely from scratch (lexer + recursive
descent parser) to demonstrate understanding of interpreter design,
rather than relying on `eval()` or third-party libraries like `lark`
or `ply`.

## 4. Design Decisions

- **Flask over Tkinter**: chosen for simpler, more visual UI using
  HTML/CSS instead of a desktop canvas API.
- **No polling**: the page loads `/state` once; every action returns
  the new state, so the page only redraws after something changes.
- **One process, one house**: the house lives in the Flask app object,
  which is enough for a single-user simulator.
