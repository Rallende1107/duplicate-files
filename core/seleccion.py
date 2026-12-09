"""Que archivos se marcan de una vez: Asistente de Seleccion (REQ-008) y menu de fila
(REQ-009), y que filas se quitan de la lista.

Las marcas viven en el Resultado (core.analisis). Un protegido no se marca nunca. Lo
observado en DCP esta en SPEC 12.12 y 12.14.
"""

import ntpath
import os
import re
from collections import defaultdict

from core import filtros, rutas

# alcances de marcar_donde (menu de fila)
TIPO, CARPETA, ARBOL, UNIDAD = "tipo", "carpeta", "arbol", "unidad"
FUERA_DE_CARPETA, FUERA_DE_ARBOL = "fuera_de_carpeta", "fuera_de_arbol"
EN_CARPETA_CON_FUERA, EN_ARBOL_CON_FUERA = "en_carpeta_con_fuera", "en_arbol_con_fuera"

TODOS_MENOS_UNO = "todos_menos_uno"     # se conserva uno por grupo
SOLO_UNO = "solo_uno"                   # se marca uno por grupo
POR_CARPETA = "por_carpeta"             # todos menos uno, por carpeta dentro del grupo
POR_CONJUNTOS = "por_conjuntos"         # todos los conjuntos que dan las reglas menos uno

# columnas de las reglas 6 y 7 y del patron de texto (REQ-013); "Enlaces", solo si el
# analisis los conto (REQ-020 D-03)
NOMBRE, RUTA, UNIDAD, TAMANO, CREADO, MODIFICADO, TIPO_DE_ARCHIVO, HASH, ENLACES = (
    "nombre", "ruta", "unidad", "tamano", "creado", "modificado", "tipo", "hash", "enlaces")
_NUMERICAS = {TAMANO: "tamano", CREADO: "creado", MODIFICADO: "modificado",
              ENLACES: "enlaces"}


def _nombre(a):
    return ntpath.basename(a.ruta)


def _carpeta(a):
    return ntpath.dirname(a.ruta).rstrip("\\").lower()


def texto_de(a, columna):
    """Lo que dice la columna; la lista lo escribe a su manera (fechas, tamanos, tipo) y lo
    pasa como `texto_de` a por_grupo y por_patron."""
    if columna == NOMBRE:
        return _nombre(a)
    if columna == RUTA:
        return ntpath.dirname(a.ruta).rstrip("\\") + "\\"
    if columna == UNIDAD:
        return rutas.unidad(a.ruta)
    if columna == TIPO_DE_ARCHIVO:
        return ntpath.splitext(a.ruta)[1].lower()
    if columna == HASH:
        return a.hash
    return str(getattr(a, _NUMERICAS[columna]))


class _AlReves:
    """Invierte el orden de un valor que no se puede negar (un texto)."""

    def __init__(self, valor):
        self.valor = valor

    def __lt__(self, otro):
        return otro.valor < self.valor

    def __eq__(self, otro):
        return self.valor == otro.valor


def _profundidad(a):
    """Cuantas carpetas hay en la ruta (D-04)."""
    return ntpath.dirname(a.ruta).rstrip("\\").count("\\")


def _de_columna(a, columna, leer):
    """Las fechas y el tamano se comparan por su valor; lo demas, por el texto sin
    mayusculas. Lo vacio es lo menor (D-04)."""
    if columna in _NUMERICAS:
        return getattr(a, _NUMERICAS[columna])
    return leer(a, columna).casefold()


# clave de regla -> valor del archivo; el menor es el que mas se prefiere marcar.
# Cada funcion recibe el archivo, el texto de la regla, su columna y como leer la columna.
_VALOR = {
    "modificacion_antigua": lambda a, t, c, leer: a.modificado,
    "modificacion_reciente": lambda a, t, c, leer: -a.modificado,
    "creacion_antigua": lambda a, t, c, leer: a.creado,
    "creacion_reciente": lambda a, t, c, leer: -a.creado,
    "pequenos": lambda a, t, c, leer: a.tamano,
    "grandes": lambda a, t, c, leer: -a.tamano,
    "nombre_largo": lambda a, t, c, leer: -len(_nombre(a)),
    "nombre_corto": lambda a, t, c, leer: len(_nombre(a)),
    "ruta_larga": lambda a, t, c, leer: -len(_carpeta(a)),
    "ruta_corta": lambda a, t, c, leer: len(_carpeta(a)),
    "profundidad_mayor": lambda a, t, c, leer: -_profundidad(a),
    "profundidad_menor": lambda a, t, c, leer: _profundidad(a),
    "menor": lambda a, t, c, leer: _de_columna(a, c, leer),
    "mayor": lambda a, t, c, leer: _AlReves(_de_columna(a, c, leer)),
    "contiene": lambda a, t, c, leer: t.casefold() not in leer(a, c).casefold(),
    "no_contiene": lambda a, t, c, leer: t.casefold() in leer(a, c).casefold(),
    "empieza": lambda a, t, c, leer: not leer(a, c).casefold().startswith(t.casefold()),
}
_CON_TEXTO = ("contiene", "no_contiene", "empieza")


def _reglas(reglas):
    """Pares (clave, texto) o ternas (clave, texto, columna); sin columna, el nombre. Las de
    texto con el texto vacio no cuentan."""
    ternas = [(r[0], r[1], r[2] if len(r) > 2 else NOMBRE) for r in reglas]
    return [r for r in ternas if r[1] or r[0] not in _CON_TEXTO]


def _clave(reglas, leer):
    return lambda a: tuple(_VALOR[c](a, t, col, leer) for c, t, col in reglas)


def _preferencia(archivos, reglas, leer):
    """Los archivos del mas al menos preferido para marcar; los empates, en su orden."""
    return sorted(archivos, key=_clave(reglas, leer))


def _aplicar(resultado, archivos, estrategia, reglas, leer):
    libres = [a for a in archivos if not a.protegido]
    if len(archivos) < 2 or not libres:
        return
    if estrategia == POR_CONJUNTOS:
        _por_conjuntos(resultado, libres, reglas, leer)
        return
    orden = _preferencia(libres, reglas, leer)
    if estrategia == SOLO_UNO:
        marcar = orden[:1]
    elif len(libres) < len(archivos):       # hay un protegido: ese es el que se conserva
        marcar = libres
    else:                                   # se conserva el menos preferido; empate, el ultimo
        marcar = orden[:-1]
    for a in marcar:
        resultado.marcar(a)


def _por_conjuntos(resultado, archivos, reglas, leer):
    """Parte los archivos por el resultado de las reglas y marca todos los conjuntos menos el
    que menos se prefiere marcar. Sin reglas, o si todos empatan, no marca nada (20s, 20t)."""
    if not reglas:
        return
    clave = _clave(reglas, leer)
    conjuntos = []
    for a in _preferencia(archivos, reglas, leer):
        if conjuntos and clave(conjuntos[-1][0]) == clave(a):
            conjuntos[-1].append(a)
        else:
            conjuntos.append([a])
    for conjunto in conjuntos[:-1]:
        marcar_estos(resultado, conjunto)


def por_grupo(resultado, estrategia, reglas=(), dejar_marcas=False, texto_de=texto_de):
    """Marca segun la estrategia. `reglas`: (clave, texto[, columna]) por orden de
    preferencia; `texto_de(archivo, columna)` lee la columna como la muestra la lista.

    Con `dejar_marcas` las marcas que hay se quedan y la estrategia se aplica a los archivos
    sin marcar de cada grupo; sin el, se parte de cero.
    """
    reglas = _reglas(reglas)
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
            _aplicar(resultado, archivos, estrategia, reglas, texto_de)


def por_patron(resultado, leer, patron, mayusculas=False, completa=False, regular=False,
               valor=True, dejar_marcas=False):
    """"Seleccionar por patron de texto" (REQ-013 CAMBIO-02): marca (o desmarca) los archivos
    cuya columna, `leer(archivo)`, cumple el patron, aunque sea el grupo entero. Sin
    `dejar_marcas`, "Marcar" sustituye las marcas que habia. Un patron vacio o una expresion
    regular mal escrita no hacen nada."""
    cumple = condicion(patron, mayusculas, completa, regular)
    if cumple is None:
        return
    if valor and not dejar_marcas:
        desmarcar_todo(resultado)
    marcar_estos(resultado, [a for a in _todos(resultado) if cumple(leer(a))], valor)


def condicion(patron, mayusculas=False, completa=False, regular=False):
    """texto -> si cumple el patron; None si el patron esta vacio o la expresion regular
    esta mal escrita. Tambien la usa core.carpetas (REQ-019 D-05)."""
    if not patron:
        return None
    if regular:
        try:
            expresion = re.compile(patron, 0 if mayusculas else re.IGNORECASE)
        except re.error:
            return None
        return lambda texto: expresion.search(texto) is not None
    return lambda texto: filtros.coincide(texto, patron, mayusculas, completa)


def por_ubicacion(resultado, carpeta, subcarpetas=True, afuera=True, conservar=True):
    """"Seleccionar por ubicacion" (REQ-013 CAMBIO-03), grupo a grupo, si hay archivos dentro
    y fuera de la carpeta. `afuera` ("Marca afuera"): marca los de fuera y, con `conservar`,
    desmarca los de dentro; si no ("Marcar"), al reves. Sin `subcarpetas` los de una
    subcarpeta cuentan como fuera (D-04). Las demas marcas se dejan."""
    if not carpeta:
        return
    for grupo in resultado.grupos:
        dentro = [a for a in grupo if rutas.dentro(a.ruta, carpeta, subcarpetas)]
        fuera = [a for a in grupo if not rutas.dentro(a.ruta, carpeta, subcarpetas)]
        if dentro and fuera:
            marcar, quedan = (fuera, dentro) if afuera else (dentro, fuera)
            marcar_estos(resultado, marcar)
            if conservar:
                marcar_estos(resultado, quedan, False)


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
