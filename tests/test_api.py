"""Write endpoints: /add_rule, /simulate, /tick and /reset."""

import pytest

from app import create_app
from core.house import build_default_house

HOT_RULE = "IF temperature_livingroom > 28 THEN turn_on(AC_livingroom)"
DOOR_RULE = "IF door_open THEN turn_on(hallway_light)"


@pytest.fixture
def house():
    return build_default_house()  # starts at 08:00


@pytest.fixture
def client(house):
    return create_app(house).test_client()


# ---------- POST /add_rule ----------

def test_add_rule_returns_201_with_the_rule_and_state(house, client):
    response = client.post("/add_rule", json={"rule": HOT_RULE})
    assert response.status_code == 201
    data = response.get_json()
    assert data["rule"] == {"id": 1, "text": HOT_RULE}
    assert data["state"] == house.snapshot()
    assert list(house.rules) == [1]


def test_add_rule_gives_each_rule_its_own_id(client):
    client.post("/add_rule", json={"rule": HOT_RULE})
    second = client.post("/add_rule", json={"rule": DOOR_RULE})
    assert second.get_json()["rule"]["id"] == 2


def test_add_rule_strips_surrounding_spaces(client):
    response = client.post("/add_rule", json={"rule": f"  {HOT_RULE}  "})
    assert response.get_json()["rule"]["text"] == HOT_RULE


@pytest.mark.parametrize(
    "rule",
    [
        "this is not a rule",
        "IF temperature_livingroom > 28",
        "IF humidity > 5 THEN turn_on(hallway_light)",
        "IF door_open THEN turn_on(ghost)",
        "IF door_open THEN explode(hallway_light)",
    ],
)
def test_add_rule_rejects_invalid_rules_and_stores_nothing(house, client, rule):
    response = client.post("/add_rule", json={"rule": rule})
    assert response.status_code == 400
    assert response.get_json()["error"]
    assert house.rules == {}


@pytest.mark.parametrize("body", [{}, {"rule": 5}, {"rule": ""}, {"rule": "   "}, {"rule": None}])
def test_add_rule_rejects_a_missing_or_bad_rule_field(client, body):
    response = client.post("/add_rule", json=body)
    assert response.status_code == 400
    assert response.get_json()["type"] == "ValueError"


@pytest.mark.parametrize("body", [[], "text", 5])
def test_add_rule_rejects_a_body_that_is_not_an_object(client, body):
    assert client.post("/add_rule", json=body).status_code == 400


def test_add_rule_rejects_a_missing_body(client):
    assert client.post("/add_rule").status_code == 400


def test_add_rule_rejects_a_non_json_body(client):
    response = client.post("/add_rule", data=HOT_RULE, content_type="text/plain")
    assert response.status_code == 400


def test_add_rule_does_not_run_the_rule(house, client):
    house.set_variable("door_open", True)
    client.post("/add_rule", json={"rule": DOOR_RULE})
    assert house.get_device("hallway_light").is_on is False


def test_add_rule_rejects_get(client):
    assert client.get("/add_rule").status_code == 405


# ---------- POST /simulate ----------

def test_simulate_fires_a_rule_and_returns_it(house, client):
    house.add_rule(HOT_RULE)
    response = client.post(
        "/simulate", json={"variable": "temperature_livingroom", "value": 31}
    )
    assert response.status_code == 200
    data = response.get_json()
    assert data["fired"] == [
        {"rule_id": 1, "action": "turn_on", "targets": ["AC_livingroom"]}
    ]
    assert house.get_device("AC_livingroom").is_on is True
    assert data["state"] == house.snapshot()


def test_simulate_with_no_matching_rule_fires_nothing(house, client):
    house.add_rule(HOT_RULE)
    response = client.post(
        "/simulate", json={"variable": "temperature_livingroom", "value": 20}
    )
    assert response.get_json()["fired"] == []


def test_simulate_booleans(house, client):
    house.add_rule(DOOR_RULE)
    response = client.post("/simulate", json={"variable": "door_open", "value": True})
    assert len(response.get_json()["fired"]) == 1
    assert house.get_device("hallway_light").is_on is True


def test_simulate_time_sets_the_clock(house, client):
    house.add_rule("IF time == 22:00 THEN turn_off(all_lights)")
    response = client.post("/simulate", json={"variable": "time", "value": "22:00"})
    assert len(response.get_json()["fired"]) == 1
    assert response.get_json()["state"]["time"] == "22:00"


def test_simulate_unknown_variable_returns_400(client):
    response = client.post("/simulate", json={"variable": "humidity", "value": 50})
    assert response.status_code == 400
    assert response.get_json()["type"] == "UnknownVariableError"


@pytest.mark.parametrize(
    "body",
    [
        {"variable": "temperature_livingroom", "value": "hot"},
        {"variable": "door_open", "value": "yes"},
        {"variable": "time", "value": "25:00"},
    ],
)
def test_simulate_bad_value_returns_400_and_changes_nothing(house, client, body):
    before = house.variables
    response = client.post("/simulate", json=body)
    assert response.status_code == 400
    assert response.get_json()["type"] == "ValueError"
    assert house.variables == before


@pytest.mark.parametrize(
    "body",
    [{}, {"value": 5}, {"variable": "door_open"}, {"variable": 5, "value": 1}, {"variable": "", "value": 1}],
)
def test_simulate_missing_fields_return_400(client, body):
    assert client.post("/simulate", json=body).status_code == 400


def test_simulate_rejects_get(client):
    assert client.get("/simulate").status_code == 405


# ---------- POST /tick ----------

def test_tick_without_a_body_advances_one_minute(house, client):
    response = client.post("/tick")
    assert response.status_code == 200
    assert response.get_json()["state"]["time"] == "08:01"
    assert house.time_text == "08:01"


def test_tick_with_an_empty_object_advances_one_minute(client):
    response = client.post("/tick", json={})
    assert response.get_json()["state"]["time"] == "08:01"


def test_tick_advances_the_requested_minutes(client):
    response = client.post("/tick", json={"minutes": 90})
    assert response.get_json()["state"]["time"] == "09:30"


def test_tick_returns_the_rules_that_fired(house, client):
    house.set_time(21, 50)
    house.add_rule("IF time == 22:00 THEN turn_off(all_lights)")
    response = client.post("/tick", json={"minutes": 30})
    data = response.get_json()
    assert [item["rule_id"] for item in data["fired"]] == [1]
    assert data["fired"][0]["action"] == "turn_off"
    assert data["state"]["time"] == "22:20"


@pytest.mark.parametrize("minutes", [0, -1, 1441, 1.5, "5", None])
def test_tick_bad_minutes_return_400_and_keep_the_clock(house, client, minutes):
    response = client.post("/tick", json={"minutes": minutes})
    assert response.status_code == 400
    assert response.get_json()["type"] == "ValueError"
    assert house.time_text == "08:00"


def test_tick_rejects_get(client):
    assert client.get("/tick").status_code == 405


# ---------- POST /reset ----------

def test_reset_restores_the_default_house(house, client, capsys):
    client.post("/add_rule", json={"rule": DOOR_RULE})
    data = client.post("/reset").get_json()["state"]
    assert data["rules"] == [] and data["time"] == "08:00"
