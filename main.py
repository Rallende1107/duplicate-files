#!/usr/bin/env python3
"""
Duplicate Files - duplicados VISUALES de imagen con GUI estilo
Duplicate Cleaner Pro, sobre el motor imgdupe (dHash + pHash + SSIM).

Requiere:  pip install customtkinter pillow numpy
"""

import os
import sys

# imgdupe.py vive en la raiz del proyecto
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from gui.app import App

if __name__ == "__main__":
    App().mainloop()
