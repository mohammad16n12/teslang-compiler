from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


# --- ثابت‌های سیستم نوع‌ها ---

TYPE_INT = "int"
TYPE_ARRAY = "array"
TYPE_TEXT = "text"
TYPE_MTEXT = "mtext"
TYPE_BOOL = "bool"
TYPE_VOID = "void"

# انواع داخلی تحلیل معنایی:
# any برای نتیجه اندیس‌گذاری آرایه (سازگار با همه انواع غیر از void)
# error برای جلوگیری از خطاهای آبشاری پس از خطای قبلی
TYPE_ANY = "any"
TYPE_ERROR = "error"

VALID_TYPES: tuple[str, ...] = (
    TYPE_INT,
    TYPE_ARRAY,
    TYPE_TEXT,
    TYPE_MTEXT,
    TYPE_BOOL,
    TYPE_VOID,
)

VALUE_TYPES: tuple[str, ...] = (
    TYPE_INT,
    TYPE_ARRAY,
    TYPE_TEXT,
    TYPE_MTEXT,
    TYPE_BOOL,
)


def is_valid_type_name(name: str) -> bool:
    """بررسی اینکه نام نوع جزو ۶ نوع رسمی زبان Teslang باشد."""
    return name in VALID_TYPES


def is_value_type(name: str) -> bool:
    """بررسی انواع مجاز برای متغیرها و پارامترها (۵ نوع غیر از void)."""
    return name in VALUE_TYPES


def is_type_compatible(expected: str, actual: str) -> bool:
    """بررسی سازگاری دو نوع با پشتیبانی از error (ضد خطای آبشاری) و any (عنصر آرایه)."""
    if expected == TYPE_ERROR or actual == TYPE_ERROR:
        return True

    if expected == TYPE_VOID or actual == TYPE_VOID:
        return expected == TYPE_VOID and actual == TYPE_VOID

    if expected == TYPE_ANY or actual == TYPE_ANY:
        return True

    return expected == actual


# --- نمادها (Symbols) ---


@dataclass
class VarSymbol:
    """نماد متغیر، پارامتر تابع یا متغیر شمارنده حلقه loop."""

    name: str
    var_type: str
    initialized: bool
    line: int
    column: int
    is_param: bool = False
    is_loop_var: bool = False


@dataclass
class ParamSymbol:
    """امضای یک پارامتر تابع همراه با نام و انواع مجاز آن."""

    name: str
    allowed_types: tuple[str, ...]

    def matches(self, actual_type: str) -> bool:
        return any(is_type_compatible(allowed, actual_type) for allowed in self.allowed_types)

    def format_expected_types(self) -> str:
        if len(self.allowed_types) == 1:
            return f"'{self.allowed_types[0]}'"
        quoted = [f"'{t}'" for t in self.allowed_types]
        return ", ".join(quoted[:-1]) + f" or {quoted[-1]}"


@dataclass
class FuncSymbol:
    """نماد تابع (توابع کاربر یا توابع داخلی زبان)."""

    name: str
    params: list[ParamSymbol]
    return_type: str
    line: int
    column: int
    is_builtin: bool = False


# --- ساختار درختی محدوده‌ها (Scope Tree) ---


@dataclass
class Scope:
    """یک محدوده (Scope) در درخت جدول نمادها با تفکیک متغیرها و توابع."""

    kind: str  # "global" | "function" | "block" | "loop"
    scope_id: int
    parent: Optional[Scope] = None
    owner_func_name: Optional[str] = None
    children: list[Scope] = field(default_factory=list)
    variables: dict[str, VarSymbol] = field(default_factory=dict)
    functions: dict[str, FuncSymbol] = field(default_factory=dict)


InitSnapshot = dict[tuple[int, str], bool]


class SymbolTable:
    """جدول نمادهای درختی/پشته‌ای برای مدیریت اسکوپ‌ها، توابع داخلی و وضعیت مقداردهی."""

    def __init__(self) -> None:
        self._next_scope_id = 0
        self.global_scope = Scope(
            kind="global",
            scope_id=self._allocate_scope_id(),
            parent=None,
            owner_func_name=None,
        )
        self.current_scope: Scope = self.global_scope
        self._register_builtins()

    def _allocate_scope_id(self) -> int:
        scope_id = self._next_scope_id
        self._next_scope_id += 1
        return scope_id

    def _register_builtins(self) -> None:
        """ثبت پیشینی ۵ تابع داخلی Teslang در اسکوپ global."""
        builtins = (
            FuncSymbol("scan", [], TYPE_INT, 0, 0, is_builtin=True),
            FuncSymbol(
                "print",
                [ParamSymbol("value", (TYPE_TEXT, TYPE_INT, TYPE_BOOL))],
                TYPE_VOID,
                0,
                0,
                is_builtin=True,
            ),
            FuncSymbol(
                "list",
                [ParamSymbol("n", (TYPE_INT,))],
                TYPE_ARRAY,
                0,
                0,
                is_builtin=True,
            ),
            FuncSymbol(
                "length",
                [ParamSymbol("arr", (TYPE_ARRAY,))],
                TYPE_INT,
                0,
                0,
                is_builtin=True,
            ),
            FuncSymbol(
                "exit",
                [ParamSymbol("n", (TYPE_INT,))],
                TYPE_VOID,
                0,
                0,
                is_builtin=True,
            ),
        )
        for fn in builtins:
            self.global_scope.functions[fn.name] = fn

    # --- مدیریت ورود و خروج محدوده ---

    @property
    def current_function_name(self) -> Optional[str]:
        return self.current_scope.owner_func_name

    def enter_scope(self, kind: str, owner_func_name: Optional[str] = None) -> Scope:
        resolved_owner = (
            owner_func_name
            if owner_func_name is not None
            else self.current_scope.owner_func_name
        )
        new_scope = Scope(
            kind=kind,
            scope_id=self._allocate_scope_id(),
            parent=self.current_scope,
            owner_func_name=resolved_owner,
        )
        self.current_scope.children.append(new_scope)
        self.current_scope = new_scope
        return new_scope

    def exit_scope(self) -> Scope:
        if self.current_scope.parent is None:
            raise RuntimeError("Cannot exit the global scope")
        exited = self.current_scope
        self.current_scope = self.current_scope.parent
        return exited

    # --- تعریف و جستجوی نمادها ---

    def define_var(self, symbol: VarSymbol) -> bool:
        if symbol.name in self.current_scope.variables:
            return False
        self.current_scope.variables[symbol.name] = symbol
        return True

    def define_func(self, symbol: FuncSymbol) -> bool:
        if symbol.name in self.current_scope.functions:
            return False
        self.current_scope.functions[symbol.name] = symbol
        return True

    def lookup_var_local(self, name: str) -> Optional[VarSymbol]:
        return self.current_scope.variables.get(name)

    def lookup_func_local(self, name: str) -> Optional[FuncSymbol]:
        return self.current_scope.functions.get(name)

    def lookup_var(self, name: str) -> Optional[VarSymbol]:
        scope: Optional[Scope] = self.current_scope
        while scope is not None:
            if name in scope.variables:
                return scope.variables[name]
            scope = scope.parent
        return None

    def lookup_func(self, name: str) -> Optional[FuncSymbol]:
        scope: Optional[Scope] = self.current_scope
        while scope is not None:
            if name in scope.functions:
                return scope.functions[name]
            scope = scope.parent
        return None

    # --- ردیابی وضعیت مقداردهی متغیرها ---

    def mark_initialized(self, name: str) -> bool:
        var = self.lookup_var(name)
        if var is None:
            return False
        var.initialized = True
        return True

    def snapshot_init_state(self) -> InitSnapshot:
        """گرفتن تصویر از وضعیت مقداردهی متغیرهای قابل دسترس در زنجیره اسکوپ جاری."""
        snapshot: InitSnapshot = {}
        scope: Optional[Scope] = self.current_scope
        while scope is not None:
            for name, var in scope.variables.items():
                snapshot[(scope.scope_id, name)] = var.initialized
            scope = scope.parent
        return snapshot

    def restore_init_state(self, snapshot: InitSnapshot) -> None:
        """بازگردانی وضعیت مقداردهی متغیرها به یک تصویر قبلی."""
        scope: Optional[Scope] = self.current_scope
        while scope is not None:
            for name, var in scope.variables.items():
                key = (scope.scope_id, name)
                if key in snapshot:
                    var.initialized = snapshot[key]
            scope = scope.parent

    def merge_init_states(self, *snapshots: InitSnapshot) -> None:
        """ادغام وضعیت مقداردهی شاخه‌ها: متغیر فقط اگر در همه شاخه‌ها مقدار بگیرد قطعی است."""
        if not snapshots:
            return
        scope: Optional[Scope] = self.current_scope
        while scope is not None:
            for name, var in scope.variables.items():
                key = (scope.scope_id, name)
                if all(key in snap for snap in snapshots):
                    var.initialized = all(snap[key] for snap in snapshots)
            scope = scope.parent
