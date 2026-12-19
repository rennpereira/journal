"""Safe math expression evaluator replacing eval() for a calculator."""

import ast
import math
import operator

MAX_LENGTH = 200
MAX_NODES = 100
MAX_DEPTH = 20
MAX_EXPONENT = 1000
MAX_RESULT_BITS = 1024
GENERIC_ERROR = "Invalid expression"
ALLOWED_CHARS = frozenset("0123456789.+-*/%()eE ")

_BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

_UNARY_OPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


def _check_allowed_chars(expr: str) -> None:
    """Reject any character outside the strict ASCII calculator allowlist."""
    if not all(ch in ALLOWED_CHARS for ch in expr):
        raise ValueError(GENERIC_ERROR)


def _check_paren_depth(expr: str) -> None:
    """Reject deeply nested parentheses before parsing."""
    depth = 0
    for ch in expr:
        if ch == "(":
            depth += 1
            if depth > MAX_DEPTH:
                raise ValueError(GENERIC_ERROR)
        elif ch == ")":
            depth -= 1
            if depth < 0:
                raise ValueError(GENERIC_ERROR)


def _check_number(value: object) -> int | float:
    """Allow only finite int/float values (explicitly rejecting bool/complex)."""
    if type(value) not in (int, float):
        raise ValueError(GENERIC_ERROR)
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError(GENERIC_ERROR)
    if isinstance(value, int) and value.bit_length() > MAX_RESULT_BITS:
        raise ValueError(GENERIC_ERROR)
    return value


def _safe_pow(base: int | float, exp: int | float) -> int | float:
    """Estimate power size before computing to prevent CPU/memory exhaustion."""
    if abs(exp) > MAX_EXPONENT:
        raise ValueError(GENERIC_ERROR)
    if base == 0 and exp < 0:
        raise ValueError(GENERIC_ERROR)
    if base < 0 and isinstance(exp, float) and not exp.is_integer():
        raise ValueError(GENERIC_ERROR)

    abs_base = abs(base)
    if abs_base > 0:
        estimated_bits = exp * math.log2(abs_base)
        if estimated_bits > MAX_RESULT_BITS:
            raise ValueError(GENERIC_ERROR)

    return _check_number(operator.pow(base, exp))


def _eval_node(node: ast.AST, depth: int) -> int | float:
    """Recursively evaluate an allowlisted AST node within depth limits."""
    if depth > MAX_DEPTH:
        raise ValueError(GENERIC_ERROR)

    if isinstance(node, ast.Constant):
        return _check_number(node.value)

    if isinstance(node, ast.UnaryOp):
        op_func = _UNARY_OPS.get(type(node.op))
        if op_func is None:
            raise ValueError(GENERIC_ERROR)
        operand = _eval_node(node.operand, depth + 1)
        return _check_number(op_func(operand))

    if isinstance(node, ast.BinOp):
        op_type = type(node.op)
        op_func = _BIN_OPS.get(op_type)
        if op_func is None:
            raise ValueError(GENERIC_ERROR)
        left = _eval_node(node.left, depth + 1)
        right = _eval_node(node.right, depth + 1)
        if op_type is ast.Pow:
            return _safe_pow(left, right)
        if op_type in (ast.Div, ast.FloorDiv, ast.Mod) and right == 0:
            raise ValueError(GENERIC_ERROR)
        return _check_number(op_func(left, right))

    # Reject all other AST node types (Name, Call, Attribute, Subscript, etc.)
    raise ValueError(GENERIC_ERROR)


def evaluate(expr: str) -> int | float:
    """Safely evaluate a basic arithmetic expression and return int or float."""
    if not isinstance(expr, str) or len(expr) > MAX_LENGTH:
        raise ValueError(GENERIC_ERROR)

    _check_allowed_chars(expr)

    cleaned = expr.strip()
    if not cleaned:
        raise ValueError(GENERIC_ERROR)

    _check_paren_depth(cleaned)

    try:
        tree = ast.parse(cleaned, mode="eval")
    except (SyntaxError, RecursionError, ValueError):
        raise ValueError(GENERIC_ERROR) from None

    if sum(1 for _ in ast.walk(tree)) > MAX_NODES:
        raise ValueError(GENERIC_ERROR)

    try:
        return _eval_node(tree.body, depth=1)
    except (ZeroDivisionError, OverflowError, ArithmeticError, TypeError, ValueError):
        raise ValueError(GENERIC_ERROR) from None
