"""Deterministic mutation operators. The gate manufactures its own canaries from samples it accepted.

A mutant is a one-edit neighbour of an accepted sample and is presumed wrong. A mutant that happens to
be equivalent to its parent and is accepted counts as a false accept, which can only make the gate
stricter. Each operator is a stratum and the gate takes the worst stratum's bound, so easy mutants of
one kind cannot dilute hard mutants of another.

Python files are mutated at syntax-tree nodes (relational, arithmetic and logical operator replacement,
constant replacement, statement deletion), with the edit applied to the original bytes at the node's
position, so the output does not depend on any pretty-printer. Other UTF-8 files get the same five
operators at token level.
"""
from __future__ import annotations

import ast
import itertools
import re

from .canon import Rng

Site = tuple[int, int, bytes]  # replace data[start:end] with the bytes

_REL = {ast.Eq: (b"==", b"!="), ast.NotEq: (b"!=", b"=="), ast.Lt: (b"<", b"<="), ast.LtE: (b"<=", b"<"),
        ast.Gt: (b">", b">="), ast.GtE: (b">=", b">")}
_ARI = {ast.Add: (b"+", b"-"), ast.Sub: (b"-", b"+"), ast.Mult: (b"*", b"/"), ast.Div: (b"/", b"*")}
_LOG = {ast.And: (b"and", b"or"), ast.Or: (b"or", b"and")}
_SIMPLE = (ast.Assign, ast.AugAssign, ast.AnnAssign, ast.Return, ast.Raise, ast.Assert, ast.Delete,
           ast.Break, ast.Continue, ast.Expr)


def _python_sites(data: bytes, op: str) -> list[Site]:
    tree = ast.parse(data)
    starts = [0]
    for line in data.splitlines(keepends=True):
        starts.append(starts[-1] + len(line))
    begin = lambda n: starts[n.lineno - 1] + n.col_offset
    end = lambda n: starts[n.end_lineno - 1] + n.end_col_offset
    sites: list[Site] = []

    def between(left, right, table, kind):  # the operator token lies between its two operands
        if type(kind) in table:
            old, new = table[type(kind)]
            at = data.find(old, end(left), begin(right))
            if at >= 0:
                sites.append((at, at + len(old), new))

    for node in ast.walk(tree):
        if op == "relop" and isinstance(node, ast.Compare):
            operands = [node.left, *node.comparators]
            for i, kind in enumerate(node.ops):
                between(operands[i], operands[i + 1], _REL, kind)
        elif op == "arith" and isinstance(node, ast.BinOp):
            if not any(isinstance(x, ast.JoinedStr) or isinstance(getattr(x, "value", None), (str, bytes))
                       for x in (node.left, node.right)):  # string concatenation and formatting stay
                between(node.left, node.right, _ARI, node.op)
        elif op == "logic" and isinstance(node, ast.BoolOp):
            for left, right in itertools.pairwise(node.values):
                between(left, right, _LOG, node.op)
        elif op == "logic" and isinstance(node, ast.Constant) and isinstance(node.value, bool):
            sites.append((begin(node), end(node), b"False" if node.value else b"True"))
        elif op == "const" and isinstance(node, ast.Constant) and type(node.value) is int:
            sites.append((begin(node), end(node), str(node.value + 1).encode()))
        elif op == "drop" and isinstance(node, _SIMPLE):
            if not (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)):  # docstrings stay
                sites.append((begin(node), end(node), b"pass"))
    return sorted(sites)


def _swap(pattern: bytes, table: dict[bytes, bytes]):
    rx = re.compile(pattern)
    return lambda data: [(m.start(1), m.end(1), table[m.group(1)]) for m in rx.finditer(data)]


_TEXT = {
    # arrows, shifts and compound tokens are left alone
    "relop": _swap(rb"(?<![<>=!\-])(==|!=|<=|>=|<|>)(?![<>=])",
                   {b"==": b"!=", b"!=": b"==", b"<": b"<=", b"<=": b"<", b">": b">=", b">=": b">"}),
    # a binary operator between two operands, written tight or with single spaces
    "arith": _swap(rb"(?:(?<=[\w)\]])|(?<=[\w)\]] ))([+\-*/])(?= ?[\w(\[])",
                   {b"+": b"-", b"-": b"+", b"*": b"/", b"/": b"*"}),
    "logic": _swap(rb"(\band\b|\bor\b|\bTrue\b|\bFalse\b|\btrue\b|\bfalse\b|&&|\|\|)",
                   {b"and": b"or", b"or": b"and", b"True": b"False", b"False": b"True", b"true": b"false",
                    b"false": b"true", b"&&": b"||", b"||": b"&&"}),
    "const": lambda data: [(m.start(), m.end(), str(int(m.group()) + 1).encode())
                           for m in re.finditer(rb"(?<![\w.])\d+(?![\w.])", data)],
    "drop": lambda data: [(m.start(), m.end(), b"") for m in re.finditer(rb"[^\n]*\S[^\n]*\n?", data)],
}
OPS = tuple(_TEXT)


def sites(name: str, data: bytes, op: str) -> list[Site]:
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return []
    if name.endswith(".py"):
        try:
            return _python_sites(data, op)
        except (SyntaxError, ValueError):
            pass
    return _TEXT[op](data)


def mutate(tree: dict[str, bytes], op: str, rng: Rng) -> dict[str, bytes] | None:
    """Apply `op` at one site chosen by `rng` among all sites in the tree. None if there is no site."""
    found = [(name, site) for name in sorted(tree) for site in sites(name, tree[name], op)]
    if not found:
        return None
    name, (start, end, new) = found[rng.below(len(found))]
    return {**tree, name: tree[name][:start] + new + tree[name][end:]}
