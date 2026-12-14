"""Exact numbers for the company pages (company_core): printed figures read as decimals, formulas evaluated exactly,
rounding half-even at a record's stated places, and the days of a period from its own dates. It imports nothing from
the project.
"""
import ast
import re
from datetime import date
from decimal import Decimal, ROUND_HALF_EVEN, localcontext

PRECISION = 60


def text_of(value: Decimal) -> str:
    """A decimal as plain text, never in exponent form."""
    return format(value, "f")


def printed_value(display: str) -> Decimal:
    """A figure as the research records print it: "7,546", "(1,061)", "20%", "0.43%", "—" (zero)."""
    if not isinstance(display, str) or not display:
        raise ValueError("a printed figure is text")
    if display == "—":
        return Decimal(0)
    negative = display.startswith("(") and display.endswith(")")
    body = display[1:-1] if negative else display
    body = body[:-1] if body.endswith("%") else body
    if not re.fullmatch(r"\d{1,3}(?:,\d{3})*(?:\.\d+)?|\d+(?:\.\d+)?", body):
        raise ValueError(f"not a printed figure: {display!r}")
    value = Decimal(body.replace(",", ""))
    return -value if negative else value


def number(value) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (int, Decimal)):
        raise ValueError("a value is a number")
    return Decimal(value)


def evaluate(formula: str, values: dict[str, Decimal]) -> Decimal:
    """+ - * / and parentheses over named inputs and numbers, exactly (60 significant digits for a division)."""
    tree = ast.parse(formula, mode="eval")

    def walk(node):
        if isinstance(node, ast.Expression):
            return walk(node.body)
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
            left, right = walk(node.left), walk(node.right)
            if isinstance(node.op, ast.Div) and right == 0:
                raise ZeroDivisionError("a division by zero")
            with localcontext() as ctx:
                ctx.prec = PRECISION
                return {ast.Add: left + right, ast.Sub: left - right, ast.Mult: left * right,
                        ast.Div: left / right if right else Decimal(0)}[type(node.op)]
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -walk(node.operand)
        if isinstance(node, ast.Name):
            return values[node.id]
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return Decimal(str(node.value))
        raise ValueError("not allowed in a formula")

    return walk(tree)


def formula_names(formula: str) -> set:
    return {node.id for node in ast.walk(ast.parse(formula, mode="eval")) if isinstance(node, ast.Name)}


def quantize(value: Decimal, places: int) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = PRECISION
        return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_EVEN)


def period_days(period: dict) -> int:
    """The days of a period from its own dates, end - start + 1 inclusive (never typed). ValueError without them."""
    if not (isinstance(period.get("start"), str) and isinstance(period.get("end"), str)):
        raise ValueError("a period without its start and end dates has no days")
    return (date.fromisoformat(period["end"]) - date.fromisoformat(period["start"])).days + 1


def with_days(formula: str, inputs: dict, values: dict, period: dict) -> dict:
    """The values of a formula, with "days" from the period when the formula names it without listing it."""
    if "days" in formula_names(formula) and "days" not in inputs:
        return {**values, "days": Decimal(period_days(period))}
    return values
