"""Static check that algorithm/ stays runnable on the ESP32 (MicroPython).

Reads the source with `ast` (no execution) and rejects constructs MicroPython lacks or that would
pull PC-only code onto the device.
"""
import ast
from pathlib import Path

import pytest

ALGORITHM_DIR = Path(__file__).resolve().parent.parent / "algorithm"
ALLOWED_IMPORTS = {"math"}          # plus the algorithm package itself
FILES = sorted(p for p in ALGORITHM_DIR.glob("*.py"))


def problems(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            names = [node.module or ""]
        else:
            names = []
        for name in names:
            if name.split(".")[0] not in ALLOWED_IMPORTS | {"algorithm"}:
                found.append("line %d: import %s" % (node.lineno, name))
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            args = node.args.args + node.args.kwonlyargs
            if node.returns is not None or any(a.annotation is not None for a in args):
                found.append("line %d: type annotations in %s()" % (node.lineno, node.name))
        if isinstance(node, ast.AnnAssign):
            found.append("line %d: annotated assignment" % node.lineno)
        if isinstance(node, ast.JoinedStr):
            found.append("line %d: f-string (support depends on the MicroPython build)" % node.lineno)
    return found


def test_algorithm_files_found():
    assert {p.name for p in FILES} >= {"elevator_spec.py", "stop.py", "elevator_plan.py", "dispatcher.py"}


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.name)
def test_micropython_compatible(path):
    assert problems(path) == []
