import pytest

from core.errors import (
    ActionError,
    SmartSimError,
    UnknownActionError,
    UnknownTargetError,
    UnknownVariableError,
    ValidationError,
)
from core.language.lexer import LexerError, tokenize
from core.language.parser import ParseError, parse


@pytest.mark.parametrize(
    "error_class",
    [
        UnknownVariableError,
        UnknownTargetError,
        UnknownActionError,
        ActionError,
        ValidationError,
        LexerError,
        ParseError,
    ],
)
def test_every_error_derives_from_smartsim_error(error_class):
    assert issubclass(error_class, SmartSimError)


def test_lexer_error_is_caught_as_smartsim_error():
    with pytest.raises(SmartSimError):
        tokenize("IF @ THEN turn_on(x)")


def test_parse_error_is_caught_as_smartsim_error():
    with pytest.raises(SmartSimError):
        parse("IF temp > 28")


def test_position_attribute_survives_the_new_base_class():
    with pytest.raises(ParseError) as info:
        parse("IF temp > 28")
    assert isinstance(info.value.position, int)
