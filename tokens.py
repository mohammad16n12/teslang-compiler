from dataclasses import dataclass
from enum import Enum


class TokenType(Enum):
    # Keywords (کلمات کلیدی ساختار و کنترل جریان)
    DEF = "DEF"
    AS = "AS"
    LET = "LET"
    IF = "IF"
    ELSE = "ELSE"
    WHILE = "WHILE"
    DO = "DO"
    LOOP = "LOOP"
    FROM = "FROM"
    TO = "TO"
    RETURN = "RETURN"
    LEN = "LEN"

    # Data Types (انواع داده)
    INT = "INT"
    ARRAY = "ARRAY"
    TEXT = "TEXT"
    MTEXT = "MTEXT"
    BOOL = "BOOL"
    VOID = "VOID"

    # Literals & Identifiers (شناسه‌ها و مقادیر ثابت)
    ID = "ID"
    NUMBER = "NUMBER"
    STRING = "STRING"
    MSTRING = "MSTRING"

    # Two-character Operators (عملگرهای دوکاراکتری)
    ARROW = "ARROW"            # ->
    FAT_ARROW = "FAT_ARROW"    # =>
    EQ_EQ = "EQ_EQ"            # ==
    NOT_EQ = "NOT_EQ"          # !=
    GREATER_EQ = "GREATER_EQ"  # >=
    LESS_EQ = "LESS_EQ"        # <=
    OR = "OR"                  # ||
    AND = "AND"                # &&

    # Single-character Operators (عملگرهای تک‌کاراکتری)
    PLUS = "PLUS"                  # +
    MINUS = "MINUS"                # -
    MULT = "MULT"                  # *
    DIV = "DIV"                    # /
    EQ = "EQ"                      # =
    LESS_THAN = "LESS_THAN"        # <
    GREATER_THAN = "GREATER_THAN"  # >
    NOT = "NOT"                    # !
    QUESTION = "QUESTION"          # ?
    COLON = "COLON"                # :

    # Delimiters (جداکننده‌ها)
    SEMI_COLON = "SEMI_COLON"  # ;
    COMMA = "COMMA"            # ,
    LPAREN = "LPAREN"          # (
    RPAREN = "RPAREN"          # )
    LCURLYEBR = "LCURLYEBR"    # {
    RCURLYEBR = "RCURLYEBR"    # }
    LSQUAREBR = "LSQUAREBR"    # [
    RSQUAREBR = "RSQUAREBR"    # ]

    # End of File
    EOF = "EOF"


# نگاشت کلمات کلیدی به نوع توکن
KEYWORDS: dict[str, TokenType] = {
    "def": TokenType.DEF,
    "as": TokenType.AS,
    "let": TokenType.LET,
    "if": TokenType.IF,
    "else": TokenType.ELSE,
    "while": TokenType.WHILE,
    "do": TokenType.DO,
    "loop": TokenType.LOOP,
    "from": TokenType.FROM,
    "to": TokenType.TO,
    "return": TokenType.RETURN,
    "length": TokenType.LEN,
    "int": TokenType.INT,
    "array": TokenType.ARRAY,
    "text": TokenType.TEXT,
    "mtext": TokenType.MTEXT,
    "bool": TokenType.BOOL,
    "void": TokenType.VOID,
}

# نگاشت عملگرهای دوکاراکتری
TWO_CHAR_TOKENS: dict[str, TokenType] = {
    "->": TokenType.ARROW,
    "=>": TokenType.FAT_ARROW,
    "==": TokenType.EQ_EQ,
    "!=": TokenType.NOT_EQ,
    ">=": TokenType.GREATER_EQ,
    "<=": TokenType.LESS_EQ,
    "||": TokenType.OR,
    "&&": TokenType.AND,
}

# نگاشت عملگرها و جداکننده‌های تک‌کاراکتری
ONE_CHAR_TOKENS: dict[str, TokenType] = {
    "+": TokenType.PLUS,
    "-": TokenType.MINUS,
    "*": TokenType.MULT,
    "/": TokenType.DIV,
    "=": TokenType.EQ,
    "<": TokenType.LESS_THAN,
    ">": TokenType.GREATER_THAN,
    "!": TokenType.NOT,
    "?": TokenType.QUESTION,
    ":": TokenType.COLON,
    ";": TokenType.SEMI_COLON,
    ",": TokenType.COMMA,
    "(": TokenType.LPAREN,
    ")": TokenType.RPAREN,
    "{": TokenType.LCURLYEBR,
    "}": TokenType.RCURLYEBR,
    "[": TokenType.LSQUAREBR,
    "]": TokenType.RSQUAREBR,
}


@dataclass
class Token:
    type: TokenType
    value: str
    line: int
    column: int
