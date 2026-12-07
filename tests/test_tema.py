"""Sistema visual (REQ-002): colores solo en tema.py, iconos y tema claro."""

import os
import re
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QPalette                     # noqa: E402
from PySide6.QtWidgets import QApplication             # noqa: E402

from gui import tema                                   # noqa: E402
from gui.componentes import icono                      # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent


def test_ningun_color_literal_fuera_de_tema():
    for archivo in (RAIZ / "gui").rglob("*.py"):
        if archivo.name != "tema.py":
            texto = archivo.read_text(encoding="utf-8")
            assert not re.search(r"#[0-9A-Fa-f]{6}\b", texto), archivo.name


def test_icono_inexistente_falla_con_su_nombre():
    with pytest.raises(FileNotFoundError, match="no-existe"):
        icono("no-existe")


def test_aplicar_deja_paleta_clara():
    app = QApplication.instance() or QApplication([])
    tema.aplicar(app)
    paleta = app.palette()
    assert paleta.color(QPalette.ColorRole.Window).name().upper() == tema.BACKGROUND_CONTENT
    assert paleta.color(QPalette.ColorRole.WindowText).name().upper() == tema.TEXT_PRIMARY
