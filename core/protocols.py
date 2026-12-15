"""
Section 3 - Protocol vs abstract class.

Device (core/devices/base_device.py) is the abstract-class version: every
device class inherits from Device(ABC), like MySQLDatabase(DataBase).

HouseView is the Protocol version: House never inherits from it, it just
has the same methods, like MySQLDatabase / FirebaseDatabase in Protocol.txt.
The Interpreter only needs these two methods.
"""

from typing import Protocol


class HouseView(Protocol):
    def get_variable(self, name: str):
        pass

    def resolve_targets(self, name: str) -> list:
        pass
