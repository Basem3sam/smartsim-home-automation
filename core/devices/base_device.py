"""
Device base class — Lab 6 concept: abstract base classes, inheritance,
and a shared interface that every concrete device type must implement.
"""

from abc import ABC, abstractmethod


class Device(ABC):
    """
    Abstract base class for every smart home device.

    Subclasses must implement turn_on(), turn_off() and get_state().
    This class cannot be instantiated directly — attempting Device(...)
    raises TypeError, exactly like DataBase(ABC) in the OOP labs.
    """

    def __init__(self, device_id: str, name: str, room: str):
        self.device_id = device_id
        self.name = name
        self.room = room

    @abstractmethod
    def turn_on(self) -> None:
        """Activate the device (exact meaning depends on the device type)."""
        raise NotImplementedError

    @abstractmethod
    def turn_off(self) -> None:
        """Deactivate the device (exact meaning depends on the device type)."""
        raise NotImplementedError

    @abstractmethod
    def get_state(self) -> dict:
        """Return a dict describing this device's current state."""
        raise NotImplementedError

    def to_dict(self) -> dict:
        """
        Common representation used by the Flask /state and /devices
        endpoints. Combines identity info with whatever get_state()
        reports for this specific device type.
        """
        return {
            "id": self.device_id,
            "name": self.name,
            "room": self.room,
            "type": type(self).__name__,
            **self.get_state(),
        }

    def __del__(self):
        """Destructor: runs when the last reference to this device is gone."""
        try:
            print(f"Device {self.device_id} destroyed", flush=True)
        except Exception:  # print may already be gone at interpreter exit
            pass

    def __repr__(self) -> str:
        return f"{type(self).__name__}(id={self.device_id!r}, room={self.room!r})"
