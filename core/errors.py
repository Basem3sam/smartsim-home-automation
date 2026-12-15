"""
Project-wide exception hierarchy.

Every error that a user's rule can cause derives from SmartSimError, so the
Flask layer can catch ONE base class and answer with a clear 400 message
instead of a stack trace:

    try:
        house.add_rule(text)
    except SmartSimError as exc:
        return {"error": str(exc)}, 400

LexerError and ParseError (core/language/) inherit from it as well.
"""


class SmartSimError(Exception):
    """Base class for every error raised by SmartSim's rule engine."""


class UnknownVariableError(SmartSimError):
    """A rule (or the House API) referred to a variable that does not exist."""


class UnknownTargetError(SmartSimError):
    """A name is neither a device id nor a device group."""


class UnknownActionError(SmartSimError):
    """A rule called an action that is not registered."""


class ActionError(SmartSimError):
    """An action failed while running (bad value, unsupported device...)."""


class EvaluationError(SmartSimError):
    """A condition could not be evaluated (e.g. text compared to a number)."""


class ValidationError(SmartSimError):
    """A rule is syntactically fine but makes no sense for this house."""

