import pytest

from core.language.lexer import Lexer, LexerError, Token, TokenType, tokenize


def types(text):
    """Token types of `text`, without the trailing EOF."""
    return [t.type for t in tokenize(text)[:-1]]


# ---------- Basic structure ----------

def test_empty_string_gives_only_eof():
    tokens = tokenize("")
    assert [t.type for t in tokens] == [TokenType.EOF]


def test_whitespace_only_gives_only_eof():
    assert [t.type for t in tokenize("   \t\n ")] == [TokenType.EOF]


def test_always_ends_with_eof():
    assert tokenize("IF")[-1].type is TokenType.EOF


# ---------- Full rules ----------

def test_full_rule_token_types():
    assert types("IF temp > 28 THEN turn_on(AC)") == [
        TokenType.IF,
        TokenType.IDENTIFIER,
        TokenType.GT,
        TokenType.NUMBER,
        TokenType.THEN,
        TokenType.IDENTIFIER,
        TokenType.LPAREN,
        TokenType.IDENTIFIER,
        TokenType.RPAREN,
    ]


def test_full_rule_token_values():
    tokens = tokenize("IF temperature_livingroom > 28 THEN turn_on(AC_livingroom)")
    assert tokens[1].value == "temperature_livingroom"
    assert tokens[3].value == 28
    assert tokens[5].value == "turn_on"
    assert tokens[7].value == "AC_livingroom"


def test_rule_with_and_or():
    assert types("IF motion_detected AND door_open OR night THEN turn_on(light)") == [
        TokenType.IF,
        TokenType.IDENTIFIER,
        TokenType.AND,
        TokenType.IDENTIFIER,
        TokenType.OR,
        TokenType.IDENTIFIER,
        TokenType.THEN,
        TokenType.IDENTIFIER,
        TokenType.LPAREN,
        TokenType.IDENTIFIER,
        TokenType.RPAREN,
    ]


# ---------- Keywords ----------

@pytest.mark.parametrize("word, expected", [
    ("IF", TokenType.IF),
    ("THEN", TokenType.THEN),
    ("AND", TokenType.AND),
    ("OR", TokenType.OR),
])
def test_keywords(word, expected):
    assert tokenize(word)[0].type is expected


@pytest.mark.parametrize("word", ["if", "If", "iF"])
def test_keywords_are_case_insensitive(word):
    assert tokenize(word)[0].type is TokenType.IF


def test_keyword_prefix_is_still_identifier():
    # "iffy" and "order" start with keywords but are plain identifiers
    assert tokenize("iffy")[0].type is TokenType.IDENTIFIER
    assert tokenize("order")[0].type is TokenType.IDENTIFIER


# ---------- Identifiers ----------

def test_identifier_with_underscores_and_digits():
    token = tokenize("AC_livingroom2")[0]
    assert token.type is TokenType.IDENTIFIER
    assert token.value == "AC_livingroom2"


def test_identifier_starting_with_underscore():
    assert tokenize("_hidden")[0].type is TokenType.IDENTIFIER


# ---------- Numbers ----------

def test_integer():
    token = tokenize("28")[0]
    assert token.type is TokenType.NUMBER
    assert token.value == 28


def test_decimal():
    token = tokenize("21.5")[0]
    assert token.type is TokenType.NUMBER
    assert token.value == 21.5


def test_negative_number():
    token = tokenize("-5")[0]
    assert token.type is TokenType.NUMBER
    assert token.value == -5


def test_negative_decimal():
    assert tokenize("-0.5")[0].value == -0.5


# ---------- Time literals ----------

def test_time_literal_is_single_token():
    tokens = tokenize("22:00")
    assert [t.type for t in tokens] == [TokenType.TIME, TokenType.EOF]
    assert tokens[0].value == "22:00"


def test_time_rule():
    assert types("IF time == 22:00 THEN turn_off(all_lights)") == [
        TokenType.IF,
        TokenType.IDENTIFIER,
        TokenType.EQ,
        TokenType.TIME,
        TokenType.THEN,
        TokenType.IDENTIFIER,
        TokenType.LPAREN,
        TokenType.IDENTIFIER,
        TokenType.RPAREN,
    ]


def test_single_digit_hour_time():
    assert tokenize("7:30")[0].type is TokenType.TIME


# ---------- Operators ----------

@pytest.mark.parametrize("text, expected", [
    (">", TokenType.GT),
    ("<", TokenType.LT),
    (">=", TokenType.GTE),
    ("<=", TokenType.LTE),
    ("==", TokenType.EQ),
    ("!=", TokenType.NEQ),
])
def test_operators(text, expected):
    tokens = tokenize(text)
    assert tokens[0].type is expected
    assert tokens[0].value == text
    assert tokens[1].type is TokenType.EOF


def test_operators_without_spaces():
    assert types("a>=5") == [TokenType.IDENTIFIER, TokenType.GTE, TokenType.NUMBER]


# ---------- Positions ----------

def test_token_positions():
    tokens = tokenize("IF temp > 28")
    assert [t.position for t in tokens[:-1]] == [0, 3, 8, 10]


def test_token_repr_is_readable():
    assert repr(Token(TokenType.IF, "IF", 0)) == "Token(IF, 'IF')"


# ---------- Errors ----------

def test_unexpected_character_raises():
    with pytest.raises(LexerError) as exc:
        tokenize("IF temp > 28 @ THEN")
    assert exc.value.position == 13


def test_single_equals_raises():
    with pytest.raises(LexerError):
        tokenize("temp = 28")


def test_single_bang_raises():
    with pytest.raises(LexerError):
        tokenize("temp ! 28")


def test_comma_token():
    tokens = tokenize(",")
    assert tokens[0].type is TokenType.COMMA
    assert tokens[0].value == ","
    assert tokens[1].type is TokenType.EOF


def test_function_call_with_two_arguments():
    assert types("set_target_temp(thermo, 24)") == [
        TokenType.IDENTIFIER,
        TokenType.LPAREN,
        TokenType.IDENTIFIER,
        TokenType.COMMA,
        TokenType.NUMBER,
        TokenType.RPAREN,
    ]


def test_lexer_class_and_helper_agree():
    text = "IF a > 1 THEN turn_on(b)"
    assert Lexer(text).tokenize() == tokenize(text)


# ---------- the SYMBOLS dispatch table ----------

from core.language.lexer import SYMBOLS  # noqa: E402


@pytest.mark.parametrize("text, token_type", sorted(SYMBOLS.items(), key=lambda item: item[0]))
def test_every_symbol_in_the_table_is_recognised(text, token_type):
    tokens = tokenize(f"a {text} b")
    assert tokens[1].type is token_type and tokens[1].value == text
