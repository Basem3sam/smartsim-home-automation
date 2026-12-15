"""
Simulation engine - moves the clock and feeds readings into the House.

Time only advances when tick() is called, so the behaviour is predictable
and easy to test.
"""

MINUTES_PER_DAY = 24 * 60


class SimulationEngine:
    def __init__(self, house):
        self.house = house

    def step(self) -> list:
        """Run the rules once without moving the clock."""
        return self.house.run_rules()

    def tick(self, minutes: int = 1) -> list:
        """Advance the clock one minute at a time, running the rules each minute,
        so a rule such as `time == 22:00` is never skipped."""
        if not isinstance(minutes, int) or not 1 <= minutes <= MINUTES_PER_DAY:
            raise ValueError(f"minutes must be a whole number from 1 to {MINUTES_PER_DAY}")
        fired = []
        for _ in range(minutes):
            now = self.house.get_variable("time")
            self.house.set_variable("time", (now + 1) % MINUTES_PER_DAY)
            fired.extend(self.step())
        return fired

    def simulate(self, variable: str, value) -> list:
        """Change one environment variable, then run the rules.

        "time" takes "HH:MM", on/off variables take true/false, the rest a number.
        """
        current = self.house.get_variable(variable)  # unknown name -> error
        if variable == "time":
            hour, _, minute = str(value).partition(":")
            if not (hour.isdigit() and minute.isdigit()):
                raise ValueError('time must be a string like "22:00"')
            self.house.set_time(int(hour), int(minute))
        elif isinstance(current, bool):
            if not isinstance(value, bool):
                raise ValueError(f"{variable} must be true or false")
            self.house.set_variable(variable, value)
        else:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"{variable} must be a number")
            self.house.set_variable(variable, float(value))
        return self.step()
