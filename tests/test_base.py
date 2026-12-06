"""Base del proyecto (REQ-001): version y candado de capas."""

import ast
import re
from pathlib import Path

import main

RAIZ = Path(__file__).resolve().parent.parent


def test_version_con_formato():
    assert re.fullmatch(r"\d+\.\d+\.\d+(\.dev\d+)?", main.__version__)
    assert main.__app_name__ == "Duplicate Files"


def _imports(archivo):
    mods = set()
    for nodo in ast.walk(ast.parse(archivo.read_text(encoding="utf-8"))):
        if isinstance(nodo, ast.Import):
            mods.update(a.name.split(".")[0] for a in nodo.names)
        elif isinstance(nodo, ast.ImportFrom) and nodo.module:
            mods.add(nodo.module.split(".")[0])
    return mods


def test_core_no_importa_la_interfaz():
    for archivo in (RAIZ / "core").rglob("*.py"):
        assert not _imports(archivo) & {"gui", "PySide6"}, archivo.name
