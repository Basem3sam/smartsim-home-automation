"""The interpreter console: /run, parse_command, to_source and the trace."""

import pytest

from app import create_app
from core.errors import SmartSimError
from core.house import build_default_house
from core.language.ast_nodes import to_source, to_tree
from core.language.interpreter import TracingInterpreter
from core.language.parser import ParseError, parse, parse_command


@pytest.fixture
def house():
    return build_default_house()


@pytest.fixture
def client(house):
    return create_app(house).test_client()


@pytest.mark.parametrize("text", [
    "IF door_open THEN turn_on(hallway_light)",
    "IF temperature_livingroom > 26 AND time >= 19:00 OR door_open THEN turn_on(AC_livingroom)",
    "IF (door_open OR motion_detected) AND time < 06:30 THEN set_brightness(hallway_light, 40)",
])
def test_to_source_round_trips(text):
    tree = parse(text)
    assert to_source(tree) == text
    assert parse(to_source(tree)) == tree


def test_parse_command_reads_one_action():
    action = parse_command("set_brightness(hallway_light, 40)")
    assert to_tree(action) == {
        "node": "Action",
        "call": {
            "node": "FunctionCall",
            "name": "set_brightness",
            "args": [{"node": "Identifier", "name": "hallway_light"},
                     {"node": "NumberLiteral", "value": 40.0}],
        },
    }


@pytest.mark.parametrize("text", ["IF door_open THEN turn_on(x)", "turn_on(x) extra", "turn_on("])
def test_parse_command_rejects_other_input(text):
    with pytest.raises(ParseError):
        parse_command(text)


def test_tracing_interpreter_records_each_visit(house):
    interpreter = TracingInterpreter(house)
    assert interpreter.evaluate(parse("IF time >= 07:00 THEN turn_on(x)").condition) is True
    assert [step["method"] for step in interpreter.trace] == [
        "visit_Condition", "visit_Identifier", "visit_TimeLiteral",
    ]
    assert interpreter.trace[1]["result"] == 480 and interpreter.trace[1]["depth"] == 1


def test_run_command_changes_devices_and_logs(house):
    result = house.run_command("turn_on(all_lights)")
    assert result.targets == ("light_livingroom", "hallway_light")
    assert all(house.get_device(d).is_on for d in result.targets)
    assert "Ran turn_on(all_lights)" in house.log[-1]["message"]


def test_run_command_is_validated(house):
    with pytest.raises(SmartSimError):
        house.run_command("set_brightness(front_door, 10)")
    assert house.get_device("front_door").is_locked


def test_run_endpoint_explains_what_ran(client):
    data = client.post("/run", json={"command": "set_brightness(hallway_light, 30)"}).get_json()
    explain = data["explain"]
    assert explain["kind"] == "command" and explain["targets"] == ["hallway_light"]
    assert [t["type"] for t in explain["tokens"]][:2] == ["IDENTIFIER", "LPAREN"]
    assert explain["trace"][0]["method"] == "visit_Action"
    light = next(d for d in data["state"]["devices"] if d["id"] == "hallway_light")
    assert light["brightness"] == 30 and light["is_on"]


def test_run_endpoint_rejects_bad_commands(client):
    response = client.post("/run", json={"command": "fly(hallway_light)"})
    assert response.status_code == 400
    assert client.post("/run", json={}).status_code == 400


def test_simulate_explains_each_rule(client):
    client.post("/add_rule", json={"rule": "IF door_open THEN turn_on(hallway_light)"})
    data = client.post("/simulate", json={"variable": "door_open", "value": True}).get_json()
    explain = data["explain"]
    assert (explain["before"], explain["after"]) == (False, True)
    assert explain["checks"][0]["value"] is True
    assert data["fired"][0]["rule_id"] == 1


def test_tick_and_reset_explain(client):
    data = client.post("/tick", json={"minutes": 30}).get_json()
    assert (data["explain"]["before"], data["explain"]["after"]) == ("08:00", "08:30")
    data = client.post("/reset").get_json()
    assert "front_door" in data["explain"]["destroyed"]
