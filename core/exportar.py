"""Exportar (REQ-018): la lista a CSV y los marcados a un archivo por lotes.

Formatos en 03_contratos ("CSV de archivos" v1 y "Archivo por lotes"). No toca los archivos
de la lista; solo escribe el archivo de destino. El archivo por lotes nunca se ejecuta.
"""

import csv
import ntpath
import time

CABECERA = ("Grupo", "Nombre de archivo", "Ruta", "Tamaño", "Modificado", "Creado", "Hash",
            "Marcado", "Protegido")


def plantilla_de_ajustes(valor):
    """"exportar" de ajustes.json; lo que falta o no se entiende vale vacio (10e)."""
    valor = valor if isinstance(valor, dict) else {}
    return valor["plantilla"] if isinstance(valor.get("plantilla"), str) else ""


def archivos(resultado, solo_marcados=False):
    """Los archivos de la lista en su orden, o solo los marcados."""
    return [a for grupo in (resultado.grupos if resultado else ()) for a in grupo
            if a.marcado or not solo_marcados]


def _fecha(segundos):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(segundos))


def fila(a):
    return (str(a.grupo), ntpath.basename(a.ruta), ntpath.dirname(a.ruta), str(a.tamano),
            _fecha(a.modificado), _fecha(a.creado), a.hash, "Sí" if a.marcado else "No",
            "Sí" if a.protegido else "No")


def a_csv(filas, destino):
    """UTF-8 con BOM, separador ";", cabecera y una fila por archivo (D-01)."""
    with open(destino, "w", encoding="utf-8-sig", newline="") as f:
        escritor = csv.writer(f, delimiter=";", lineterminator="\r\n")
        escritor.writerow(CABECERA)
        escritor.writerows(fila(a) for a in filas)


CABECERA_CARPETAS = ("Grupo", "Ruta", "Tamaño", "Archivos", "Marcada", "Protegida")


def carpetas_a_csv(grupos, destino):
    """"CSV de carpetas" (REQ-019 D-06): una fila por carpeta mostrada, sin las contenidas en
    otro grupo; mismo estilo que el CSV de archivos."""
    with open(destino, "w", encoding="utf-8-sig", newline="") as f:
        escritor = csv.writer(f, delimiter=";", lineterminator="\r\n")
        escritor.writerow(CABECERA_CARPETAS)
        for grupo in grupos:
            for c in grupo:
                if not c.contenida:
                    escritor.writerow((str(c.grupo), c.ruta, str(c.tamano), str(len(c.archivos)),
                                       "Sí" if c.marcada else "No",
                                       "Sí" if c.protegida else "No"))


def linea_de_lotes(a, plantilla):
    """/file = ruta completa entre comillas; /folder = su carpeta entre comillas (D-02)."""
    return (plantilla.replace("/folder", '"%s"' % ntpath.dirname(a.ruta))
            .replace("/file", '"%s"' % a.ruta))


def a_lotes(marcados, plantilla, destino):
    """Una linea por marcado, en la codificacion de la consola de Windows (OEM)."""
    with open(destino, "w", encoding="oem", errors="replace", newline="\r\n") as f:
        for a in marcados:
            f.write(linea_de_lotes(a, plantilla) + "\n")
