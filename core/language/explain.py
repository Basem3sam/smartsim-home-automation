"""
Explanations for the UI's interpreter console: what the lexer, the parser
and the interpreter did for one button press.
"""

from core.errors import SmartSimError
from core.language.ast_nodes import to_source, to_tree
from core.language.interpreter import TracingInterpreter
from core.language.lexer import tokenize


def token_list(text: str) -> list:
    """The lexer's output: [{"type": "IDENTIFIER", "value": "turn_on"}, ...]."""
    return [{"type": token.type.name, "value": token.value} for token in tokenize(text)]


def explain_tree(text: str, tree) -> dict:
    """Tokens and AST for a piece of source text."""
    return {"source": to_source(tree), "tokens": token_list(text), "tree": to_tree(tree)}


def check_rules(house) -> list:
    """Evaluate every rule's condition now, recording each visit.

    Only evaluates (reads variables); it never runs an action.
    """
    checks = []
    for rule in house.rules.values():
        interpreter = TracingInterpreter(house)
        check = {"id": rule.rule_id, "source": to_source(rule.tree)}
        try:
            check["value"] = interpreter.evaluate(rule.tree.condition)
        except SmartSimError as exc:
            check["error"] = str(exc)
        check["trace"] = interpreter.trace
        checks.append(check)
    return checks
