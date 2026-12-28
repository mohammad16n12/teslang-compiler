from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Optional


class ASTVisitor(ABC):
    """کلاس پایه الگوی Visitor برای پیمایش و تحلیل درخت نحو انتزاعی (AST)."""

    def visit(self, node: ASTNode) -> Any:
        return node.accept(self)

    def generic_visit(self, node: ASTNode) -> Any:
        raise NotImplementedError(
            f"{type(self).__name__} does not implement visitor method for {type(node).__name__}"
        )

    def visit_program(self, node: Program) -> Any:
        return self.generic_visit(node)

    def visit_type_node(self, node: TypeNode) -> Any:
        return self.generic_visit(node)

    def visit_param(self, node: Param) -> Any:
        return self.generic_visit(node)

    def visit_func_decl(self, node: FuncDecl) -> Any:
        return self.generic_visit(node)

    def visit_block(self, node: Block) -> Any:
        return self.generic_visit(node)

    def visit_var_decl(self, node: VarDecl) -> Any:
        return self.generic_visit(node)

    def visit_expr_stmt(self, node: ExprStmt) -> Any:
        return self.generic_visit(node)

    def visit_if_stmt(self, node: IfStmt) -> Any:
        return self.generic_visit(node)

    def visit_while_stmt(self, node: WhileStmt) -> Any:
        return self.generic_visit(node)

    def visit_do_while_stmt(self, node: DoWhileStmt) -> Any:
        return self.generic_visit(node)

    def visit_loop_stmt(self, node: LoopStmt) -> Any:
        return self.generic_visit(node)

    def visit_return_stmt(self, node: ReturnStmt) -> Any:
        return self.generic_visit(node)

    def visit_error_stmt(self, node: ErrorStmt) -> Any:
        return self.generic_visit(node)

    def visit_int_literal(self, node: IntLiteral) -> Any:
        return self.generic_visit(node)

    def visit_string_literal(self, node: StringLiteral) -> Any:
        return self.generic_visit(node)

    def visit_mstring_literal(self, node: MStringLiteral) -> Any:
        return self.generic_visit(node)

    def visit_array_literal(self, node: ArrayLiteral) -> Any:
        return self.generic_visit(node)

    def visit_identifier(self, node: Identifier) -> Any:
        return self.generic_visit(node)

    def visit_unary_op(self, node: UnaryOp) -> Any:
        return self.generic_visit(node)

    def visit_binary_op(self, node: BinaryOp) -> Any:
        return self.generic_visit(node)

    def visit_ternary_op(self, node: TernaryOp) -> Any:
        return self.generic_visit(node)

    def visit_index_expr(self, node: IndexExpr) -> Any:
        return self.generic_visit(node)

    def visit_call_expr(self, node: CallExpr) -> Any:
        return self.generic_visit(node)

    def visit_assign_expr(self, node: AssignExpr) -> Any:
        return self.generic_visit(node)

    def visit_error_expr(self, node: ErrorExpr) -> Any:
        return self.generic_visit(node)


@dataclass
class ASTNode(ABC):
    """گره پایه AST همراه با مختصات دقیق سطر و ستون در کد منبع."""

    line: int
    column: int

    @abstractmethod
    def accept(self, visitor: ASTVisitor) -> Any:
        """پذیرش Visitor مطابق الگوی طراحی Visitor."""


@dataclass
class Stmt(ASTNode, ABC):
    """گره پایه تمام دستورات (Statements)."""


@dataclass
class Expr(ASTNode, ABC):
    """گره پایه تمام عبارات (Expressions)."""


# --- ساختار برنامه، نوع‌ها و تعریف توابع ---


@dataclass
class TypeNode(ASTNode):
    """گره نوع داده (شامل ۶ نوع مجاز یا نوع نامعتبر جهت کشف در تحلیل معنایی)."""

    name: str

    def accept(self, visitor: ASTVisitor) -> Any:
        return visitor.visit_type_node(self)


@dataclass
class Param(ASTNode):
    """یک پارامتر در لیست ورودی‌های تابع (iden as type)."""

    name: str
    param_type: TypeNode

    def accept(self, visitor: ASTVisitor) -> Any:
        return visitor.visit_param(self)


@dataclass
class Program(ASTNode):
    """ریشه AST شامل تمام توابع سطح بالای برنامه."""

    functions: list[FuncDecl]

    def accept(self, visitor: ASTVisitor) -> Any:
        return visitor.visit_program(self)


@dataclass
class Block(Stmt):
    """بلوک دستورات درون { ... } که محدوده (Scope) جدید ایجاد می‌کند."""

    statements: list[Stmt]

    def accept(self, visitor: ASTVisitor) -> Any:
        return visitor.visit_block(self)


@dataclass
class FuncDecl(Stmt):
    """تعریف تابع (چه در سطح برنامه و چه به‌صورت تودرتو، بدنه‌دار یا تک‌خطی با =>)."""

    name: str
    params: list[Param]
    return_type: TypeNode
    body: Block
    is_arrow: bool = False

    def accept(self, visitor: ASTVisitor) -> Any:
        return visitor.visit_func_decl(self)


# --- دستورات (Statements) ---


@dataclass
class VarDecl(Stmt):
    """تعریف متغیر محلی با یا بدون مقدار اولیه (let id : type [= expr];)."""

    name: str
    var_type: TypeNode
    initializer: Optional[Expr] = None

    def accept(self, visitor: ASTVisitor) -> Any:
        return visitor.visit_var_decl(self)


@dataclass
class ExprStmt(Stmt):
    """دستور عبارتی (expr ;)."""

    expr: Expr

    def accept(self, visitor: ASTVisitor) -> Any:
        return visitor.visit_expr_stmt(self)


@dataclass
class IfStmt(Stmt):
    """دستور شرطی if / if-else."""

    condition: Expr
    then_branch: Block
    else_branch: Optional[Block] = None

    def accept(self, visitor: ASTVisitor) -> Any:
        return visitor.visit_if_stmt(self)


@dataclass
class WhileStmt(Stmt):
    """حلقه while (expr) { body }."""

    condition: Expr
    body: Block

    def accept(self, visitor: ASTVisitor) -> Any:
        return visitor.visit_while_stmt(self)


@dataclass
class DoWhileStmt(Stmt):
    """حلقه do { body } while (expr);."""

    body: Block
    condition: Expr

    def accept(self, visitor: ASTVisitor) -> Any:
        return visitor.visit_do_while_stmt(self)


@dataclass
class LoopStmt(Stmt):
    """حلقه loop (iden from expr to expr) { body }."""

    var_name: str
    start: Expr
    end: Expr
    body: Block
    var_line: int = 0
    var_column: int = 0

    def accept(self, visitor: ASTVisitor) -> Any:
        return visitor.visit_loop_stmt(self)


@dataclass
class ReturnStmt(Stmt):
    """دستور بازگشت (return [expr];)."""

    value: Optional[Expr] = None

    def accept(self, visitor: ASTVisitor) -> Any:
        return visitor.visit_return_stmt(self)


@dataclass
class ErrorStmt(Stmt):
    """گره جایگزین برای بازیابی خطای نحوی در سطح دستور."""

    def accept(self, visitor: ASTVisitor) -> Any:
        return visitor.visit_error_stmt(self)


# --- عبارات (Expressions) ---


@dataclass
class IntLiteral(Expr):
    """ثابت عدد صحیح."""

    value: int

    def accept(self, visitor: ASTVisitor) -> Any:
        return visitor.visit_int_literal(self)


@dataclass
class StringLiteral(Expr):
    """ثابت رشته‌ای تک‌خطی (نوع text)."""

    value: str

    def accept(self, visitor: ASTVisitor) -> Any:
        return visitor.visit_string_literal(self)


@dataclass
class MStringLiteral(Expr):
    """ثابت رشته‌ای چندخطی (نوع mtext)."""

    value: str

    def accept(self, visitor: ASTVisitor) -> Any:
        return visitor.visit_mstring_literal(self)


@dataclass
class ArrayLiteral(Expr):
    """آرایه صریح ([expr1, expr2, ...])."""

    elements: list[Expr]

    def accept(self, visitor: ASTVisitor) -> Any:
        return visitor.visit_array_literal(self)


@dataclass
class Identifier(Expr):
    """ارجاع به شناسه متغیر."""

    name: str

    def accept(self, visitor: ASTVisitor) -> Any:
        return visitor.visit_identifier(self)


@dataclass
class UnaryOp(Expr):
    """عملگر یگانی (!, +, -)."""

    operator: str
    operand: Expr

    def accept(self, visitor: ASTVisitor) -> Any:
        return visitor.visit_unary_op(self)


@dataclass
class BinaryOp(Expr):
    """عملگر دودویی محاسباتی، مقایسه‌ای یا منطقی."""

    operator: str
    left: Expr
    right: Expr

    def accept(self, visitor: ASTVisitor) -> Any:
        return visitor.visit_binary_op(self)


@dataclass
class TernaryOp(Expr):
    """عملگر سه‌تایی (condition ? true_expr : false_expr)."""

    condition: Expr
    true_expr: Expr
    false_expr: Expr

    def accept(self, visitor: ASTVisitor) -> Any:
        return visitor.visit_ternary_op(self)


@dataclass
class IndexExpr(Expr):
    """دسترسی به عنصر آرایه (array[index])."""

    array: Expr
    index: Expr

    def accept(self, visitor: ASTVisitor) -> Any:
        return visitor.visit_index_expr(self)


@dataclass
class CallExpr(Expr):
    """فراخوانی تابع (شامل توابع کاربر و توابع داخلی مثل length)."""

    callee: str
    arguments: list[Expr]

    def accept(self, visitor: ASTVisitor) -> Any:
        return visitor.visit_call_expr(self)


@dataclass
class AssignExpr(Expr):
    """عبارت انتساب (x = expr یا A[i] = expr)."""

    target: Expr
    value: Expr

    def accept(self, visitor: ASTVisitor) -> Any:
        return visitor.visit_assign_expr(self)


@dataclass
class ErrorExpr(Expr):
    """گره جایگزین برای بازیابی خطای نحوی در سطح عبارت."""

    def accept(self, visitor: ASTVisitor) -> Any:
        return visitor.visit_error_expr(self)
