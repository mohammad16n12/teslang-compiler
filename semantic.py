from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from ast_nodes import (
    ASTVisitor,
    ArrayLiteral,
    AssignExpr,
    BinaryOp,
    Block,
    CallExpr,
    DoWhileStmt,
    ErrorExpr,
    ErrorStmt,
    ExprStmt,
    FuncDecl,
    Identifier,
    IfStmt,
    IndexExpr,
    IntLiteral,
    LoopStmt,
    MStringLiteral,
    Param,
    Program,
    ReturnStmt,
    Stmt,
    StringLiteral,
    TernaryOp,
    TypeNode,
    UnaryOp,
    VarDecl,
    WhileStmt,
)
from symbol_table import (
    TYPE_ANY,
    TYPE_ARRAY,
    TYPE_BOOL,
    TYPE_ERROR,
    TYPE_INT,
    TYPE_MTEXT,
    TYPE_TEXT,
    TYPE_VOID,
    FuncSymbol,
    ParamSymbol,
    SymbolTable,
    VarSymbol,
    is_type_compatible,
    is_valid_type_name,
)


EQUALITY_ALLOWED_TYPES = (TYPE_INT, TYPE_BOOL, TYPE_TEXT, TYPE_ANY)


@dataclass
class SemanticError:
    """خطای معنایی همراه با شماره سطر، ستون و نام تابع دربرگیرنده."""

    message: str
    line: int
    column: int
    function_name: Optional[str] = None

    def __str__(self) -> str:
        prefix = f"function '{self.function_name}': " if self.function_name else ""
        return f"Error at Line {self.line}, Column {self.column}:\n{prefix}{self.message}"


class SemanticAnalyzer(ASTVisitor):
    """تحلیلگر مفهومی Teslang مبتنی بر الگوی Visitor و جدول نمادهای درختی."""

    def __init__(self) -> None:
        self.symbol_table = SymbolTable()
        self.errors: list[SemanticError] = []
        self._func_stack: list[tuple[str, str]] = []
        self._func_symbols: dict[int, FuncSymbol] = {}

    def analyze(self, program: Program) -> list[SemanticError]:
        """اجرای کامل تحلیل معنایی روی AST برنامه و برگرداندن لیست خطاها."""
        self.symbol_table = SymbolTable()
        self.errors = []
        self._func_stack = []
        self._func_symbols = {}

        self.visit(program)
        self.errors.sort(key=lambda err: (err.line, err.column))
        return self.errors

    # --- متدهای کمکی خطا و بررسی نوع ---

    def _current_func_name(self) -> Optional[str]:
        if self._func_stack:
            return self._func_stack[-1][0]
        return self.symbol_table.current_function_name

    def add_error(
        self,
        message: str,
        line: int,
        column: int,
        function_name: Optional[str] = None,
    ) -> None:
        resolved_func = function_name if function_name is not None else self._current_func_name()
        self.errors.append(SemanticError(message, line, column, resolved_func))

    def _resolve_type_node(
        self,
        type_node: TypeNode,
        *,
        allow_void: bool,
        context: str,
        function_name: Optional[str] = None,
    ) -> str:
        if type_node.name == "<error>":
            return TYPE_ERROR

        if not is_valid_type_name(type_node.name):
            self.add_error(
                f"wrong type '{type_node.name}' found. types must be one of the following "
                "'int', 'array', 'text', 'mtext', 'bool', 'void'.",
                type_node.line,
                type_node.column,
                function_name=function_name,
            )
            return TYPE_ERROR

        if not allow_void and type_node.name == TYPE_VOID:
            self.add_error(
                f"{context} cannot have type 'void'.",
                type_node.line,
                type_node.column,
                function_name=function_name,
            )
            return TYPE_ERROR

        return type_node.name

    # --- ثبت پیشینی توابع هم‌اسکوپ ---

    def _register_functions_in_scope(self, func_decls: list[FuncDecl]) -> None:
        for decl in func_decls:
            self._register_single_function(decl)

    def _register_single_function(self, decl: FuncDecl) -> None:
        param_symbols: list[ParamSymbol] = []
        for param in decl.params:
            p_type = self._resolve_type_node(
                param.param_type,
                allow_void=False,
                context=f"parameter '{param.name}'",
                function_name=decl.name,
            )
            param_symbols.append(ParamSymbol(param.name, (p_type,)))

        ret_type = self._resolve_type_node(
            decl.return_type,
            allow_void=True,
            context=f"return type of function '{decl.name}'",
            function_name=decl.name,
        )

        func_sym = FuncSymbol(
            name=decl.name,
            params=param_symbols,
            return_type=ret_type,
            line=decl.line,
            column=decl.column,
            is_builtin=False,
        )
        self._func_symbols[id(decl)] = func_sym

        if decl.name == "<anonymous>":
            return

        if not self.symbol_table.define_func(func_sym):
            existing = self.symbol_table.lookup_func_local(decl.name)
            if existing is not None and existing.is_builtin:
                self.add_error(
                    f"cannot redefine built-in function '{decl.name}'.",
                    decl.line,
                    decl.column,
                    function_name=self._current_func_name() or "",
                )
            elif existing is not None:
                self.add_error(
                    f"function '{decl.name}' is already defined in this scope "
                    f"(previously at Line {existing.line}, Column {existing.column}).",
                    decl.line,
                    decl.column,
                    function_name=self._current_func_name() or "",
                )

    def _visit_statements(self, statements: list[Stmt]) -> bool:
        """ثبت پیشینی توابع هم‌اسکوپ و پیمایش دستورات؛ خروجی نشان‌دهنده return قطعی است."""
        nested_funcs = [stmt for stmt in statements if isinstance(stmt, FuncDecl)]
        if nested_funcs:
            self._register_functions_in_scope(nested_funcs)

        definitely_returns = False
        for stmt in statements:
            if self.visit(stmt):
                definitely_returns = True
        return definitely_returns

    # --- Visitor برنامه، توابع و بلوک‌ها ---

    def visit_program(self, node: Program) -> None:
        self._register_functions_in_scope(node.functions)
        for func in node.functions:
            self.visit(func)

    def visit_func_decl(self, node: FuncDecl) -> bool:
        func_sym = self._func_symbols.get(id(node))
        if func_sym is None:
            # برای فراخوانی مستقیم visit_func_decl در تست‌های جزئی
            self._register_single_function(node)
            func_sym = self._func_symbols[id(node)]

        self.symbol_table.enter_scope("function", owner_func_name=node.name)
        self._func_stack.append((node.name, func_sym.return_type))
        try:
            for param_node, param_sym in zip(node.params, func_sym.params):
                param_type = param_sym.allowed_types[0]
                var_sym = VarSymbol(
                    name=param_node.name,
                    var_type=param_type,
                    initialized=True,
                    line=param_node.line,
                    column=param_node.column,
                    is_param=True,
                )
                if not self.symbol_table.define_var(var_sym):
                    self.add_error(
                        f"parameter '{param_node.name}' is already defined in function '{node.name}'.",
                        param_node.line,
                        param_node.column,
                    )

            # متغیرهای مستقیم بدنه در همان اسکوپ function تعریف می‌شوند
            body_returns = self._visit_statements(node.body.statements)

            if func_sym.return_type not in (TYPE_VOID, TYPE_ERROR) and not body_returns:
                self.add_error(
                    f"not all control paths return a value of type '{func_sym.return_type}'.",
                    node.line,
                    node.column,
                )
        finally:
            self._func_stack.pop()
            self.symbol_table.exit_scope()

        # تعریف تابع تودرتو باعث return تابع بیرونی نمی‌شود
        return False

    def visit_block(self, node: Block) -> bool:
        self.symbol_table.enter_scope("block")
        try:
            return self._visit_statements(node.statements)
        finally:
            self.symbol_table.exit_scope()

    def visit_type_node(self, node: TypeNode) -> str:
        return self._resolve_type_node(node, allow_void=True, context="type")

    def visit_param(self, node: Param) -> str:
        return self._resolve_type_node(
            node.param_type, allow_void=False, context=f"parameter '{node.name}'"
        )

    # --- Visitor دستورات ---

    def visit_var_decl(self, node: VarDecl) -> bool:
        var_type = self._resolve_type_node(
            node.var_type,
            allow_void=False,
            context=f"variable '{node.name}'",
        )

        # ابتدا مقدار اولیه بررسی می‌شود تا let x: int = x; خطای درست بدهد
        init_type: Optional[str] = None
        if node.initializer is not None:
            init_type = self.visit(node.initializer)

        var_sym = VarSymbol(
            name=node.name,
            var_type=var_type,
            initialized=(node.initializer is not None),
            line=node.line,
            column=node.column,
        )

        if not self.symbol_table.define_var(var_sym):
            existing = self.symbol_table.lookup_var_local(node.name)
            if existing is not None:
                self.add_error(
                    f"variable '{node.name}' is already defined in this scope "
                    f"(previously at Line {existing.line}, Column {existing.column}).",
                    node.line,
                    node.column,
                )
            return False

        if init_type is not None and not is_type_compatible(var_type, init_type):
            self.add_error(
                f"cannot initialize variable '{node.name}' of type '{var_type}' "
                f"with value of type '{init_type}'.",
                node.line,
                node.column,
            )

        return False

    def visit_expr_stmt(self, node: ExprStmt) -> bool:
        self.visit(node.expr)
        return False

    def visit_if_stmt(self, node: IfStmt) -> bool:
        cond_type = self.visit(node.condition)
        if not is_type_compatible(TYPE_BOOL, cond_type):
            self.add_error(
                f"'if' condition must be of type 'bool', but got '{cond_type}' instead.",
                node.condition.line,
                node.condition.column,
            )

        pre_state = self.symbol_table.snapshot_init_state()
        then_returns = self.visit(node.then_branch)
        then_state = self.symbol_table.snapshot_init_state()

        self.symbol_table.restore_init_state(pre_state)

        if node.else_branch is not None:
            else_returns = self.visit(node.else_branch)
            else_state = self.symbol_table.snapshot_init_state()
            self.symbol_table.merge_init_states(then_state, else_state)
            return then_returns and else_returns

        self.symbol_table.merge_init_states(then_state, pre_state)
        return False

    def visit_while_stmt(self, node: WhileStmt) -> bool:
        cond_type = self.visit(node.condition)
        if not is_type_compatible(TYPE_BOOL, cond_type):
            self.add_error(
                f"'while' condition must be of type 'bool', but got '{cond_type}' instead.",
                node.condition.line,
                node.condition.column,
            )

        pre_state = self.symbol_table.snapshot_init_state()
        self.visit(node.body)
        self.symbol_table.restore_init_state(pre_state)
        return False

    def visit_do_while_stmt(self, node: DoWhileStmt) -> bool:
        # بدنه do-while حداقل یک بار اجرا می‌شود، پس مقداردهی‌های آن برای شرط و بعد از حلقه حفظ می‌شوند
        body_returns = self.visit(node.body)
        cond_type = self.visit(node.condition)
        if not is_type_compatible(TYPE_BOOL, cond_type):
            self.add_error(
                f"'do-while' condition must be of type 'bool', but got '{cond_type}' instead.",
                node.condition.line,
                node.condition.column,
            )
        return body_returns

    def visit_loop_stmt(self, node: LoopStmt) -> bool:
        start_type = self.visit(node.start)
        if not is_type_compatible(TYPE_INT, start_type):
            self.add_error(
                f"'loop' start bound must be of type 'int', but got '{start_type}' instead.",
                node.start.line,
                node.start.column,
            )

        end_type = self.visit(node.end)
        if not is_type_compatible(TYPE_INT, end_type):
            self.add_error(
                f"'loop' end bound must be of type 'int', but got '{end_type}' instead.",
                node.end.line,
                node.end.column,
            )

        pre_state = self.symbol_table.snapshot_init_state()
        self.symbol_table.enter_scope("loop")
        try:
            if node.var_name != "<error>":
                loop_var = VarSymbol(
                    name=node.var_name,
                    var_type=TYPE_INT,
                    initialized=True,
                    line=node.var_line or node.line,
                    column=node.var_column or node.column,
                    is_loop_var=True,
                )
                self.symbol_table.define_var(loop_var)

            self._visit_statements(node.body.statements)
        finally:
            self.symbol_table.exit_scope()
            self.symbol_table.restore_init_state(pre_state)

        return False

    def visit_return_stmt(self, node: ReturnStmt) -> bool:
        if not self._func_stack:
            return True

        _, expected_ret = self._func_stack[-1]

        if node.value is None:
            if expected_ret not in (TYPE_VOID, TYPE_ERROR):
                self.add_error(
                    f"wrong return type. expected '{expected_ret}' but got 'void'.",
                    node.line,
                    node.column,
                )
            return True

        actual_ret = self.visit(node.value)
        if not is_type_compatible(expected_ret, actual_ret):
            self.add_error(
                f"wrong return type. expected '{expected_ret}' but got '{actual_ret}'.",
                node.line,
                node.column,
            )
        return True

    def visit_error_stmt(self, node: ErrorStmt) -> bool:
        return False

    # --- Visitor عبارات ---

    def visit_int_literal(self, node: IntLiteral) -> str:
        return TYPE_INT

    def visit_string_literal(self, node: StringLiteral) -> str:
        return TYPE_TEXT

    def visit_mstring_literal(self, node: MStringLiteral) -> str:
        return TYPE_MTEXT

    def visit_array_literal(self, node: ArrayLiteral) -> str:
        for elem in node.elements:
            elem_type = self.visit(elem)
            if elem_type == TYPE_VOID:
                self.add_error(
                    "array literal element cannot have type 'void'.",
                    elem.line,
                    elem.column,
                )
        return TYPE_ARRAY

    def visit_identifier(self, node: Identifier) -> str:
        var = self.symbol_table.lookup_var(node.name)
        if var is None:
            if self.symbol_table.lookup_func(node.name) is not None:
                self.add_error(
                    f"'{node.name}' is a function, not a variable.",
                    node.line,
                    node.column,
                )
            else:
                self.add_error(
                    f"variable '{node.name}' is not defined.",
                    node.line,
                    node.column,
                )
            return TYPE_ERROR

        if not var.initialized:
            self.add_error(
                f"variable '{node.name}' is used before being assigned.",
                node.line,
                node.column,
            )

        return var.var_type

    def visit_unary_op(self, node: UnaryOp) -> str:
        operand_type = self.visit(node.operand)
        if operand_type == TYPE_ERROR:
            return TYPE_ERROR

        if node.operator == "!":
            if not is_type_compatible(TYPE_BOOL, operand_type):
                self.add_error(
                    f"operator '!' requires operand of type 'bool', but got '{operand_type}' instead.",
                    node.line,
                    node.column,
                )
                return TYPE_ERROR
            return TYPE_BOOL

        if node.operator in ("+", "-"):
            if not is_type_compatible(TYPE_INT, operand_type):
                self.add_error(
                    f"unary '{node.operator}' requires operand of type 'int', but got '{operand_type}' instead.",
                    node.line,
                    node.column,
                )
                return TYPE_ERROR
            return TYPE_INT

        return TYPE_ERROR

    def visit_binary_op(self, node: BinaryOp) -> str:
        left_type = self.visit(node.left)
        right_type = self.visit(node.right)
        op = node.operator

        if op in ("+", "-", "*", "/"):
            if left_type == TYPE_ERROR or right_type == TYPE_ERROR:
                return TYPE_ERROR
            if not is_type_compatible(TYPE_INT, left_type) or not is_type_compatible(
                TYPE_INT, right_type
            ):
                self.add_error(
                    f"operator '{op}' requires operands of type 'int', got '{left_type}' and '{right_type}'.",
                    node.line,
                    node.column,
                )
                return TYPE_ERROR
            return TYPE_INT

        if op in ("<", "<=", ">", ">="):
            if left_type == TYPE_ERROR or right_type == TYPE_ERROR:
                return TYPE_ERROR
            if not is_type_compatible(TYPE_INT, left_type) or not is_type_compatible(
                TYPE_INT, right_type
            ):
                self.add_error(
                    f"operator '{op}' requires operands of type 'int', got '{left_type}' and '{right_type}'.",
                    node.line,
                    node.column,
                )
                return TYPE_ERROR
            return TYPE_BOOL

        if op in ("==", "!="):
            if left_type == TYPE_ERROR or right_type == TYPE_ERROR:
                return TYPE_ERROR
            if (
                left_type not in EQUALITY_ALLOWED_TYPES
                or right_type not in EQUALITY_ALLOWED_TYPES
                or not is_type_compatible(left_type, right_type)
            ):
                self.add_error(
                    f"operator '{op}' requires compatible operands of type 'int', 'bool', or 'text', "
                    f"got '{left_type}' and '{right_type}'.",
                    node.line,
                    node.column,
                )
                return TYPE_ERROR
            return TYPE_BOOL

        if op in ("&&", "||"):
            if left_type == TYPE_ERROR or right_type == TYPE_ERROR:
                return TYPE_ERROR
            if not is_type_compatible(TYPE_BOOL, left_type) or not is_type_compatible(
                TYPE_BOOL, right_type
            ):
                self.add_error(
                    f"operator '{op}' requires operands of type 'bool', got '{left_type}' and '{right_type}'.",
                    node.line,
                    node.column,
                )
                return TYPE_ERROR
            return TYPE_BOOL

        return TYPE_ERROR

    def visit_ternary_op(self, node: TernaryOp) -> str:
        cond_type = self.visit(node.condition)
        if not is_type_compatible(TYPE_BOOL, cond_type):
            self.add_error(
                f"ternary condition must be of type 'bool', but got '{cond_type}' instead.",
                node.condition.line,
                node.condition.column,
            )

        true_type = self.visit(node.true_expr)
        false_type = self.visit(node.false_expr)

        if true_type == TYPE_ERROR or false_type == TYPE_ERROR:
            return TYPE_ERROR

        if not is_type_compatible(true_type, false_type):
            self.add_error(
                f"ternary branches must have compatible types, got '{true_type}' and '{false_type}'.",
                node.line,
                node.column,
            )
            return TYPE_ERROR

        if true_type == TYPE_ANY and false_type != TYPE_ANY:
            return false_type
        return true_type

    def visit_index_expr(self, node: IndexExpr) -> str:
        arr_type = self.visit(node.array)
        index_type = self.visit(node.index)

        if not is_type_compatible(TYPE_INT, index_type):
            self.add_error(
                f"array index must be of type 'int', but got '{index_type}' instead.",
                node.index.line,
                node.index.column,
            )

        if arr_type == TYPE_ERROR:
            return TYPE_ERROR

        if arr_type not in (TYPE_ARRAY, TYPE_ANY):
            if isinstance(node.array, Identifier):
                self.add_error(
                    f"variable '{node.array.name}' expected to be of type 'array' "
                    f"but it is '{arr_type}' instead.",
                    node.array.line,
                    node.array.column,
                )
            else:
                self.add_error(
                    f"expression expected to be of type 'array' but it is '{arr_type}' instead.",
                    node.array.line,
                    node.array.column,
                )
            return TYPE_ERROR

        return TYPE_ANY

    def visit_call_expr(self, node: CallExpr) -> str:
        # ابتدا تمام آرگومان‌ها بررسی می‌شوند تا خطاهای درونی از قلم نیفتند
        arg_types = [self.visit(arg) for arg in node.arguments]

        func_sym = self.symbol_table.lookup_func(node.callee)
        if func_sym is None:
            if self.symbol_table.lookup_var(node.callee) is not None:
                self.add_error(
                    f"'{node.callee}' is a variable, not a function.",
                    node.line,
                    node.column,
                )
            else:
                self.add_error(
                    f"function '{node.callee}' is not defined.",
                    node.line,
                    node.column,
                )
            return TYPE_ERROR

        expected_count = len(func_sym.params)
        actual_count = len(node.arguments)
        if actual_count != expected_count:
            arg_word = "argument" if expected_count == 1 else "arguments"
            self.add_error(
                f"function '{node.callee}' expects {expected_count} {arg_word} but got {actual_count}.",
                node.line,
                node.column,
            )
            return TYPE_ERROR

        for param, arg_node, actual_type in zip(func_sym.params, node.arguments, arg_types):
            if not param.matches(actual_type):
                self.add_error(
                    f"call to '{node.callee}' expected argument '{param.name}' "
                    f"to be of type {param.format_expected_types()}, but got '{actual_type}' instead.",
                    arg_node.line,
                    arg_node.column,
                )

        return func_sym.return_type

    def visit_assign_expr(self, node: AssignExpr) -> str:
        if isinstance(node.target, Identifier):
            # ابتدا سمت راست ارزیابی می‌شود تا x = x + 1 روی متغیر تهی خطا بدهد
            rhs_type = self.visit(node.value)
            var = self.symbol_table.lookup_var(node.target.name)
            if var is None:
                self.add_error(
                    f"variable '{node.target.name}' is not defined.",
                    node.target.line,
                    node.target.column,
                )
                return TYPE_ERROR

            if not is_type_compatible(var.var_type, rhs_type):
                self.add_error(
                    f"cannot assign value of type '{rhs_type}' to variable '{var.name}' "
                    f"of type '{var.var_type}'.",
                    node.line,
                    node.column,
                )

            # حتی با وجود خطای نوع، مقداردهی ثبت می‌شود تا خطای کاذب مقداردهی‌نشده رخ ندهد
            self.symbol_table.mark_initialized(var.name)
            return var.var_type

        if isinstance(node.target, IndexExpr):
            target_type = self.visit(node.target)
            rhs_type = self.visit(node.value)
            if not is_type_compatible(target_type, rhs_type):
                self.add_error(
                    f"cannot assign value of type '{rhs_type}' to array element.",
                    node.line,
                    node.column,
                )
            return target_type

        self.visit(node.value)
        return TYPE_ERROR

    def visit_error_expr(self, node: ErrorExpr) -> str:
        return TYPE_ERROR
