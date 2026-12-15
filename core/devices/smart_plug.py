"""
Lab 6 - Multiple inheritance and MRO.

SmartPlug inherits from two parents, like Duck(Flyer, Swimmer).
print(SmartPlug.__mro__) shows the C3 order Python searches:
SmartPlug -> EnergyMeter -> Device -> ABC -> object
"""

from core.devices.base_device import Device
from core.registry import register_device


class EnergyMeter:
    def energy_report(self):
        return f"{self.name} used {self.watts} W"


@register_device("smart_plug")
class SmartPlug(EnergyMeter, Device):  # Multiple inheritance
    def __init__(self, device_id, name, room, watts=0):
        super().__init__(device_id, name, room)
        self.is_on = False
        self.watts = watts

    def turn_on(self):
        self.is_on = True

    def turn_off(self):
        self.is_on = False

    def get_state(self):
        return {"is_on": self.is_on, "watts": self.watts}


if __name__ == "__main__":
    plug = SmartPlug("plug_1", "Kettle plug", "kitchen", watts=1500)
    print(SmartPlug.__mro__)
    print(plug.energy_report())  # from EnergyMeter
    print(plug.to_dict())        # from Device
