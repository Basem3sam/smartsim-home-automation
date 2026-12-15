"""
SmartSim web app - the Flask layer over the House and the SimulationEngine.

Run with:  python app.py     then open http://127.0.0.1:5000

This file only translates between HTTP and the core. All behaviour lives in
core/.
"""

from flask import Flask, jsonify, render_template, request

from core.devices.inspector import inspect_device
from core.errors import SmartSimError
from core.house import build_default_house
from core.language.explain import check_rules, explain_tree
from core.language.interpreter import TracingInterpreter
from core.language.parser import parse_command
from core.simulation_engine import SimulationEngine


def create_app(house=None) -> Flask:
    """App factory: each call gets its own house (tests can pass one in)."""
    app = Flask(__name__)
    house = house or build_default_house()
    state = {"house": house, "engine": SimulationEngine(house)}

    def response(fired=None, explain=None):
        """The new house state, the rules that fired, and what ran (for the console)."""
        body = {"state": state["house"].snapshot()}
        if fired is not None:
            body["fired"] = [
                {"rule_id": r.rule_id, "action": r.action, "targets": list(r.targets)}
                for r in fired
            ]
        if explain is not None:
            body["explain"] = explain
        return jsonify(body)

    def text_field(name: str) -> str:
        text = body().get(name)
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f'"{name}" must be a non-empty string')
        return text

    def body() -> dict:
        """The JSON request body, or {} if there is none."""
        data = request.get_json(silent=True)
        return data if isinstance(data, dict) else {}

    @app.errorhandler(SmartSimError)
    @app.errorhandler(ValueError)
    def bad_request(exc):
        return jsonify({"error": str(exc), "type": type(exc).__name__}), 400

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/state")
    def get_state():
        return jsonify(state["house"].snapshot())

    @app.get("/devices")
    def get_devices():
        devices = [
            {**device.to_dict(), "inspect": inspect_device(device)}
            for device in state["house"].devices.values()
        ]
        return jsonify({"devices": devices})

    @app.post("/add_rule")
    def add_rule():
        text = text_field("rule")
        rule = state["house"].add_rule(text)
        explain = {"kind": "rule", "id": rule.rule_id, **explain_tree(text, rule.tree)}
        return jsonify({
            "rule": rule.to_dict(),
            "state": state["house"].snapshot(),
            "explain": explain,
        }), 201

    @app.delete("/rules/<int:rule_id>")
    def remove_rule(rule_id):
        state["house"].remove_rule(rule_id)
        return response()

    @app.post("/run")
    def run():
        """Run one action now, e.g. {"command": "turn_on(hallway_light)"}."""
        text = text_field("command")
        interpreter = TracingInterpreter(state["house"])
        result = state["house"].run_command(text, interpreter)
        explain = {
            "kind": "command",
            **explain_tree(text, parse_command(text)),
            "trace": interpreter.trace,
            "targets": list(result.targets),
        }
        return response(explain=explain)

    @app.post("/simulate")
    def simulate():
        data = body()
        if "variable" not in data or "value" not in data:
            raise ValueError('"variable" and "value" are required')
        house, name = state["house"], data["variable"]

        def read():  # time is stored as minutes; show it as HH:MM
            return house.time_text if name == "time" else house.get_variable(name)

        before = read()
        fired = state["engine"].simulate(name, data["value"])
        explain = {
            "kind": "simulate",
            "variable": name,
            "before": before,
            "after": read(),
            "checks": check_rules(house),
        }
        return response(fired, explain)

    @app.post("/tick")
    def tick():
        data = body()
        house = state["house"]
        start = house.time_text
        fired = state["engine"].tick(data.get("minutes", 1))
        explain = {
            "kind": "tick",
            "minutes": data.get("minutes", 1),
            "before": start,
            "after": house.time_text,
            "checks": check_rules(house),
        }
        return response(fired, explain)

    @app.post("/reset")
    def reset():
        # The old house loses its last reference here, so every old
        # device's __del__ runs (Lab 4).
        old_ids = list(state["house"].devices)  # names only, no references kept
        state["house"] = build_default_house()
        state["engine"] = SimulationEngine(state["house"])
        return response(explain={"kind": "reset", "destroyed": old_ids})

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
