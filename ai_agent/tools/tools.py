"""
Tool implementations — keep each tool small and testable.
"""
from __future__ import annotations

import ast
import operator
from typing import Any

from langchain_core.tools import tool

_BINOPS: dict[type[ast.operator], Any] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.Mod: operator.mod,
    ast.FloorDiv: operator.floordiv,
}


def _eval_num(node: ast.AST) -> float:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -_eval_num(node.operand)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.UAdd):
        return _eval_num(node.operand)
    if isinstance(node, ast.BinOp) and type(node.op) in _BINOPS:
        return _BINOPS[type(node.op)](_eval_num(node.left), _eval_num(node.right))
    raise ValueError("Only basic arithmetic on numbers is allowed.")


@tool
def calculate(expression: str) -> str:
    """Evaluate a simple arithmetic expression with +, -, *, /, //, %, ** and parentheses."""
    expression = (expression or "").strip()
    if not expression:
        return "Error: empty expression."
    try:
        tree = ast.parse(expression, mode="eval")
        result = _eval_num(tree.body)
        return str(int(result) if result == int(result) else result)
    except (SyntaxError, ValueError, TypeError, ZeroDivisionError) as e:
        return f"Error: {e}"


@tool
def search(query: str) -> str:
    """Dummy search: returns a placeholder result (replace with real retrieval later)."""
    q = (query or "").strip() or "(empty query)"
    return f'[dummy search] Top hit for {q!r}: "Example document matching your query."'
