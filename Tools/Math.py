# The one claude slop part of this program, boring listing of dicts

import ast
import math
import operator
import statistics
from DataTypes.ToolResponse import ToolResponse
from Tools.Registry import tool

OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}
MAX_SIZE = 1000


def _limited(function):
    """
    Wraps a function that would freeze the app if it was given huge numbers
    """
    def wrapper(*args):
        if any(abs(arg) > MAX_SIZE for arg in args):
            raise ValueError(f"that function only accepts numbers up to {MAX_SIZE}")
        return function(*args)
    return wrapper


def _round(number, digits=0):
    if abs(digits) > 15:
        raise ValueError("can only round to 15 digits")
    return round(number, digits) if digits else round(number)


# every function in the math module: sin, sqrt, log, floor, gcd, hypot...
FUNCTIONS = {name: function for name, function in vars(math).items() if callable(function) and not name.startswith("_")}

FUNCTIONS.update({
    "abs": abs, "min": min, "max": max, "round": _round, "sum": sum,
    "mean": statistics.mean, "median": statistics.median, "stdev": statistics.stdev,
    "factorial": _limited(math.factorial), "comb": _limited(math.comb), "perm": _limited(math.perm),
})
CONSTANTS = {"pi": math.pi, "e": math.e, "tau": math.tau}


def _solve(node):
    """
    Works out one piece of the sum, anything not listed above is refused
    """
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return node.value

    if isinstance(node, ast.Name) and node.id in CONSTANTS:
        return CONSTANTS[node.id]

    if isinstance(node, (ast.List, ast.Tuple)):
        return [_solve(item) for item in node.elts]

    if isinstance(node, ast.UnaryOp) and type(node.op) in OPERATORS:
        return OPERATORS[type(node.op)](_solve(node.operand))

    if isinstance(node, ast.BinOp) and type(node.op) in OPERATORS:
        left, right = _solve(node.left), _solve(node.right)
        if isinstance(left, list) or isinstance(right, list):
            raise ValueError("lists only work inside functions, like mean([1, 2, 3])")
        if isinstance(node.op, ast.Pow) and (abs(left) > 1_000_000 or abs(right) > 1000):
            raise ValueError("that power is too big")
        return OPERATORS[type(node.op)](left, right)

    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in FUNCTIONS:
        if node.keywords:
            raise ValueError("named arguments are not supported, use log(8, 2) not log(8, base=2)")
        return FUNCTIONS[node.func.id](*[_solve(arg) for arg in node.args])

    raise ValueError(f"'{ast.unparse(node)}' is not allowed")


@tool("Works out a maths expression. Always use this instead of doing maths yourself, and pass the whole expression in one go. Supports + - * / // % ** and every function in Python's math module, plus abs, round, min, max, sum, mean, median and stdev, e.g. mean([1, 2, 3]). Angles are in radians, so use sin(radians(30)) for degrees", expression="The full expression, e.g. (12.5 * 3) + sqrt(2)")
def calculate(expression: str) -> ToolResponse:
    """
    LLM TOOL: Works out a maths expression
    :param expression: The sum, e.g. "(12.5 * 3) + sqrt(2)"
    :return: The answer, or an error message for the LLM
    """
    try:
        answer = _solve(ast.parse(expression.strip().replace("^", "**"), mode="eval").body)
        return ToolResponse(message=f"{expression} = {answer}")
    except Exception as e:
        return ToolResponse(message=f"Error, could not work out {expression}: {e}")
