"""Duplicate Files— buscador de archivos duplicados.

Nombre y version unicos del programa: se cambian solo aca.
"""

import sys

__app_name__ = "Duplicate Files"
__version__ = "3.0.0.dev0"


def main():
    from PySide6.QtWidgets import QApplication

    from gui import tema
    from gui.ventana import Ventana

    app = QApplication(sys.argv)
    tema.aplicar(app)
    ventana = Ventana()
    ventana.showMaximized()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
