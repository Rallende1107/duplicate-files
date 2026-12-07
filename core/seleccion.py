"""Asistente de Seleccion (REQ-008): que archivos se marcan de una vez.

Las marcas viven en el Resultado (core.analisis). Un protegido no se marca nunca. Lo
observado en DCP esta en SPEC 12.12.
"""

import ntpath
from collections import defaultdict

TODOS_MENOS_UNO = "todos_menos_uno"     # se conserva uno por grupo
SOLO_UNO = "solo_uno"                   # se marca uno por grupo
POR_CARPETA = "por_carpeta"             # todos menos uno, por carpeta dentro del grupo


def _nombre(a):
    return ntpath.basename(a.ruta)


def _carpeta(a):
    return ntpath.dirname(a.ruta).rstrip("\\").lower()


# clave de regla -> valor del archivo; el menor es el que mas se prefiere marcar
_VALOR = {
    "modificacion_antigua": lambda a, t: a.modificado,
    "modificacion_reciente": lambda a, t: -a.modificado,
    "creacion_antigua": lambda a, t: a.creado,
    "creacion_reciente": lambda a, t: -a.creado,
    "pequenos": lambda a, t: a.tamano,
    "grandes": lambda a, t: -a.tamano,
    "nombre_largo": lambda a, t: -len(_nombre(a)),
    "nombre_corto": lambda a, t: len(_nombre(a)),
    "ruta_larga": lambda a, t: -len(_carpeta(a)),
    "ruta_corta": lambda a, t: len(_carpeta(a)),
    "contiene": lambda a, t: t.lower() not in _nombre(a).lower(),
    "no_contiene": lambda a, t: t.lower() in _nombre(a).lower(),
}
_CON_TEXTO = ("contiene", "no_contiene")


def _preferencia(archivos, reglas):
    """Los archivos del mas al menos preferido para marcar; los empates, en su orden."""
    reglas = [(clave, texto) for clave, texto in reglas
              if texto or clave not in _CON_TEXTO]          # con texto vacio no cuenta
    return sorted(archivos, key=lambda a: tuple(_VALOR[c](a, t) for c, t in reglas))


def _aplicar(resultado, archivos, estrategia, reglas):
    libres = [a for a in archivos if not a.protegido]
    if len(archivos) < 2 or not libres:
        return
    orden = _preferencia(libres, reglas)
    if estrategia == SOLO_UNO:
        marcar = orden[:1]
    elif len(libres) < len(archivos):       # hay un protegido: ese es el que se conserva
        marcar = libres
    else:                                   # se conserva el menos preferido; empate, el ultimo
        marcar = orden[:-1]
    for a in marcar:
        resultado.marcar(a)


def por_grupo(resultado, estrategia, reglas=(), dejar_marcas=False):
    """Marca segun la estrategia. `reglas`: pares (clave, texto) por orden de preferencia.

    Con `dejar_marcas` las marcas que hay se quedan y la estrategia se aplica a los archivos
    sin marcar de cada grupo; sin el, se parte de cero.
    """
    if not dejar_marcas:
        desmarcar_todo(resultado)
    for grupo in resultado.grupos:
        sin_marcar = [a for a in grupo if not a.marcado]
        if estrategia == POR_CARPETA:
            carpetas = defaultdict(list)
            for a in sin_marcar:
                carpetas[_carpeta(a)].append(a)
            conjuntos = carpetas.values()
        else:
            conjuntos = [sin_marcar]
        for archivos in conjuntos:
            _aplicar(resultado, archivos, estrategia, reglas)


def desmarcar_todo(resultado):
    for a in _todos(resultado):
        resultado.marcar(a, False)


def invertir(resultado):
    for a in _todos(resultado):
        resultado.marcar(a, not a.marcado)


def marcas(resultado):
    """Foto de las marcas, para deshacer."""
    return [a.marcado for a in _todos(resultado)]


def restaurar(resultado, foto):
    for a, marcado in zip(_todos(resultado), foto):
        resultado.marcar(a, marcado)


def _todos(resultado):
    return [a for grupo in resultado.grupos for a in grupo]
