import pytest

from core.devices.light import Light
from core.devices.lock import Lock
from core.devices.sensor import MotionSensor
from core.devices.thermostat import Thermostat
from core.errors import (
    ActionError,
    UnknownActionError,
    UnknownTargetError,
    UnknownVariableError,
    ValidationError,
)
from core.house import LOG_LIMIT, House, build_default_house, format_time


@pytest.fixture
def house():
    return House()


# ---------- devices ----------

def test_add_device_stores_it_by_id(house):
    lamp = Light("lamp", "Lamp", "room")
    house.add_device(lamp)
    assert house.get_device("lamp") is lamp


def test_add_device_duplicate_id_raises(house):
    house.add_device(Light("lamp", "Lamp", "room"))
    with pytest.raises(ValueError):
        house.add_device(Light("lamp", "Other", "room"))


def test_create_device_builds_through_the_registry(house):
    lamp = house.create_device("light", "lamp", "Lamp", "room")
    assert isinstance(lamp, Light)
    assert house.get_device("lamp") is lamp


def test_create_device_passes_extra_arguments(house):
    thermostat = house.create_device("thermostat", "t", "T", "room", current_temp=30.0)
    assert thermostat.current_temp == 30.0


def test_create_device_unknown_kind_raises(house):
    with pytest.raises(ValueError):
        house.create_device("toaster", "x", "X", "room")


def test_get_device_unknown_raises(house):
    with pytest.raises(UnknownTargetError):
        house.get_device("ghost")


# ---------- groups and targets ----------

def test_groups_are_built_from_device_kinds(house):
    house.create_device("light", "l1", "L1", "room")
    house.create_device("light", "l2", "L2", "room")
    house.create_device("lock", "door", "Door", "room")
    assert house.groups() == {"all_lights": ["l1", "l2"], "all_locks": ["door"]}


def test_group_names_follow_all_kind_s_pattern(house):
    house.create_device("thermostat", "t", "T", "room")
    house.create_device("motion_sensor", "m", "M", "room")
    assert set(house.groups()) == {"all_thermostats", "all_motion_sensors"}


def test_groups_only_exist_for_kinds_present(house):
    assert house.groups() == {}


def test_resolve_targets_single_device(house):
    lamp = house.create_device("light", "lamp", "Lamp", "room")
    assert house.resolve_targets("lamp") == [lamp]


def test_resolve_targets_group(house):
    l1 = house.create_device("light", "l1", "L1", "room")
    l2 = house.create_device("light", "l2", "L2", "room")
    house.create_device("lock", "door", "Door", "room")
    assert house.resolve_targets("all_lights") == [l1, l2]


def test_resolve_targets_unknown_raises(house):
    with pytest.raises(UnknownTargetError):
        house.resolve_targets("nothing_here")


def test_device_added_later_joins_its_group(house):
    house.create_device("light", "l1", "L1", "room")
    house.create_device("light", "l2", "L2", "room")
    assert len(house.resolve_targets("all_lights")) == 2


def test_unregistered_device_class_still_gets_a_group(house):
    class Fan(Light):
        pass

    house.add_device(Fan("fan", "Fan", "room"))
    assert "all_fans" in house.groups()


# ---------- variables ----------

def test_declare_and_get_variable(house):
    house.declare_variable("humidity", 40)
    assert house.get_variable("humidity") == 40
    assert house.has_variable("humidity")


def test_get_unknown_variable_raises(house):
    with pytest.raises(UnknownVariableError):
        house.get_variable("nope")


def test_set_unknown_variable_raises(house):
    with pytest.raises(UnknownVariableError):
        house.set_variable("nope", 1)


def test_set_variable_updates_value(house):
    house.declare_variable("humidity", 40)
    house.set_variable("humidity", 55)
    assert house.get_variable("humidity") == 55


def test_variables_property_returns_a_copy(house):
    house.declare_variable("humidity", 40)
    house.variables["humidity"] = 99
    assert house.get_variable("humidity") == 40


# ---------- bindings ----------

def test_binding_runs_when_the_value_changes(house):
    seen = []
    house.declare_variable("humidity", 40)
    house.bind("humidity", seen.append)
    house.set_variable("humidity", 55)
    assert seen == [55]


def test_binding_does_not_run_when_the_value_is_unchanged(house):
    seen = []
    house.declare_variable("humidity", 40)
    house.bind("humidity", seen.append)
    house.set_variable("humidity", 40)
    assert seen == []


def test_several_bindings_all_run(house):
    first, second = [], []
    house.declare_variable("humidity", 40)
    house.bind("humidity", first.append)
    house.bind("humidity", second.append)
    house.set_variable("humidity", 41)
    assert first == [41] and second == [41]


def test_bind_unknown_variable_raises(house):
    with pytest.raises(UnknownVariableError):
        house.bind("nope", print)


def test_binding_can_drive_a_device(house):
    thermostat = house.create_device("thermostat", "ac", "AC", "room")
    house.declare_variable("temp", 22.0)
    house.bind("temp", thermostat.set_current_temp)
    house.set_variable("temp", 31.5)
    assert thermostat.current_temp == 31.5


# ---------- time ----------

def test_time_variable_exists_and_starts_at_midnight(house):
    assert house.get_variable("time") == 0
    assert house.time_text == "00:00"


def test_set_time_stores_minutes_since_midnight(house):
    house.set_time(22, 0)
    assert house.get_variable("time") == 1320


def test_set_time_matches_time_literal_minutes(house):
    from core.language.ast_nodes import TimeLiteral

    house.set_time(7, 30)
    assert house.get_variable("time") == TimeLiteral(7, 30).minutes


def test_time_text_is_zero_padded(house):
    house.set_time(7, 5)
    assert house.time_text == "07:05"


@pytest.mark.parametrize("hour, minute", [(24, 0), (0, 60), (-1, 0), (12, -5)])
def test_set_time_rejects_invalid_values(house, hour, minute):
    with pytest.raises(ValueError):
        house.set_time(hour, minute)


def test_format_time_helper():
    assert format_time(0) == "00:00"
    assert format_time(1439) == "23:59"


# ---------- activity log ----------

def test_log_event_records_message_and_time(house):
    house.set_time(9, 15)
    house.log_event("Rule fired")
    assert list(house.log) == [{"time": "09:15", "message": "Rule fired"}]


def test_log_keeps_only_the_latest_entries(house):
    for number in range(LOG_LIMIT + 20):
        house.log_event(f"event {number}")
    assert len(house.log) == LOG_LIMIT
    assert house.log[0]["message"] == "event 20"
    assert house.log[-1]["message"] == f"event {LOG_LIMIT + 19}"


# ---------- snapshot ----------

def test_snapshot_has_the_expected_keys(house):
    assert set(house.snapshot()) == {"time", "devices", "groups", "variables", "rules", "log"}


def test_snapshot_describes_devices_and_state(house):
    house.create_device("light", "lamp", "Lamp", "room")
    house.set_time(8, 0)
    snap = house.snapshot()
    assert snap["time"] == "08:00"
    assert snap["devices"][0]["id"] == "lamp"
    assert snap["devices"][0]["is_on"] is False
    assert snap["groups"] == {"all_lights": ["lamp"]}
    assert snap["variables"]["time"] == 480


# ---------- default house ----------

def test_default_house_has_the_expected_devices():
    house = build_default_house()
    assert set(house.devices) == {
        "light_livingroom",
        "hallway_light",
        "AC_livingroom",
        "front_door",
        "hallway_sensor",
    }
    assert isinstance(house.get_device("AC_livingroom"), Thermostat)
    assert isinstance(house.get_device("front_door"), Lock)
    assert isinstance(house.get_device("hallway_sensor"), MotionSensor)


def test_default_house_has_the_readme_variables():
    house = build_default_house()
    for name in ("temperature_livingroom", "motion_detected", "door_open", "time"):
        assert house.has_variable(name)


def test_default_house_starts_at_eight_in_the_morning():
    assert build_default_house().time_text == "08:00"


def test_default_house_all_lights_group_has_two_lights():
    house = build_default_house()
    assert len(house.resolve_targets("all_lights")) == 2


def test_default_house_temperature_feeds_the_thermostat():
    house = build_default_house()
    house.set_variable("temperature_livingroom", 30.0)
    assert house.get_device("AC_livingroom").current_temp == 30.0


def test_default_house_motion_feeds_the_sensor():
    house = build_default_house()
    house.set_variable("motion_detected", True)
    assert house.get_device("hallway_sensor").motion_detected is True
    house.set_variable("motion_detected", False)
    assert house.get_device("hallway_sensor").motion_detected is False


def test_default_house_door_open_starts_false():
    assert build_default_house().get_variable("door_open") is False


def test_default_houses_do_not_share_state():
    first = build_default_house()
    second = build_default_house()
    first.get_device("hallway_light").turn_on()
    first.set_variable("temperature_livingroom", 35.0)
    assert second.get_device("hallway_light").is_on is False
    assert second.get_device("AC_livingroom").current_temp == 22.0


# ---------- removing rules ----------
