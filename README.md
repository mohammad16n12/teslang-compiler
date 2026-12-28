# Teslang Compiler

A Python compiler for the **Teslang** programming language (targeting TSVM), built incrementally for the Compiler Design course.

## Status

- [x] **Phase 1 — Lexical Analyzer** (`Completed`)
- [x] **Phase 2 — Syntax & Semantic Analyzer** (`Completed`, tag: `v2-semantic`)
- [ ] **Phase 3 — Code Generation (TSVM)** (`Upcoming`)

## Features

### Phase 1: Lexical Analyzer
- Hand-written lexer in pure Python (`lexer.py`, `tokens.py`).
- 1-based line and column tracking.
- Maximal munch for 2-character operators.
- Support for nested multi-line comments (`/* ... */`).
- Proper `EOF` handling, single-line strings (`text`), and multi-line strings (`mtext`).

### Phase 2: Syntax & Semantic Analyzer
- Recursive descent parser with precedence climbing (`parser.py`, `ast_nodes.py`).
- Panic-mode error recovery (`ErrorStmt` / `ErrorExpr`) to report multiple errors in a single pass.
- Support for array element assignment (`A[i] = expr`), `length(...)` calls (`LEN` token), arrow functions (`=> return ...;`), nested functions, and independent blocks.
- Tree/stack-based `SymbolTable` (`symbol_table.py`) managing `global`, `function`, `block`, and `loop` scopes, plus 5 built-in functions (`scan`, `print`, `list`, `length`, `exit`).
- `SemanticAnalyzer` (`semantic.py`) built with the `ASTVisitor` pattern covering argument mismatches, invalid/missing returns, undefined and uninitialized variables, invalid/fake types without cascading errors, redeclarations, `void` restrictions, array indexing checks, and operator type rules.

## Project Structure

```text
.
├── main.py             # CLI entry point (Lexer -> Parser -> SemanticAnalyzer)
├── tokens.py           # TokenType enum and Token definition
├── lexer.py            # Lexical analyzer (Phase 1)
├── ast_nodes.py        # AST node classes and ASTVisitor base
├── parser.py           # Recursive descent + precedence climbing parser
├── symbol_table.py     # Scope tree, symbols, and type compatibility helpers
├── semantic.py         # Semantic analyzer (Phase 2)
├── sample.tes          # Valid sample Teslang program
├── sample_phase2.tes   # Sample program with Phase 2 semantic errors
├── test_lexer.py       # Unit tests for Phase 1 (7 tests)
├── test_parser.py      # Unit tests for Parser (5 tests)
└── test_semantic.py    # Unit tests for Semantic Analyzer & CLI (7 tests)
```

## Usage

Requires **Python 3** (no external dependencies).

```bash
# Phase 2: Valid program (exit code 0)
python3 main.py < sample.tes

# Phase 2: Program with semantic errors (exit code 1, errors on stderr)
python3 main.py < sample_phase2.tes

# Phase 1: Lexical analysis only
python3 main.py --tokens < sample.tes
```

## Running Tests

```bash
python3 -m unittest discover -v
```
