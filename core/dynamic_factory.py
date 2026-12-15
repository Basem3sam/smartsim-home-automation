"""
Lab 7 - Metaprogramming on SmartSim devices.

    python -m core.dynamic_factory
"""

import time
import types
from functools import wraps

from core.devices.base_device import Device
from core.devices.light import Light
from core.registry import register_device


# 1. Dynamic code generation via exec()
# (the rule engine never uses exec/eval: a rule could run any Python code)
def exec_demo():
    code = '''
x = 15
if x > 10:
    print("x is greater than 10")
else:
    print("x is less than or equal to 10")
'''
    exec(code)


# 2. Performance measuring decorator
def time_it(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        start_time = time.perf_counter()
        result = func(*args, **kwargs)
        end_time = time.perf_counter()
        print(f"[{func.__name__}] Executed in {end_time - start_time:.6f} seconds")
        return result
    return wrapper


# 3. Dynamic class creation via type()
def make_device_type(class_name, kind, state_names):
    """Build a new Device subclass at runtime, e.g. from a JSON config."""

    def __init__(self, device_id, name, room):
        Device.__init__(self, device_id, name, room)
        self.is_on = False

    def turn_on(self):
        self.is_on = True

    def turn_off(self):
        self.is_on = False

    def get_state(self):
        return {"is_on": self.is_on, "features": list(state_names)}

    cls = type(class_name, (Device,), {
        "__module__": __name__,
        "__init__": __init__,
        "turn_on": turn_on,
        "turn_off": turn_off,
        "get_state": get_state,
    })
    return register_device(kind)(cls)  # same decorator as the built-in devices


if __name__ == "__main__":
    exec_demo()

    Fan = make_device_type("Fan", "fan", ["speed"])
    fan = Fan("fan_1", "Ceiling fan", "bedroom")
    fan.turn_on()
    print(type(fan).__name__, type(fan).__mro__)
    print(fan.to_dict())

    # 4. Monkey-patching
    lamp = Light("lamp", "Lamp", "office")
    # Instance-level: only this lamp gets blink()
    lamp.blink = types.MethodType(lambda self: f"{self.device_id} blinks", lamp)
    print(lamp.blink())

    # Class-level: every Light, current and future, is affected
    original_turn_on = Light.turn_on

    def new_turn_on(self):
        print("Intercepted turn_on!")
        original_turn_on(self)

    Light.turn_on = new_turn_on
    lamp.turn_on()
    Light.turn_on = original_turn_on  # undo the patch

    @time_it
    def compute_sum(n):
        return sum(range(n))

    compute_sum(1000000)
