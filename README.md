# SmartSim

A smart-home simulator for the Dynamic Programming Languages practical.
You write rules like `IF door_open THEN turn_on(hallway_light)`, and our own
interpreter (lexer, parser, AST, visitor; no `eval`) runs them on a simulated house.

**Preparing for the exam?** Start with [docs/exam-guide.md](docs/exam-guide.md): setup, checks,
the live demo script, the study plan and model answers in one place.

## Run it

```bash
git clone https://github.com/Ahmad-Faraj/smartsim-home-automation.git
cd smartsim-home-automation
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000

## Use it

- **Click a room or device** on the plan to open its settings on the right.
- **Rules** (right sidebar): type a rule and press Enter, or pick an example. Use **×** to remove one.
- **Clock** (top): `+1 min`, `+30 min`, or type `22:00` and press Enter.
- **Interpreter** (bottom right): every button runs a command. Open an entry to see its tokens, AST and `visit_` steps.
- **Reset**: starts a new house. The terminal prints `Device ... destroyed` (that's `__del__`).

Try this: add `IF door_open THEN turn_on(hallway_light)`, click the front door, switch on **Door open**, and watch the hallway light turn on.

## Rule language

```
IF temperature_livingroom > 26 THEN turn_on(AC_livingroom)
IF time == 22:00 THEN turn_off(all_lights)
IF motion_detected AND time >= 19:00 THEN set_brightness(hallway_light, 40)
```

- **Conditions** read variables: `temperature_livingroom`, `door_open`, `motion_detected`, `time`.
- **Actions**: `turn_on`, `turn_off`, `set_brightness(x, n)`, `set_target_temp(x, n)`.
- **Targets**: a device id or a group like `all_lights`.

## Where each course topic is

Run any demo with `python -m <module>` (checked on Python 3.12; `dis` output changes between versions).

| Topic | File | Run |
|---|---|---|
| Bytecode, `dis` | `core/bytecode_demo.py` | `python -m core.bytecode_demo` |
| ABC vs Protocol | `core/devices/base_device.py`, `core/protocols.py` | |
| Memory, `__del__` | `core/memory_demo.py`, `Device.__del__` | `python -m core.memory_demo` |
| Dispatch tables | `SYMBOLS` in `core/language/lexer.py`, `COMPARISONS` in `interpreter.py`, `core/registry.py` | |
| Closures, decorators | `core/scheduler.py` | `python -m core.scheduler` |
| Inheritance, MRO | `core/devices/`, `core/devices/smart_plug.py` | `python -m core.devices.smart_plug` |
| `type()`, `exec`, monkey-patching | `core/dynamic_factory.py` | `python -m core.dynamic_factory` |
| Lexer, parser, AST, visitor | `core/language/` | |

## Tests

```bash
python -m pytest
```

## More

- [docs/exam-guide.md](docs/exam-guide.md): study, test and demo, all in one place
- [docs/architecture.md](docs/architecture.md): how the pieces fit
- [docs/grammar.md](docs/grammar.md): the rule grammar
- [docs/interpreter.md](docs/interpreter.md): how rules run
- [docs/api.md](docs/api.md): the HTTP endpoints

MIT licence. Team project by Basem Esam and team.
