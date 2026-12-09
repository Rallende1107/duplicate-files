"""Carpetas duplicadas (REQ-019): que carpetas forman grupo y como se marcan.

Dos o mas carpetas son duplicadas si tienen los mismos archivos analizados, con la misma ruta
relativa y el mismo contenido, subcarpetas incluidas, y ninguno mas (D-01). Los archivos que
no entraron en el analisis no cuentan. Un grupo con todas sus carpetas dentro de carpetas de
otro grupo no se muestra; si solo algunas lo estan, esas son "contenidas" y van en cursiva
gris (D-02).

Las marcas siguen en los archivos (Archivo.marcado): marcar una carpeta marca sus archivos y
la lista de archivos duplicados lo refleja, y al reves (D-04).
"""

import math
import ntpath
from collections import defaultdict
from dataclasses import dataclass, field

POR_PAGINA = 100            # grupos por pagina del paginador (D-03)
# reglas del Asistente reducido: las de la ruta del de archivos (REQ-008)
_VALOR = {"ruta_larga": lambda c: -len(c.ruta), "ruta_corta": lambda c: len(c.ruta),
          "profundidad_mayor": lambda c: -c.ruta.count("\\"),
          "profundidad_menor": lambda c: c.ruta.count("\\")}


@dataclass(eq=False)
class Carpeta:
    ruta: str
    archivos: list = field(default_factory=list)       # Archivo de la carpeta y subcarpetas
    subcarpetas: list = field(default_factory=list)    # (ruta, tamano) de las de debajo
    contenida: bool = False     # dentro de una carpeta de otro grupo: cursiva gris (D-02)
    grupo: int = 0              # numero del grupo mostrado, desde 1

    @property
    def tamano(self):
        return sum(a.tamano for a in self.archivos)

    @property
    def marcada(self):
        return bool(self.archivos) and all(a.marcado for a in self.archivos)

    @property
    def protegida(self):
        return any(a.protegido for a in self.archivos)


def clave(ruta):
    return ntpath.normcase(ntpath.normpath(ruta))


def _padre(clave_):
    padre = ntpath.dirname(clave_)
    return None if padre == clave_ else padre


def grupos_de_carpetas(resultado):
    """Los grupos que se muestran, del mas grande al mas pequeno; cada uno, una lista de
    Carpeta por ruta. `resultado.por_carpeta` dice cuantos archivos se analizaron en cada
    carpeta recorrida (sin contar subcarpetas)."""
    analizadas = getattr(resultado, "por_carpeta", None) if resultado else None
    if not analizadas:
        return []
    total = defaultdict(int)            # archivos analizados en la carpeta y por debajo
    for c, n in analizadas.items():
        while n and c in analizadas:
            total[c] += n
            c = _padre(c)
    firmas, archivos, nombres = defaultdict(list), defaultdict(list), {}
    for grupo in resultado.grupos:
        for a in grupo:
            carpeta = ntpath.dirname(a.ruta)
            while carpeta is not None and clave(carpeta) in analizadas:
                k = clave(carpeta)
                nombres.setdefault(k, carpeta)
                relativa = ntpath.normcase(a.ruta[len(carpeta):].lstrip("\\"))
                firmas[k].append((relativa, a.grupo))
                archivos[k].append(a)
                padre = ntpath.dirname(carpeta)
                carpeta = None if padre == carpeta else padre
    iguales = defaultdict(list)
    for k, firma in firmas.items():
        if len(firma) == total[k]:      # todos sus archivos analizados tienen duplicado
            iguales[tuple(sorted(firma))].append(k)
    grupos = [sorted(ks) for ks in iguales.values() if len(ks) > 1]
    en_grupos = {k for g in grupos for k in g}

    def contenida(k):
        padre = _padre(k)
        while padre is not None:
            if padre in en_grupos:
                return True
            padre = _padre(padre)
        return False

    mostrados = []
    for ks in grupos:
        dentro = [contenida(k) for k in ks]
        if all(dentro):
            continue
        mostrados.append([Carpeta(nombres[k], archivos[k], _subcarpetas(nombres[k], archivos[k]),
                                  d) for k, d in zip(ks, dentro)])
    mostrados.sort(key=lambda g: (-sum(c.tamano for c in g), clave(g[0].ruta)))
    for n, g in enumerate(mostrados, 1):
        for c in g:
            c.grupo = n
    return mostrados


def _subcarpetas(ruta, archivos):
    """Las subcarpetas directas que tienen archivos, con su tamano."""
    tamanos, nombres = defaultdict(int), {}
    for a in archivos:
        relativa = a.ruta[len(ruta):].lstrip("\\")
        if "\\" in relativa:
            primera = relativa.split("\\", 1)[0]
            tamanos[primera.casefold()] += a.tamano
            nombres.setdefault(primera.casefold(), primera)
    return [(ntpath.join(ruta, nombres[k]), tamanos[k]) for k in sorted(tamanos)]


def tamano(grupo):
    return sum(c.tamano for c in grupo)


def paginas(grupos):
    return max(1, math.ceil(len(grupos) / POR_PAGINA))


def pagina(grupos, n):
    """Los grupos de la pagina n, desde 1."""
    return grupos[(n - 1) * POR_PAGINA:n * POR_PAGINA]


def recuento(grupos):
    """(carpetas, archivos) marcados: cada carpeta marcada cuenta con sus subcarpetas que
    tienen archivos (SPEC 12.3: "3 carpeta(s)" con una sola carpeta marcada en el arbol)."""
    carpetas, archivos = set(), {}
    for g in grupos:
        for c in g:
            if c.marcada:
                for a in c.archivos:
                    carpetas.add(clave(ntpath.dirname(a.ruta)))
                    archivos[id(a)] = a
    return len(carpetas), list(archivos.values())


def marcar(resultado, carpeta, valor=True):
    """Marca o desmarca todos sus archivos; una carpeta protegida (o con archivos
    protegidos) no se marca. Devuelve si se hizo."""
    if valor and carpeta.protegida:
        return False
    for a in carpeta.archivos:
        resultado.marcar(a, valor)
    return True


def alternar(resultado, carpeta):
    return marcar(resultado, carpeta, not carpeta.marcada)


def desmarcar_todo(resultado, grupos):
    for g in grupos:
        for c in g:
            marcar(resultado, c, False)


def invertir(resultado, grupos):
    antes = [(c, c.marcada) for g in grupos for c in g]
    for c, marcada in antes:
        marcar(resultado, c, not marcada)


def por_grupo(resultado, grupos, reglas=(), dejar_marcas=False):
    """"Todas las carpetas menos una en cada grupo": se conserva la menos preferida por las
    reglas (claves de _VALOR) o, si empatan, la ultima; si hay una protegida, esa (como el
    Asistente de archivos, REQ-008)."""
    reglas = [r for r in reglas if r in _VALOR]
    if not dejar_marcas:
        desmarcar_todo(resultado, grupos)
    for g in grupos:
        sin_marcar = [c for c in g if not c.marcada]
        libres = [c for c in sin_marcar if not c.protegida]
        if len(sin_marcar) < 2 or not libres:
            continue
        if len(libres) < len(sin_marcar):
            elegidas = libres
        else:
            elegidas = sorted(libres, key=lambda c: tuple(_VALOR[r](c) for r in reglas))[:-1]
        for c in elegidas:
            marcar(resultado, c)


def por_patron(resultado, grupos, patron, mayusculas=False, completa=False, regular=False,
               valor=True, dejar_marcas=False):
    """"Seleccionar por patron de texto" sobre la ruta de la carpeta (D-05), como REQ-013."""
    from core import seleccion          # aqui: core.analisis importa este modulo
    cumple = seleccion.condicion(patron, mayusculas, completa, regular)
    if cumple is None:
        return
    if valor and not dejar_marcas:
        desmarcar_todo(resultado, grupos)
    for g in grupos:
        for c in g:
            if cumple(c.ruta):
                marcar(resultado, c, valor)
