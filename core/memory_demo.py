"""
Lab 4 - Memory Management, the lab's examples run on SmartSim devices.

    python -m core.memory_demo
"""

import copy
import gc

from core.devices.light import Light


def references():
    print("--- 1. How References Work")
    # 'a' points to a Light object
    a = Light("lamp", "Lamp", "office")
    # 'b' points to exact same memory address
    b = a
    print(id(a))
    print(id(b))  # Identical addresses


def identity_vs_equality():
    print("--- Identity vs. Equality (is vs ==)")
    x = [1, 2, 3]
    y = x
    z = [1, 2, 3]
    print(x is y)  # True  (same memory object)
    print(x is z)  # False (different memory objects)
    print(x == z)  # True  (equal internal values)


def aliasing():
    print("--- 2. Mutable Objects & Aliasing")
    light1 = Light("lamp", "Lamp", "office")
    light2 = light1  # Creates reference alias
    light2.turn_on()
    print(light1.is_on)  # Output: True (light1 affected!)


def copying_rooms():
    print("--- 3. Copying Nested Structures (cloning a room)")
    original = {"room": "office", "devices": [Light("lamp", "Lamp", "office")]}
    shallow = copy.copy(original)
    deep = copy.deepcopy(original)

    original["devices"][0].turn_on()

    print(shallow["devices"][0].is_on)  # True  -> Mutated! (shares the Light)
    print(deep["devices"][0].is_on)     # False -> Independent!


def modify_light(light):
    light.set_brightness(10)  # Mutates shared object


def pass_by_object_reference():
    print("--- 4. Pass-by-Object-Reference")
    my_light = Light("lamp", "Lamp", "office")
    modify_light(my_light)
    print(my_light.brightness)  # Output: 10


def destructor():
    print("--- Destructor (__del__)")
    light = Light("temp_light", "Temp", "office")
    other = light
    del light   # 'other' still points to it, no destructor yet
    print("after del light")
    del other   # last reference gone -> "Device temp_light destroyed"
    print("after del other")


def garbage_collector():
    print("--- Interacting with Garbage Collector")
    gc.enable()   # Enable automatic collection
    # Manual collection cycle
    freed = gc.collect()
    print(f"Freed {freed} objects")
    # Inspection & Threshold Tuning
    print("Thresholds:", gc.get_threshold())


def circular_references():
    print("--- Handling Circular References")
    gc.disable()
    a = Light("node_a", "A", "lab")
    b = Light("node_b", "B", "lab")
    a.ref = b  # Circular reference loop
    b.ref = a

    del a  # Variable bindings removed, but
    del b  # cyclic reference persists!
    print("after del a, b (nothing destroyed yet)")

    gc.collect()  # Reclaims isolated cyclic nodes
    gc.enable()


if __name__ == "__main__":
    references()
    identity_vs_equality()
    aliasing()
    copying_rooms()
    pass_by_object_reference()
    destructor()
    garbage_collector()
    circular_references()
