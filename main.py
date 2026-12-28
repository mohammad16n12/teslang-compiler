import argparse
import sys
from typing import Optional

from lexer import Lexer, LexicalError
from parser import ParseError, Parser
from semantic import SemanticAnalyzer, SemanticError
from tokens import Token


def print_tokens(tokens: list[Token]) -> None:
    headers = ("Line", "Column", "Token", "Value")
    rows = [
        (
            str(token.line),
            str(token.column),
            token.type.value,
            token.value.replace("\n", "\\n"),
        )
        for token in tokens
    ]

    widths = [
        max(len(headers[i]), *(len(row[i]) for row in rows)) if rows else len(headers[i])
        for i in range(4)
    ]

    row_format = (
        f"{{:<{widths[0]}}} | {{:<{widths[1]}}} | "
        f"{{:<{widths[2]}}} | {{:<{widths[3]}}}"
    )

    print(row_format.format(*headers))
    print("-+-".join("-" * w for w in widths))
    for row in rows:
        print(row_format.format(*row))


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Teslang compiler front-end (Lexical, Syntax, and Semantic Analysis)."
    )
    parser.add_argument(
        "--tokens",
        action="store_true",
        help="Only run Phase 1 lexical analysis and print the token table.",
    )
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    args = build_arg_parser().parse_args(argv)
    source = sys.stdin.read()

    lexer = Lexer(source)
    try:
        tokens = lexer.tokenize()
    except LexicalError as err:
        print(err, file=sys.stderr)
        return 1

    if args.tokens:
        print_tokens(tokens)
        return 0

    parser = Parser(tokens)
    program = parser.parse()

    analyzer = SemanticAnalyzer()
    semantic_errors = analyzer.analyze(program)

    all_errors: list[ParseError | SemanticError] = [*parser.errors, *semantic_errors]
    all_errors.sort(key=lambda err: (err.line, err.column))

    if all_errors:
        print("\n\n".join(str(err) for err in all_errors), file=sys.stderr)
        return 1

    print("No syntax or semantic errors found.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
