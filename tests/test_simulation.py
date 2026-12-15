"""SimulationEngine: step, tick and simulate."""

import pytest

from core.errors import UnknownVariableError
from core.house import build_default_house
from core.simulation_engine import SimulationEngine


@pytest.fixture
def house():
    return build_default_house()  # starts at 08:00


@pytest.fixture
def engine(house):
    return SimulationEngine(house)


# ---------- step and tick ----------

def test_step_runs_rules_without_moving_the_clock(house, engine):
    house.add_rule("IF time == 08:00 THEN turn_on(hallway_light)")
    assert len(engine.step()) == 1
    assert house.time_text == "08:00"


def test_tick_advances_one_minute_by_default(house, engine):
    engine.tick()
    assert house.time_text == "08:01"


def test_tick_advances_many_minutes(house, engine):
    engine.tick(90)
    assert house.time_text == "09:30"


def test_tick_wraps_after_midnight(house, engine):
    house.set_time(23, 59)
    engine.tick(2)
    assert house.time_text == "00:01"


def test_big_tick_does_not_skip_a_time_rule(house, engine):
    house.set_time(21, 50)
    light = house.get_device("hallway_light")
    light.turn_on()
    house.add_rule("IF time == 22:00 THEN turn_off(all_lights)")
    fired = engine.tick(30)
    assert [result.rule_id for result in fired] == [1]
    assert light.is_on is False
    assert house.time_text == "22:20"


def test_time_rule_fires_once_a_day(house, engine):
    house.add_rule("IF time == 22:00 THEN turn_off(all_lights)")
    assert len(engine.tick(1440)) == 1
    assert len(engine.tick(1440)) == 1


def test_tick_accepts_a_whole_day(house, engine):
    engine.tick(1440)
    assert house.time_text == "08:00"


@pytest.mark.parametrize("minutes", [0, -1, 1441, 1.5, "5", None])
def test_tick_rejects_bad_minutes(house, engine, minutes):
    with pytest.raises(ValueError):
        engine.tick(minutes)
    assert house.time_text == "08:00"


# ---------- simulate ----------

def test_simulate_temperature_updates_device_and_runs_rules(house, engine):
    house.add_rule("IF temperature_livingroom > 28 THEN turn_on(AC_livingroom)")
    fired = engine.simulate("temperature_livingroom", 31)
    ac = house.get_device("AC_livingroom")
    assert len(fired) == 1
    assert house.get_variable("temperature_livingroom") == 31
    assert ac.current_temp == 31
    assert ac.is_on is True


def test_simulate_booleans_fire_a_combined_rule(house, engine):
    house.add_rule("IF motion_detected AND door_open THEN turn_on(hallway_light)")
    assert engine.simulate("motion_detected", True) == []
    assert len(engine.simulate("door_open", True)) == 1
    assert house.get_device("hallway_light").is_on is True


def test_simulate_motion_updates_the_sensor(house, engine):
    engine.simulate("motion_detected", True)
    assert house.get_device("hallway_sensor").motion_detected is True


def test_simulate_time_sets_the_clock_and_runs_rules(house, engine):
    house.add_rule("IF time == 22:00 THEN turn_on(hallway_light)")
    assert len(engine.simulate("time", "22:00")) == 1
    assert house.time_text == "22:00"


@pytest.mark.parametrize(
    "value",
    ["24:00", "12:60", "12", "ab:cd", "1:2:3", "", 1320, None],
)
def test_simulate_rejects_bad_time(house, engine, value):
    with pytest.raises(ValueError):
        engine.simulate("time", value)
    assert house.time_text == "08:00"


@pytest.mark.parametrize(
    "value",
    ["30", True, None],
)
def test_simulate_rejects_bad_numbers(house, engine, value):
    before = house.get_variable("temperature_livingroom")
    with pytest.raises(ValueError):
        engine.simulate("temperature_livingroom", value)
    assert house.get_variable("temperature_livingroom") == before


@pytest.mark.parametrize("value", [1, 0, "true", None])
def test_simulate_rejects_bad_booleans(house, engine, value):
    with pytest.raises(ValueError):
        engine.simulate("door_open", value)
    assert house.get_variable("door_open") is False


def test_simulate_unknown_variable_raises(engine):
    with pytest.raises(UnknownVariableError):
        engine.simulate("humidity", 50)


def test_rejected_value_does_not_run_rules(house, engine):
    house.set_variable("door_open", True)
    house.add_rule("IF door_open THEN turn_on(hallway_light)")
    with pytest.raises(ValueError):
        engine.simulate("door_open", "yes")
    assert house.get_device("hallway_light").is_on is False
