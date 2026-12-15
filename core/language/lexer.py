"""
Lexer for the SmartSim rule language — Lab 8 & 9 concept: lexical analysis.

Turns a raw rule string such as

    IF temperature_livingroom > 28 THEN turn_on(AC_livingroom)

into a flat list of Token objects that the parser consumes. The lexer is
hand-written, character by character: no regular-expression engine, no
eval(), no third-party parsing library.
"""

from dataclasses import dataclass
from enum import Enum, auto

from core.errors import SmartSimError


class TokenType(Enum):
    # Keywords
    IF = auto()
    THEN = auto()
    AND = auto()
    OR = auto()

    # Comparison operators
    GT = auto()    # >
    LT = auto()    # <
    GTE = auto()   # >=
    LTE = auto()   # <=
    EQ = auto()    # ==
    NEQ = auto()   # !=

    # Literals and names
    IDENTIFIER = auto()
    NUMBER = auto()
    TIME = auto()  # e.g. 22:00

    # Punctuation
    LPAREN = auto()
    RPAREN = auto()
    COMMA = auto()

    EOF = auto()


# Keywords are matched case-insensitively: "if", "If" and "IF" are the same.
KEYWORDS = {
    "IF": TokenType.IF,
    "THEN": TokenType.THEN,
    "AND": TokenType.AND,
    "OR": TokenType.OR,
}


# Dispatch table for punctuation and operators: text -> token type.
# Two-character operators are tried first, so ">=" wins over ">".
# This replaces a long if/elif chain (one branch per symbol); adding an
# operator is now one new line here.
SYMBOLS = {
    ">=": TokenType.GTE,
    "<=": TokenType.LTE,
    "==": TokenType.EQ,
    "!=": TokenType.NEQ,
    ">": TokenType.GT,
    "<": TokenType.LT,
    "(": TokenType.LPAREN,
    ")": TokenType.RPAREN,
    ",": TokenType.COMMA,
}

# Characters that only make sense as the start of a two-character operator.
HALF_OPERATORS = {
    "=": "Expected '==' but found a single '='",
    "!": "Expected '!=' but found a single '!'",
}


@dataclass(frozen=True)
class Token:
    type: TokenType
    value: object   # str for most tokens, float for NUMBER
    position: int   # index in the source string where the token starts

    def __repr__(self) -> str:
        return f"Token({self.type.name}, {self.value!r})"


class LexerError(SmartSimError):
    """Raised when the rule text contains something we cannot tokenize."""

    def __init__(self, message: str, position: int):
        super().__init__(f"{message} (at position {position})")
        self.position = position


class Lexer:
    def __init__(self, text: str):
        self.text = text
        self.pos = 0

    # ---------- helpers ----------

    def _peek(self, offset: int = 0) -> str:
        """Return the character at pos+offset, or '' past the end."""
        index = self.pos + offset
        return self.text[index] if index < len(self.text) else ""

    def _advance(self) -> str:
        char = self.text[self.pos]
        self.pos += 1
        return char

    # ---------- token readers ----------

    def _read_identifier_or_keyword(self) -> Token:
        start = self.pos
        while self._peek().isalnum() or self._peek() == "_":
            self._advance()
        word = self.text[start:self.pos]
        token_type = KEYWORDS.get(word.upper(), TokenType.IDENTIFIER)
        return Token(token_type, word, start)

    def _read_number_or_time(self) -> Token:
        start = self.pos
        if self._peek() == "-":
            self._advance()

        while self._peek().isdigit():
            self._advance()

        # A colon right after the digits followed by more digits is a time
        # literal such as 22:00 (only valid without a leading minus sign).
        if (
            self._peek() == ":"
            and self._peek(1).isdigit()
            and self.text[start] != "-"
        ):
            self._advance()  # the colon
            while self._peek().isdigit():
                self._advance()
            return Token(TokenType.TIME, self.text[start:self.pos], start)

        # Optional decimal part: 21.5
        if self._peek() == "." and self._peek(1).isdigit():
            self._advance()
            while self._peek().isdigit():
                self._advance()

        return Token(TokenType.NUMBER, float(self.text[start:self.pos]), start)

    def _read_symbol(self) -> Token:
        """Look the symbol up in SYMBOLS instead of testing each one with elif."""
        start = self.pos
        for size in (2, 1):
            text = self.text[start:start + size]
            token_type = SYMBOLS.get(text)
            if token_type is not None:
                self.pos += size
                return Token(token_type, text, start)
        char = self._peek()
        raise LexerError(HALF_OPERATORS.get(char, f"Unexpected character {char!r}"), start)

    # ---------- main loop ----------

    def tokenize(self) -> list:
        tokens = []

        while self.pos < len(self.text):
            char = self._peek()

            if char.isspace():
                self._advance()
                continue

            if char.isalpha() or char == "_":
                tokens.append(self._read_identifier_or_keyword())
            elif char.isdigit() or (char == "-" and self._peek(1).isdigit()):
                tokens.append(self._read_number_or_time())
            else:
                tokens.append(self._read_symbol())

        tokens.append(Token(TokenType.EOF, "", len(self.text)))
        return tokens


def tokenize(text: str) -> list:
    """Convenience wrapper: tokenize(text) == Lexer(text).tokenize()."""
    return Lexer(text).tokenize()
