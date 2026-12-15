"""Flask app: pages, read endpoints and JSON errors (no server needed)."""

import pytest

from app import create_app
from core.errors import UnknownVariableError
from core.house import build_default_house


@pytest.fixture
def house():
    return build_default_house()


@pytest.fixture
def client(house):
    return create_app(house).test_client()


# ---------- pages and read endpoints ----------

def test_index_returns_the_html_page(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.mimetype == "text/html"
    assert b"SmartSim" in response.data


def test_state_returns_the_snapshot(house, client):
    response = client.get("/state")
    assert response.status_code == 200
    assert response.get_json() == house.snapshot()


def test_state_reflects_changes(house, client):
    house.get_device("hallway_light").turn_on()
    house.add_rule("IF door_open THEN turn_off(hallway_light)")
    data = client.get("/state").get_json()
    lights = {device["id"]: device for device in data["devices"]}
    assert lights["hallway_light"]["is_on"] is True
    assert data["rules"] == [
        {"id": 1, "text": "IF door_open THEN turn_off(hallway_light)"}
    ]


def test_state_does_not_run_rules(house, client):
    house.set_variable("door_open", True)
    house.add_rule("IF door_open THEN turn_on(hallway_light)")
    log_size = len(house.log)
    client.get("/state")
    assert house.get_device("hallway_light").is_on is False
    assert len(house.log) == log_size


def test_devices_lists_every_device(house, client):
    data = client.get("/devices").get_json()
    assert [device["id"] for device in data["devices"]] == list(house.devices)


def test_devices_includes_introspection(house, client):
    data = client.get("/devices").get_json()
    light = next(d for d in data["devices"] if d["id"] == "hallway_light")
    info = light["inspect"]
    assert info["type"] == "Light"
    assert info["id"] == id(house.get_device("hallway_light"))
    assert info["mro"] == ["Light", "Device", "ABC", "object"]
    assert "set_brightness" in info["public_attributes"]
    assert info["state"] == {"is_on": False, "brightness": 100}


# ---------- app factory ----------

def test_app_uses_the_default_house_when_none_is_given():
    data = create_app().test_client().get("/state").get_json()
    assert len(data["devices"]) == 5


# ---------- errors ----------

@pytest.mark.parametrize("error", [UnknownVariableError, ValueError])
def test_rule_and_value_errors_return_400(house, client, monkeypatch, error):
    def fail():
        raise error("something is wrong")

    monkeypatch.setattr(house, "snapshot", fail)
    response = client.get("/state")
    assert response.status_code == 400
    assert response.get_json() == {
        "error": "something is wrong",
        "type": error.__name__,
    }

