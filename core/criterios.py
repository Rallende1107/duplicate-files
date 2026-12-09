"""Mas opciones de busqueda, Filtros de busqueda e Ignorar contenido (REQ-020).

Los criterios son datos (se guardan en ajustes.json, clave "criterios"); aqui se decide que
archivos entran al analisis (filtros) y que condiciones, ademas del contenido, tienen que
cumplir dos archivos para ser duplicados (clave de agrupacion y nombre similar).
"""

import ntpath
import re
import time
from dataclasses import asdict, dataclass, fields

TODAS, DESDE_ARRIBA, DESDE_RAIZ = "todas", "desde_arriba", "desde_raiz"     # D-05
UNIDADES = ("B", "KB", "MB", "GB")
SIN_CONDICION = ("Con «Ignorar contenido» marque al menos un criterio en Más opciones de "
                 "búsqueda.")
# " - Copy", " - copia", con o sin " (2)", como los anade Windows al copiar
_COPIA = re.compile(r" - (copy|copia)( \(\d+\))?$", re.IGNORECASE)


@dataclass
class Criterios:
    """Los valores por defecto son los de 02."""
    ignorar_contenido: bool = False
    # Mas opciones de busqueda
    mismo_nombre: bool = False
    misma_extension: bool = False
    nombre_similar: bool = False
    ignorar_copia: bool = True
    misma_creacion: bool = False
    solo_dia_creacion: bool = False
    misma_modificacion: bool = False
    solo_dia_modificacion: bool = False
    misma_unidad: bool = False
    mismas_carpetas: bool = False
    modo_carpetas: str = TODAS
    profundidad: int = 1
    ignorar_misma_carpeta: bool = False
    mayusculas: bool = False
    tolerancia: int = 3
    # Filtros de busqueda (D-01)
    todas_las_extensiones: bool = True
    incluir: str = ""               # "jpg;png", sin punto
    excluir: str = ""
    cualquier_tamano: bool = True
    minimo: str = ""                # vacio = sin limite
    unidad_minimo: str = "KB"
    maximo: str = ""
    unidad_maximo: str = "MB"
    excluir_cero: bool = False
    cualquier_fecha: bool = True
    desde: str = ""                 # AAAA-MM-DD, de modificacion; vacio = sin limite
    hasta: str = ""
    contar_enlaces: bool = False    # D-03
    excluir_enlazados: bool = False

    def condiciones(self):
        """Hay al menos una condicion de agrupacion (D-04)."""
        return any((self.mismo_nombre, self.misma_extension, self.nombre_similar,
                    self.misma_creacion, self.misma_modificacion, self.misma_unidad,
                    self.mismas_carpetas))

    def guardable(self):
        return asdict(self)


def desde_ajustes(datos):
    """Lo guardado en ajustes.json; lo ausente o mal formado vale lo de 02."""
    c = Criterios()
    if not isinstance(datos, dict):
        return c
    for campo in fields(Criterios):
        valor = datos.get(campo.name)
        if type(valor) is type(getattr(c, campo.name)):
            setattr(c, campo.name, valor)
    if c.modo_carpetas not in (TODAS, DESDE_ARRIBA, DESDE_RAIZ):
        c.modo_carpetas = TODAS
    for nombre in ("unidad_minimo", "unidad_maximo"):
        if getattr(c, nombre) not in UNIDADES:
            setattr(c, nombre, Criterios.__dataclass_fields__[nombre].default)
    c.profundidad = max(1, c.profundidad)
    c.tolerancia = max(0, c.tolerancia)
    return c


# ---- filtros: que archivos entran al analisis ----

def _extensiones(texto):
    return {e.strip().lstrip(".").casefold() for e in texto.split(";") if e.strip()}


def _bytes(texto, unidad):
    try:
        return float(texto.replace(",", ".")) * 1024 ** UNIDADES.index(unidad)
    except ValueError:
        return None


def _dia(texto):
    try:
        return time.strptime(texto, "%Y-%m-%d")[:3]
    except ValueError:
        return None


def filtro(c):
    """(ruta, tamano, modificado) -> si el archivo entra al analisis."""
    incluir = set() if c.todas_las_extensiones else _extensiones(c.incluir)
    excluir = set() if c.todas_las_extensiones else _extensiones(c.excluir)
    minimo = None if c.cualquier_tamano else _bytes(c.minimo, c.unidad_minimo)
    maximo = None if c.cualquier_tamano else _bytes(c.maximo, c.unidad_maximo)
    desde = None if c.cualquier_fecha else _dia(c.desde)
    hasta = None if c.cualquier_fecha else _dia(c.hasta)

    def entra(ruta, tamano, modificado):
        extension = ntpath.splitext(ruta)[1][1:].casefold()
        if (incluir and extension not in incluir) or extension in excluir:
            return False
        if (minimo is not None and tamano < minimo) or (maximo is not None and tamano > maximo):
            return False
        dia = time.localtime(modificado)[:3]
        return not ((desde and dia < desde) or (hasta and dia > hasta))
    return entra


# ---- condiciones: que tienen que compartir dos duplicados ----

def nombre_base(ruta, c):
    """Nombre sin extension; sin " - Copy" si se pide; en minusculas salvo "Distinguir"."""
    nombre = ntpath.splitext(ntpath.basename(ruta))[0]
    if c.ignorar_copia and (c.mismo_nombre or c.nombre_similar):
        while _COPIA.search(nombre):
            nombre = _COPIA.sub("", nombre)
    return nombre if c.mayusculas else nombre.casefold()


def _texto(valor, c):
    return valor if c.mayusculas else valor.casefold()


def _fecha(instante, solo_dia):
    return time.localtime(instante)[:3] if solo_dia else int(instante)


def carpetas_de(ruta, raiz, c):
    """D-05: cadena entera sin la unidad / las N mas cercanas / relativa a la ruta de busqueda."""
    carpeta = ntpath.dirname(ruta).rstrip("\\")
    if c.modo_carpetas == DESDE_RAIZ and raiz:
        carpeta = ntpath.relpath(carpeta, raiz) if carpeta.casefold() != raiz.casefold() else ""
    else:
        carpeta = ntpath.splitdrive(carpeta)[1]
        if c.modo_carpetas == DESDE_ARRIBA:
            carpeta = "\\".join(carpeta.strip("\\").split("\\")[-c.profundidad:])
    return _texto(carpeta.strip("\\"), c)


def clave(archivo, raiz, c):
    """Lo que tienen que compartir dos archivos, salvo el nombre similar."""
    partes = []
    if c.mismo_nombre:
        partes.append(nombre_base(archivo.ruta, c))
    if c.misma_extension:
        partes.append(_texto(ntpath.splitext(archivo.ruta)[1], c))
    if c.misma_creacion:
        partes.append(_fecha(archivo.creado, c.solo_dia_creacion))
    if c.misma_modificacion:
        partes.append(_fecha(archivo.modificado, c.solo_dia_modificacion))
    if c.misma_unidad:
        partes.append(ntpath.splitdrive(archivo.ruta)[0].upper())
    if c.mismas_carpetas:
        partes.append(carpetas_de(archivo.ruta, raiz, c))
    return tuple(partes)


def distancia(a, b):
    """Distancia de edicion (Levenshtein)."""
    if len(a) < len(b):
        a, b = b, a
    anterior = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        actual = [i]
        for j, y in enumerate(b, 1):
            actual.append(min(anterior[j] + 1, actual[j - 1] + 1, anterior[j - 1] + (x != y)))
        anterior = actual
    return anterior[-1]


def similares(archivos, c):
    """D-02: cada archivo entra en el primer conjunto cuyo primer nombre este a distancia
    <= tolerancia; si no, abre uno."""
    conjuntos = []
    for a in archivos:
        nombre = nombre_base(a.ruta, c)
        destino = next((k for k in conjuntos if distancia(k[0], nombre) <= c.tolerancia), None)
        if destino:
            destino[1].append(a)
        else:
            conjuntos.append((nombre, [a]))
    return [k[1] for k in conjuntos]


def agrupar(conjuntos, raiz_de, c):
    """Parte cada conjunto por las condiciones marcadas; quedan los de dos o mas."""
    partidos = []
    for conjunto in conjuntos:
        por_clave = {}
        for a in conjunto:
            por_clave.setdefault(clave(a, raiz_de(a.ruta), c), []).append(a)
        for parte in por_clave.values():
            partes = similares(parte, c) if c.nombre_similar else [parte]
            partidos += [p for p in partes if len(p) > 1]
    return partidos


def descartar(grupos, c, identidad=None):
    """Con "Excluir enlazados" (D-03) queda una ruta por archivo en disco (`identidad`: ruta
    -> id); con "Ignorar grupos..." se quitan los grupos de una sola carpeta. Quedan los de
    dos o mas."""
    quedan = []
    for g in grupos:
        if identidad is not None:
            vistos, unicos = set(), []
            for a in g:
                if identidad.get(a.ruta, a.ruta) not in vistos:
                    vistos.add(identidad.get(a.ruta, a.ruta))
                    unicos.append(a)
            g = unicos
        if c.ignorar_misma_carpeta and len({ntpath.dirname(a.ruta).casefold() for a in g}) == 1:
            continue
        if len(g) > 1:
            quedan.append(g)
    return quedan
