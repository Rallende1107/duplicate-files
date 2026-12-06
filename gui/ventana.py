"""Ventana principal. Por ahora vacia: las pestanas llegan con REQ-003."""

from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QMainWindow

from main import __app_name__

ICONO = Path(__file__).resolve().parent.parent / "assets" / "app.ico"
MINIMO = (1100, 700)


class Ventana(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(__app_name__)
        self.setWindowIcon(QIcon(str(ICONO)))
        # el minimo no puede pasar de la pantalla (escalado de Windows alto)
        pantalla = self.screen().availableGeometry()
        self.setMinimumSize(min(MINIMO[0], pantalla.width()),
                            min(MINIMO[1], pantalla.height()))
