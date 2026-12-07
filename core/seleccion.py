"""Que archivos se marcan de una vez: Asistente de Seleccion (REQ-008) y menu de fila
(REQ-009), y que filas se quitan de la lista.

Las marcas viven en el Resultado (core.analisis). Un protegido no se marca nunca. Lo
observado en DCP esta en SPEC 12.12 y 12.14.
"""

import ntpath
import os
from collections import defaultdict

from core import rutas

# alcances de marcar_donde (menu de fila)
TIPO, CARPETA, ARBOL, UNIDAD = "tipo", "carpeta", "arbol", "unidad"
FUERA_DE_CARPETA, FUERA_DE_ARBOL = "fuera_de_carpeta", "fuera_de_arbol"
EN_CARPETA_CON_FUERA, EN_ARBOL_CON_FUERA = "en_carpeta_con_fuera", "en_arbol_con_fuera"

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


def marcar_donde(resultado, referencia, alcance, valor=True):
    """Marca (o desmarca) segun el alcance.

    `referencia` es un archivo para TIPO (cuenta su extension), una ruta de la unidad para
    UNIDAD y una carpeta para los demas. "Fuera ... con duplicado dentro": los del grupo que
    estan fuera de la carpeta (o de su arbol) si en el grupo hay alguno dentro; "en ... con
    fuera", al reves.
    """
    arbol = alcance in (ARBOL, FUERA_DE_ARBOL, EN_ARBOL_CON_FUERA)
    for grupo in resultado.grupos:
        if alcance == TIPO:
            tipo = ntpath.splitext(referencia)[1].lower()
            elegidos = [a for a in grupo if ntpath.splitext(a.ruta)[1].lower() == tipo]
        elif alcance == UNIDAD:
            elegidos = [a for a in grupo if rutas.unidad(a.ruta) == rutas.unidad(referencia)]
        else:
            dentro = [a for a in grupo if rutas.dentro(a.ruta, referencia, arbol)]
            fuera = [a for a in grupo if not rutas.dentro(a.ruta, referencia, arbol)]
            if alcance in (CARPETA, ARBOL):
                elegidos = dentro
            elif alcance in (FUERA_DE_CARPETA, FUERA_DE_ARBOL):
                elegidos = fuera if dentro else []
            else:
                elegidos = dentro if fuera else []
        marcar_estos(resultado, elegidos, valor)


def marcar_estos(resultado, archivos, valor=True):
    for a in archivos:
        resultado.marcar(a, valor)


def quitar(resultado, archivos):
    """Saca esos archivos de la lista (el disco no se toca) y, con ellos, los grupos que
    quedan con menos de dos: un archivo solo ya no es un duplicado."""
    fuera = {id(a) for a in archivos}
    grupos = ([a for a in grupo if id(a) not in fuera] for grupo in resultado.grupos)
    resultado.grupos = [g for g in grupos if len(g) > 1]


def ausentes(resultado):
    """Los archivos de la lista que ya no estan en el disco."""
    return [a for a in _todos(resultado) if not os.path.isfile(a.ruta)]


def marcas(resultado):
    """Foto de las marcas, para deshacer: pares (archivo, marcado)."""
    return [(a, a.marcado) for a in _todos(resultado)]


def restaurar(resultado, foto):
    """Devuelve las marcas de la foto a los archivos que siguen en la lista."""
    quedan = {id(a) for a in _todos(resultado)}
    for a, marcado in foto:
        if id(a) in quedan:
            resultado.marcar(a, marcado)


def _todos(resultado):
    return [a for grupo in resultado.grupos for a in grupo]
