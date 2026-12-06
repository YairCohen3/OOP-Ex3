"""Static check that algorithm/ stays runnable on the ESP32 (MicroPython).

Reads the source with `ast` (no execution) and rejects constructs MicroPython lacks or that would
pull PC-only code onto the device.
"""
import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
ALGORITHM_DIR = ROOT / "algorithm"
# algorithm/ may use only math; the device files may also use MicroPython's own modules.
DEVICE_MODULES = {"json", "time", "sys", "network", "socket", "bluetooth", "micropython", "machine",
                  "settings", "device_links", "protocol", "esp32"}
PC_ONLY = {"upload.py"}   # esp32/upload.py runs on the PC and is never copied to the board
FILES = sorted(ALGORITHM_DIR.glob("*.py")) + sorted(p for p in (ROOT / "esp32").glob("*.py")
                                                    if p.name not in PC_ONLY)


def allowed_imports(path):
    return {"math", "algorithm"} | (DEVICE_MODULES if path.parent.name == "esp32" else set())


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
            if name.split(".")[0] not in allowed_imports(path):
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
