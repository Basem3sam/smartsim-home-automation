"""
AST node definitions for the SmartSim rule language — Lab 8 & 9 concept:
abstract syntax trees.

The parser builds a tree of these nodes from the token stream. The class
NAMES matter: the interpreter dispatches on them with
getattr(self, f"visit_{type(node).__name__}"), so every node class has a
matching visit_<ClassName> method there.

All nodes are frozen dataclasses, which gives us structural equality
(Rule(...) == Rule(...)) for free — handy for testing the parser.
"""

from dataclasses import dataclass, fields


class Node:
    """Common base class for every AST node."""


# ---------- Expressions ----------

@dataclass(frozen=True)
class Identifier(Node):
    """A name: a sensor/variable (temperature_livingroom) or a device (AC)."""
    name: str


@dataclass(frozen=True)
class NumberLiteral(Node):
    value: float


@dataclass(frozen=True)
class TimeLiteral(Node):
    """A time of day such as 22:00."""
    hour: int
    minute: int

    @property
    def minutes(self) -> int:
        """Minutes since midnight — makes times comparable with < and >."""
        return self.hour * 60 + self.minute


@dataclass(frozen=True)
class Condition(Node):
    """A comparison: left op right, where op is one of > < >= <= == !=."""
    op: str
    left: Node
    right: Node


@dataclass(frozen=True)
class BinOp(Node):
    """A logical operation: left op right, where op is "AND" or "OR"."""
    op: str
    left: Node
    right: Node


# ---------- Actions ----------

@dataclass(frozen=True)
class FunctionCall(Node):
    """A call such as turn_on(AC) or set_target_temp(thermo, 24)."""
    name: str
    args: tuple


@dataclass(frozen=True)
class Action(Node):
    """The THEN part of a rule. Wraps a FunctionCall."""
    call: FunctionCall


# ---------- Root ----------

@dataclass(frozen=True)
class Rule(Node):
    """A complete rule: IF <condition> THEN <action>."""
    condition: Node
    action: Action


# ---------- turning a tree back into something readable (for the UI) ----------

def _number(value) -> str:
    return f"{value:g}"


def _operand(child, parent_op: str) -> str:
    """AND binds tighter than OR, so only an OR inside an AND needs brackets."""
    text = to_source(child)
    if parent_op == "AND" and getattr(child, "op", None) == "OR":
        return f"({text})"
    return text


# A dispatch table: node class name -> function that writes that node as text.
# Adding a node type means adding one entry, not another elif.
SOURCE_WRITERS = {
    "Identifier": lambda node: node.name,
    "NumberLiteral": lambda node: _number(node.value),
    "TimeLiteral": lambda node: f"{node.hour:02d}:{node.minute:02d}",
    "Condition": lambda node: f"{to_source(node.left)} {node.op} {to_source(node.right)}",
    "BinOp": lambda node: f"{_operand(node.left, node.op)} {node.op} {_operand(node.right, node.op)}",
    "FunctionCall": lambda node: f"{node.name}({', '.join(to_source(a) for a in node.args)})",
    "Action": lambda node: to_source(node.call),
    "Rule": lambda node: f"IF {to_source(node.condition)} THEN {to_source(node.action)}",
}


def to_source(node) -> str:
    """The rule-language text for a node: Condition(">", ...) -> 'temp > 26'."""
    return SOURCE_WRITERS[type(node).__name__](node)


def to_tree(node):
    """A node as nested dicts, so the UI can draw the tree."""
    if isinstance(node, tuple):
        return [to_tree(item) for item in node]
    if not isinstance(node, Node):
        return node
    tree = {"node": type(node).__name__}
    for field in fields(node):
        tree[field.name] = to_tree(getattr(node, field.name))
    return tree
