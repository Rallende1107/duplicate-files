"""Ajustes del usuario en ajustes.json (REQ-004, plan DC-08 y DC-09).

Un diccionario sin esquema: cada pantalla pide sus claves con un valor por defecto, asi que
una clave desconocida o ausente no rompe nada. Formato en 03_contratos/.
"""

import json
import os
from pathlib import Path

from main import __app_name__

ARCHIVO = "ajustes.json"


def carpeta_de_datos():
    return Path(os.environ.get("APPDATA") or Path.home()) / (__app_name__ + " 3")


def leer(carpeta=None):
    """El diccionario guardado; vacio si no hay archivo o no se puede leer."""
    try:
        texto = (Path(carpeta or carpeta_de_datos()) / ARCHIVO).read_text(encoding="utf-8")
        datos = json.loads(texto)
    except (OSError, ValueError):
        return {}
    return datos if isinstance(datos, dict) else {}


def guardar(datos, carpeta=None):
    """Si no se puede escribir, el programa sigue: el ajuste no se recuerda y nada mas."""
    carpeta = Path(carpeta or carpeta_de_datos())
    try:
        carpeta.mkdir(parents=True, exist_ok=True)
        (carpeta / ARCHIVO).write_text(json.dumps(datos, ensure_ascii=False, indent=2),
                                       encoding="utf-8")
    except OSError:
        pass
