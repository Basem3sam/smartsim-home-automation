"""
Interpreter for the SmartSim rule language - Lab 8 & 9 concept: walking an
abstract syntax tree with the Visitor pattern.

NodeVisitor picks a method from the node's class NAME at runtime:

    getattr(self, f"visit_{type(node).__name__}")

so BinOp is handled by visit_BinOp, Condition by visit_Condition, and so on -
no long if/elif chain and no eval().

The Interpreter keeps no state between calls. It only needs a "house" object
with get_variable(name) and resolve_targets(name) (duck typing), which makes
it easy to test against mocks. Remembering which rules already fired is the
House's job.
"""

import inspect
import operator
from dataclasses import dataclass

from core.errors import ActionError, EvaluationError, ValidationError
from core.language.ast_nodes import to_source
from core.protocols import HouseView
from core.registry import get_action

# Comparison symbols mapped to plain functions (first-class functions, Lab 5).
COMPARISONS = {
    ">": operator.gt,
    "<": operator.lt,
    ">=": operator.ge,
    "<=": operator.le,
    "==": operator.eq,
    "!=": operator.ne,
}


class NodeVisitor:
    """Base class: dispatches visit(node) to visit_<ClassName>(node)."""

    def visit(self, node):
        method = getattr(self, f"visit_{type(node).__name__}", self.generic_visit)
        return method(node)

    def generic_visit(self, node):
        raise NotImplementedError(
            f"{type(self).__name__} has no visit_{type(node).__name__} method"
        )


@dataclass(frozen=True)
class ExecutionResult:
    """What happened when a rule (or its action) was executed."""
    fired: bool
    action: str = None
    targets: tuple = ()
    rule_id: int = None


# ---------- helpers shared with the Validator ----------

def split_call(call):
    """turn_on(AC) -> ("AC", ()).  The first argument is always the target."""
    if not call.args:
        raise ValidationError(
            f"{call.name}() needs a target, e.g. {call.name}(hallway_light)"
        )
    target, *values = call.args
    name = getattr(target, "name", None)  # only Identifier nodes have a name
    if name is None:
        raise ValidationError(
            f"The first argument of {call.name}() must be a device or group name"
        )
    return name, tuple(values)


def check_arguments(name, action, values) -> None:
    """Check the number of values against the action's signature (introspection)."""
    signature = inspect.signature(action)
    try:
        signature.bind(None, *values)  # None stands for the devices list
    except TypeError:
        expected = len(signature.parameters) - 1
        raise ValidationError(
            f"{name}() takes {expected} value(s) after the target, "
            f"got {len(values)}"
        ) from None


class Interpreter(NodeVisitor):
    def __init__(self, house: HouseView):
        self.house = house

    # ---------- public API ----------

    def evaluate(self, condition) -> bool:
        """Is the condition true right now?"""
        return bool(self.visit(condition))

    def execute(self, action) -> ExecutionResult:
        """Run the THEN part of a rule."""
        return self.visit(action)

    # ---------- visitors ----------

    def visit_Rule(self, node):
        if not self.evaluate(node.condition):
            return ExecutionResult(fired=False)
        return self.execute(node.action)

    def visit_BinOp(self, node):
        # Python's own and/or give us short-circuit evaluation.
        if node.op == "AND":
            return self.evaluate(node.left) and self.evaluate(node.right)
        if node.op == "OR":
            return self.evaluate(node.left) or self.evaluate(node.right)
        raise EvaluationError(f"Unknown logical operator {node.op!r}")

    def visit_Condition(self, node):
        compare = COMPARISONS.get(node.op)
        if compare is None:
            raise EvaluationError(f"Unknown comparison operator {node.op!r}")
        left = self.visit(node.left)
        right = self.visit(node.right)
        try:
            return compare(left, right)
        except TypeError:
            raise EvaluationError(
                f"Cannot compare {left!r} {node.op} {right!r}"
            ) from None

    def visit_Identifier(self, node):
        return self.house.get_variable(node.name)

    def visit_NumberLiteral(self, node):
        return node.value

    def visit_TimeLiteral(self, node):
        return node.minutes

    def visit_Action(self, node):
        return self.visit(node.call)

    def visit_FunctionCall(self, node):
        action = get_action(node.name)
        target, value_nodes = split_call(node)
        devices = self.house.resolve_targets(target)
        values = [self.visit(value) for value in value_nodes]
        check_arguments(node.name, action, values)
        try:
            action(devices, *values)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ActionError(f"{node.name}: {exc}") from exc
        return ExecutionResult(
            fired=True,
            action=node.name,
            targets=tuple(device.device_id for device in devices),
        )


class TracingInterpreter(Interpreter):
    """An Interpreter that writes down every visit it makes (Lab 6: a subclass
    overrides visit() and still calls the parent's with super()).

    The UI shows `trace` so you can see the tree being walked step by step.
    """

    def __init__(self, house: HouseView):
        super().__init__(house)
        self.trace = []
        self._depth = 0

    def visit(self, node):
        step = {
            "depth": self._depth,
            "method": f"visit_{type(node).__name__}",
            "source": to_source(node),
        }
        self.trace.append(step)
        self._depth += 1
        try:
            result = super().visit(node)
        finally:
            self._depth -= 1
        plain = isinstance(result, (bool, int, float, str))
        step["result"] = result if plain else repr(result)
        return result
