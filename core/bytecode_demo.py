"""
Section 2 - Bytecode. Same steps as the section code
(bytecode python coding.txt), run on SmartSim functions.

    python -m core.bytecode_demo
"""

import dis

from core.devices.light import Light
from core.registry import register_device


def analyze(func):
    # --- Method 1: Simple disassembly ---
    print(f"=== Disassembly of {func.__qualname__} using dis.dis() ===")
    dis.dis(func)

    # --- Method 2: Detailed analysis using dis.Bytecode ---
    print("\n=== Detailed Bytecode Analysis ===")
    bytecode = dis.Bytecode(func)
    for instr in bytecode:
        # Each instruction object has attributes like opname, argval, offset, etc.
        print(f"Offset: {instr.offset:>3} | "
              f"OpCode: {instr.opname:<20} | "
              f"Arg: {str(instr.argval):<10} | "
              f"Starts Line: {instr.starts_line}")

    # --- Inspect bytecode, constants, variables, and names ---
    print("\n=== Code Object Details ===")
    code_obj = func.__code__
    print(f"Bytecode: {code_obj.co_code}")
    print(f"Constants: {code_obj.co_consts}")
    print(f"Variable names: {code_obj.co_varnames}")  # Local variable names used in the function
    print(f"Names used: {code_obj.co_names}")  # Global variable names used in the function
    print(f"Number of locals: {code_obj.co_nlocals}")
    print(f"Globals count: {len(code_obj.co_names)}")
    print(f"Stack size: {code_obj.co_stacksize}")  # maximum stack depth needed for the function
    print()


if __name__ == "__main__":
    analyze(Light.turn_on)        # attributes + an if/else jump
    analyze(register_device)      # a closure: MAKE_CELL / LOAD_DEREF
