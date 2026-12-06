#!/usr/bin/env python3
"""
Duplicate Files - duplicados VISUALES de imagen con GUI estilo
Duplicate Cleaner Pro, sobre el motor imgdupe (dHash + pHash + SSIM).

Requiere:  pip install customtkinter pillow numpy
"""

import os
import sys

# Nombre y version UNICOS del programa: los leen la GUI, imgdupe y
# DuplicateFiles.spec (nombre del .exe y sus propiedades). Cambiarlos solo aca.
__app_name__ = "Duplicate Files"
__version__ = "2.4.0"

# imgdupe.py vive en la raiz del proyecto
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

if __name__ == "__main__":
    # Windows agrupa la barra de tareas por AppUserModelID: sin esto, corriendo
    # con "python main.py" se muestra el icono de Python en vez del nuestro
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "DuplicateFiles.App")
    # import aca adentro: gui.app hace "from main import __version__"
    from gui.app import App
    App().mainloop()
