# Interpreter and Rule Execution

## Pipeline

```
text -> Lexer -> Parser -> AST -> Validator  (once, when the rule is added)
                               -> Interpreter (on every run_rules() call)
```

A single command such as `turn_on(hallway_light)` (`POST /run`, every button
in the UI) takes the same path through `parse_command()` and
`House.run_command()`, and runs right away.

## Tracing

`TracingInterpreter(Interpreter)` overrides `visit()`: it writes down the
method name, the node as text (`to_source()`), the depth and the result,
then calls `super().visit(node)`. The UI's Interpreter panel draws that list.

## Visitor pattern

`NodeVisitor.visit(node)` calls `visit_<ClassName>` using `getattr`. Both
`Interpreter` and `Validator` are visitors over the same tree.

## Names

| Where | Means | Examples |
|---|---|---|
| Condition | House variable | `temperature_livingroom`, `door_open`, `time` |
| First argument of an action | Device id or group | `AC_livingroom`, `all_lights` |
| Other arguments | Value (number, time or variable) | `24` |

## Actions

`turn_on`, `turn_off`, `set_brightness(target, value)`,
`set_target_temp(target, value)`. Only registered actions can be called.

## Semantics

- **Edge-triggered:** an action runs when its condition changes from false to
  true. A rule added while its condition is already true runs on the first
  `run_rules()`.
- Rules run in the order they were added.
- A runtime error is written to the activity log and does not stop other rules.
- A failed action is not retried until the condition becomes false, then true.
- A group action is not atomic: if one device fails, earlier ones stay changed.
