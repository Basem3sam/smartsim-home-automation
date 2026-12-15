"""House.add_rule / run_rules, including the README examples end to end."""

import pytest

from core.errors import UnknownTargetError
from core.house import build_default_house
from core.language.parser import ParseError


@pytest.fixture
def house():
    return build_default_house()


def messages(house):
    return [entry["message"] for entry in house.log]


def failures(house):
    return [message for message in messages(house) if "failed" in message]


# ---------- adding rules ----------

def test_add_rule_stores_it_with_increasing_ids(house):
    first = house.add_rule("IF door_open THEN turn_on(hallway_light)")
    second = house.add_rule("IF door_open THEN turn_off(hallway_light)")
    assert (first.rule_id, second.rule_id) == (1, 2)
    assert list(house.rules) == [1, 2]


def test_add_rule_does_not_execute_it(house):
    house.set_variable("door_open", True)
    house.add_rule("IF door_open THEN turn_on(hallway_light)")
    assert house.get_device("hallway_light").is_on is False


@pytest.mark.parametrize(
    "text, error",
    [
        ("IF door_open turn_on(hallway_light)", ParseError),
        ("IF door_open THEN turn_on(ghost)", UnknownTargetError),
    ],
)
def test_invalid_rule_is_not_stored(house, text, error):
    with pytest.raises(error):
        house.add_rule(text)
    assert house.rules == {}


def test_snapshot_lists_rules(house):
    house.add_rule("  IF door_open THEN turn_on(hallway_light)  ")
    assert house.snapshot()["rules"] == [
        {"id": 1, "text": "IF door_open THEN turn_on(hallway_light)"}
    ]


# ---------- README examples ----------

def test_temperature_example(house):
    house.add_rule("IF temperature_livingroom > 28 THEN turn_on(AC_livingroom)")
    assert house.run_rules() == []
    house.set_variable("temperature_livingroom", 30)
    fired = house.run_rules()
    assert [result.rule_id for result in fired] == [1]
    assert house.get_device("AC_livingroom").is_on is True


def test_motion_and_door_example(house):
    house.add_rule("IF motion_detected AND door_open THEN turn_on(hallway_light)")
    house.set_variable("motion_detected", True)
    assert house.run_rules() == []
    house.set_variable("door_open", True)
    house.run_rules()
    assert house.get_device("hallway_light").is_on is True


def test_night_time_example(house):
    house.add_rule("IF time == 22:00 THEN turn_off(all_lights)")
    light = house.get_device("hallway_light")
    light.turn_on()
    house.run_rules()
    assert light.is_on is True
    house.set_time(22, 0)
    house.run_rules()
    assert light.is_on is False


# ---------- edge triggering ----------

def test_rule_fires_once_while_the_condition_stays_true(house):
    house.add_rule("IF door_open THEN turn_on(hallway_light)")
    house.set_variable("door_open", True)
    assert len(house.run_rules()) == 1
    house.get_device("hallway_light").turn_off()  # manual override
    assert house.run_rules() == []
    assert house.get_device("hallway_light").is_on is False


def test_rule_fires_again_after_becoming_false(house):
    house.add_rule("IF door_open THEN turn_on(hallway_light)")
    for value in (True, False, True):
        house.set_variable("door_open", value)
        house.run_rules()
    fired = [message for message in messages(house) if "fired" in message]
    assert len(fired) == 2


def test_rules_run_in_the_order_they_were_added(house):
    house.add_rule("IF door_open THEN turn_on(hallway_light)")
    house.add_rule("IF door_open THEN turn_off(hallway_light)")
    house.set_variable("door_open", True)
    assert [result.rule_id for result in house.run_rules()] == [1, 2]
    assert house.get_device("hallway_light").is_on is False


# ---------- errors at run time ----------

def test_failing_action_is_logged_once_and_others_still_run(house):
    house.add_rule("IF door_open THEN set_brightness(all_lights, 150)")
    house.add_rule("IF door_open THEN turn_on(AC_livingroom)")
    house.set_variable("door_open", True)
    assert [result.rule_id for result in house.run_rules()] == [2]
    house.run_rules()
    assert len(failures(house)) == 1
    assert house.get_device("AC_livingroom").is_on is True


# ---------- removing rules ----------

def test_remove_rule(house):
    rule = house.add_rule("IF door_open THEN turn_on(hallway_light)")
    house.remove_rule(rule.rule_id)
    assert house.rules == {}
    house.set_variable("door_open", True)
    assert house.run_rules() == []


def test_remove_unknown_rule(house):
    with pytest.raises(ValueError):
        house.remove_rule(99)


def test_delete_rule_endpoint():
    from app import create_app
    client = create_app().test_client()
    client.post("/add_rule", json={"rule": "IF door_open THEN turn_on(hallway_light)"})
    assert client.delete("/rules/1").get_json()["state"]["rules"] == []
    assert client.delete("/rules/1").status_code == 400
