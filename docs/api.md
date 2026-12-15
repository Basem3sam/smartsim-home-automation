# HTTP API

All endpoints live in `app.py`. Requests and responses are JSON. The Flask
layer only translates between HTTP and `core/`.

## Errors

An invalid rule or value gives **400**:

```json
{ "error": "Unknown variable 'humidity'", "type": "UnknownVariableError" }
```

## Reading state

### `GET /`
The HTML page.

### `GET /state`
The whole house, as returned by `House.snapshot()`:

```json
{
  "time": "08:00",
  "devices": [{ "id": "hallway_light", "name": "Hallway Light", "room": "hallway",
                "type": "Light", "is_on": false, "brightness": 100 }],
  "groups": { "all_lights": ["light_livingroom", "hallway_light"] },
  "variables": { "time": 480, "temperature_livingroom": 22.0, "motion_detected": false, "door_open": false },
  "rules": [{ "id": 1, "text": "IF door_open THEN turn_on(hallway_light)" }],
  "log": [{ "time": "08:00", "message": "Rule 1 added: ..." }]
}
```

### `GET /devices`
Every device with its introspection data (`inspect`: type, `id()`, MRO, public
attributes, state). The UI's Inspector panel shows it.

## Changing the house

Each of these returns the new `state` (same shape as `GET /state`) and an
`explain` object that the page's Interpreter panel draws: what the lexer,
parser and interpreter did. Its `kind` says which shape it has.

### `POST /add_rule`
```json
{ "rule": "IF temperature_livingroom > 28 THEN turn_on(AC_livingroom)" }
```
Returns **201** `{ "rule": { "id": 1, "text": "..." }, "state": {...} }`.
The rule is parsed and validated first; if it is invalid nothing is stored.
It runs on the next `/simulate` or `/tick`.
`explain`: `{ "kind": "rule", "source", "tokens", "tree" }`.

### `DELETE /rules/<id>`
Removes a rule. Returns `{ "state": {...} }`; **400** if there is no such rule.

### `POST /run`
Runs one action right now, through the same Lexer -> Parser -> Validator ->
Interpreter path as a rule (every button on the page uses this).

```json
{ "command": "set_brightness(hallway_light, 40)" }
```
`explain`: `{ "kind": "command", "source", "tokens", "tree", "trace", "targets" }`.
`tokens` is the lexer output (`[{ "type": "IDENTIFIER", "value": "set_brightness" }, ...]`),
`tree` the AST as nested objects, and `trace` one entry per `visit_` call:
`{ "depth": 1, "method": "visit_FunctionCall", "source": "...", "result": ... }`.

### `POST /simulate`
Sets one environment variable, then runs the rules.

```json
{ "variable": "temperature_livingroom", "value": 31 }
```
`time` takes `"HH:MM"`, on/off variables take `true`/`false`, the rest take a number.
Returns `{ "fired": [{ "rule_id": 1, "action": "turn_on", "targets": ["AC_livingroom"] }], "state": {...}, "explain": {...} }`.
`explain`: `{ "kind": "simulate", "variable", "before", "after", "checks" }`, where
`checks` has one `{ "id", "source", "value", "trace" }` per rule (the condition
evaluated after the change; `error` instead of `value` if it failed).

### `POST /tick`
```json
{ "minutes": 30 }
```
Moves the clock forward one minute at a time (default 1, at most 1440) and runs
the rules after every minute, so `time == 22:00` is never skipped. Same answer
shape as `/simulate`; `explain` is `{ "kind": "tick", "minutes", "before", "after", "checks" }`.

### `POST /reset`
Starts again from the default house. The old house loses its last reference,
so each old device's `__del__` runs and prints `Device ... destroyed` in the
server console (Lab 4). Returns `{ "state": {...}, "explain": { "kind": "reset", "destroyed": [ids] } }`.
