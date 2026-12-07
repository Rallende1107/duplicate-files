"""Rutas de busqueda y sus reglas (REQ-005).

A un archivo lo gobierna la ruta de busqueda mas especifica que lo contiene; de ella sale
si entra en el analisis y si esta protegido. Las rutas son de Windows: se comparan sin
distinguir mayusculas y por componentes (C:\\a\\bc no esta dentro de C:\\a\\b).
"""

import ntpath
import os
import stat
from dataclasses import asdict, dataclass
from pathlib import PureWindowsPath


@dataclass
class RutaBusqueda:
    ruta: str
    incluida: bool = True
    protegida: bool = False
    subcarpetas: bool = True


def _partes(ruta):
    return PureWindowsPath(ntpath.normcase(ntpath.normpath(str(ruta)))).parts


def unidad(ruta):
    """La unidad de una ruta, con barra: "C:\\"."""
    return ntpath.splitdrive(str(ruta))[0].upper() + "\\"


def anadir(rutas, ruta):
    """Suma la ruta a la lista si no estaba; devuelve la de la lista (nueva o existente)."""
    partes = _partes(ruta)
    for r in rutas:
        if _partes(r.ruta) == partes:
            return r
    nueva = RutaBusqueda(ntpath.normpath(str(ruta)))
    rutas.append(nueva)
    return nueva


def gobierna(rutas, archivo):
    """La ruta de busqueda mas especifica que contiene al archivo, o None."""
    carpeta = _partes(archivo)[:-1]
    mejor, largo = None, 0
    for r in rutas:
        partes = _partes(r.ruta)
        if len(partes) > largo and carpeta[:len(partes)] == partes:
            mejor, largo = r, len(partes)
    return mejor


def entra(rutas, archivo):
    """Si el archivo entra en el analisis."""
    r = gobierna(rutas, archivo)
    if r is None or not r.incluida:
        return False
    return r.subcarpetas or len(_partes(archivo)) - 1 == len(_partes(r.ruta))


def protegido(rutas, archivo):
    r = gobierna(rutas, archivo)
    return r is not None and r.protegida


def de_ajustes(lista):
    """Rutas guardadas en ajustes.json; lo que no se entiende se ignora o toma el defecto."""
    rutas = []
    for d in lista if isinstance(lista, list) else ():
        if not isinstance(d, dict) or not isinstance(d.get("ruta"), str) or not d["ruta"]:
            continue
        r = anadir(rutas, d["ruta"])
        for campo in ("incluida", "protegida", "subcarpetas"):
            if isinstance(d.get(campo), bool):
                setattr(r, campo, d[campo])
    return rutas


def a_ajustes(rutas):
    return [asdict(r) for r in rutas]


def _carpetas(carpeta, ocultas):
    try:
        with os.scandir(carpeta) as entradas:
            for e in entradas:
                try:
                    if not e.is_dir():
                        continue
                    atributos = getattr(e.stat(follow_symlinks=False), "st_file_attributes", 0)
                except OSError:
                    continue
                if ocultas or not atributos & stat.FILE_ATTRIBUTE_HIDDEN:
                    yield e.path
    except OSError:
        return


def subcarpetas(carpeta, ocultas=False):
    """Subcarpetas directas en orden alfabetico; vacio si la carpeta no se puede leer."""
    return sorted(_carpetas(carpeta, ocultas), key=str.casefold)


def tiene_subcarpetas(carpeta, ocultas=False):
    return next(_carpetas(carpeta, ocultas), None) is not None
