"""The section 2-7 demo modules run and print what the labs expect."""

import runpy

import pytest

from core.devices.light import Light
from core.dynamic_factory import make_device_type, time_it
from core.house import build_default_house
from core.language.interpreter import Interpreter
from core.protocols import HouseView
from core.registry import unregister_device
from core.scheduler import create_counter, every, log_activity

DEMOS = [
    "core.bytecode_demo",
    "core.memory_demo",
    "core.scheduler",
    "core.dynamic_factory",
    "core.devices.smart_plug",
]


@pytest.mark.filterwarnings("ignore:.*found in sys.modules:RuntimeWarning")
@pytest.mark.parametrize("module", DEMOS)
def test_demo_runs(module, capsys):
    try:
        runpy.run_module(module, run_name="__main__")
    finally:
        for kind in ("fan", "smart_plug"):
            try:
                unregister_device(kind)
            except KeyError:
                pass
    assert capsys.readouterr().out


def test_bytecode_demo_shows_disassembly(capsys):
    runpy.run_module("core.bytecode_demo", run_name="__main__")
    out = capsys.readouterr().out
    assert "LOAD_FAST" in out and "LOAD_DEREF" in out and "Stack size" in out


def test_destructor_runs_when_last_reference_goes(capsys):
    light = Light("tmp", "Tmp", "x")
    other = light
    del light
    assert "destroyed" not in capsys.readouterr().out
    del other
    assert "Device tmp destroyed" in capsys.readouterr().out


def test_house_satisfies_protocol_without_inheriting():
    house = build_default_house()
    assert HouseView not in type(house).__mro__
    assert Interpreter(house).house is house
    with pytest.raises(TypeError):
        HouseView()


def test_every_closure_keeps_its_own_state():
    due = every(30)
    assert [due(t) for t in (0, 15, 30, 45, 60)] == [True, False, True, False, True]
    counter = create_counter()
    assert (counter(), counter()) == (1, 2)


def test_decorators_keep_function_name(capsys):
    @log_activity
    @time_it
    def add(a, b):
        return a + b

    assert add(2, 3) == 5
    assert add.__name__ == "add"
    assert "Executed in" in capsys.readouterr().out


def test_type_builds_a_registered_device_class():
    Fan = make_device_type("Fan", "fan_test", ["speed"])
    try:
        fan = Fan("f1", "Fan", "room")
        fan.turn_on()
        assert fan.to_dict()["type"] == "Fan" and fan.is_on
    finally:
        unregister_device("fan_test")
