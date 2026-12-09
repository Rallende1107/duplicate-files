"""Analisis de contenido exacto en Modo Regular (REQ-006) y marcas del resultado (REQ-007).

Cada archivo lleva el numero de su grupo, que no cambia aunque se quiten otros de la lista, y
si esta protegido: por su ruta de busqueda o por una orden del menu de fila (REQ-009).

Recorre las rutas incluidas, agrupa por tamano y confirma por contenido: hash del tramo
inicial y hash completo con el metodo elegido, o comparacion Byte-to-Byte. Un archivo o
carpeta que no se puede leer se anota en omitidos y se sigue.
"""

import ntpath
import os
import stat
import threading
import time
from collections import defaultdict
from dataclasses import dataclass, field

from core import carpetas as grupos_de_carpetas
from core import criterios as criterios_de_busqueda
from core import hashes
from core.criterios import SIN_CONDICION, Criterios
from core import rutas as reglas

CONSTRUYENDO = "Construyendo lista de archivos…"
COMPARANDO = "Comparando duplicados"
HASH_TRAMO = "Calculando hashes (%s parcial) %s"
HASH_COMPLETO = "Calculando hashes (%s) %s"
BYTE_A_BYTE = "Comparando duplicados (Byte-to-Byte)"
CARPETAS = "Comparando duplicados - Grupos de Carpetas"

_NO_SE_RECORRE = stat.FILE_ATTRIBUTE_HIDDEN | stat.FILE_ATTRIBUTE_SYSTEM


class _Cancelado(Exception):
    pass


class Control:
    """Pausa y cancelacion de un analisis; se usa desde otro hilo."""

    def __init__(self):
        self._sigue = threading.Event()
        self._sigue.set()
        self._cancelado = False
        self.pausado = 0.0          # segundos que el analisis paso detenido

    def pausar(self):
        self._sigue.clear()

    def reanudar(self):
        self._sigue.set()

    def cancelar(self):
        self._cancelado = True
        self._sigue.set()

    @property
    def cancelado(self):
        return self._cancelado

    def punto(self):
        """Entre archivos: espera mientras haya pausa y corta si se cancelo."""
        if not self._sigue.is_set():
            inicio = time.monotonic()
            self._sigue.wait()
            self.pausado += time.monotonic() - inicio
        if self._cancelado:
            raise _Cancelado


@dataclass
class Archivo:
    ruta: str
    tamano: int
    creado: float
    modificado: float
    protegido: bool
    marcado: bool = False
    hash: str = ""              # el completo; vacio con Byte-to-Byte
    grupo: int = 0              # numero del grupo desde 1; lo pone Resultado.numerar
    enlaces: int = 0            # enlaces duros, con "Contar Enlaces por archivos" (REQ-020)


@dataclass
class Resultado:
    archivos: int = 0
    carpetas: int = 0
    bytes: int = 0
    por_extension: dict = field(default_factory=dict)   # "PNG" ("" si no tiene) -> bytes
    grupos: list = field(default_factory=list)          # listas de dos o mas Archivo
    omitidos: list = field(default_factory=list)
    segundos: float = 0.0
    terminado: float = 0.0      # fecha y hora en que acabo (time.time)
    # carpeta recorrida (core.carpetas.clave) -> archivos analizados en ella, sin subcarpetas
    por_carpeta: dict = field(default_factory=dict)
    grupos_carpetas: list = field(default_factory=list)     # de core.carpetas (REQ-019)
    con_carpetas: bool = False      # se pidio "Buscar carpetas duplicadas"
    con_enlaces: bool = False       # se pidio "Contar Enlaces por archivos" (REQ-020)

    def __post_init__(self):
        self.numerar()

    def numerar(self):
        """Da a cada archivo el numero de su grupo; se hace una vez, al tener los grupos."""
        for n, grupo in enumerate(self.grupos, 1):
            for a in grupo:
                a.grupo = n

    @property
    def en_grupos(self):
        return sum(len(g) for g in self.grupos)

    @property
    def bytes_en_grupos(self):
        return sum(a.tamano for g in self.grupos for a in g)

    @property
    def originales(self):
        return len(self.grupos)

    @property
    def copias(self):
        return self.en_grupos - len(self.grupos)

    @property
    def restantes(self):
        return self.archivos - self.en_grupos

    @property
    def marcados(self):
        return sum(a.marcado for g in self.grupos for a in g)

    @property
    def bytes_marcados(self):
        return sum(a.tamano for g in self.grupos for a in g if a.marcado)

    def marcar(self, archivo, valor=True):
        """Marca o desmarca; un archivo protegido no se marca nunca."""
        archivo.marcado = bool(valor) and not archivo.protegido

    def proteger(self, carpeta, rutas, ordenes):
        """Recalcula la proteccion de los archivos de la carpeta y de sus subcarpetas."""
        for grupo in self.grupos:
            for a in grupo:
                if reglas.dentro(a.ruta, carpeta):
                    a.protegido = reglas.protegido(rutas, a.ruta, ordenes)
                    a.marcado = a.marcado and not a.protegido

    def tipos(self):
        """(extension, bytes) de mayor a menor tamano."""
        return sorted(self.por_extension.items(), key=lambda t: (-t[1], t[0]))


class _Fases:
    def __init__(self, progreso):
        self._progreso = progreso or (lambda *a: None)
        self._n = -1
        self._nombre = ""

    def nueva(self, nombre, hecho=None, total=None):
        self._n += 1
        self._nombre = nombre
        self._progreso(self._n, nombre, hecho, total)

    def avance(self, hecho, total):
        self._progreso(self._n, self._nombre, hecho, total)


def analizar(rutas, metodo, progreso=None, control=None, listado=None, ordenes=(),
             carpetas=False, criterios=None):
    """Grupos de archivos con el mismo contenido; None si se cancelo.

    `ordenes` son las carpetas protegidas y desprotegidas desde el menu (core.rutas). Con
    `carpetas` ("Buscar carpetas duplicadas", REQ-019) se agrupan tambien las carpetas.
    `criterios` (core.criterios, REQ-020): filtros, condiciones e "Ignorar contenido"; con
    este y sin ninguna condicion, ValueError(SIN_CONDICION).

    `progreso(indice, fase, hecho, total)` publica el avance (hecho y total son None en una
    fase sin contador). `listado(resultado)` recibe el recuento, todavia sin grupos, al
    terminar de construir la lista.
    """
    c = criterios or Criterios()
    if c.ignorar_contenido and not c.condiciones():
        raise ValueError(SIN_CONDICION)
    control = control or Control()
    fases = _Fases(progreso)
    inicio = time.monotonic()
    r = Resultado(con_enlaces=c.contar_enlaces)
    try:
        fases.nueva(CONSTRUYENDO)
        archivos, raices, identidad = _listar(rutas, control, r, ordenes, c)
        if listado:
            listado(r)
        candidatos = [a for a in archivos if a.tamano or not c.excluir_cero]
        if c.ignorar_contenido:
            conjuntos = [candidatos] if len(candidatos) > 1 else []
        else:
            porciones = defaultdict(list)
            for a in candidatos:
                porciones[a.tamano].append(a)
            conjuntos = [k for k in porciones.values() if len(k) > 1]
        if c.condiciones():
            conjuntos = criterios_de_busqueda.agrupar(conjuntos, raices.get, c)
        fases.nueva(COMPARANDO, len(archivos), len(archivos))
        if c.ignorar_contenido:
            pass
        elif conjuntos and metodo == "Byte-to-Byte":
            conjuntos = _byte_a_byte(conjuntos, fases, control, r.omitidos)
        elif conjuntos:
            for plantilla, limite in ((HASH_TRAMO, hashes.TRAMO), (HASH_COMPLETO, None)):
                candidatos = sum(len(c) for c in conjuntos)
                conjuntos = _por_hash(conjuntos, metodo, limite, plantilla, fases, control,
                                      r.omitidos)
                fases.nueva(COMPARANDO, candidatos, candidatos)
                if not conjuntos:
                    break
    except _Cancelado:
        return None
    conjuntos = [sorted(k, key=lambda a: ntpath.normcase(a.ruta)) for k in conjuntos]
    conjuntos = criterios_de_busqueda.descartar(
        conjuntos, c, identidad if c.contar_enlaces and c.excluir_enlazados else None)
    # los grupos de una carpeta van antes que los de sus subcarpetas (REQ-007 D-06)
    r.grupos = sorted(conjuntos, key=lambda g: ntpath.split(ntpath.normcase(g[0].ruta)))
    r.numerar()
    r.con_carpetas = carpetas
    if carpetas:
        fases.nueva(CARPETAS)
        r.grupos_carpetas = grupos_de_carpetas.grupos_de_carpetas(r)
        fases.avance(len(r.grupos_carpetas), len(r.grupos_carpetas))
    r.segundos = time.monotonic() - inicio - control.pausado
    r.terminado = time.time()
    return r


def _listar(rutas, control, r, ordenes=(), c=None):
    """Archivos de las rutas incluidas que pasan los filtros de busqueda; llena los recuentos
    y los omitidos de `r`. Tambien da la ruta de busqueda de cada archivo y, si se cuentan
    los enlaces, su identidad en disco (D-03)."""
    c = c or Criterios()
    entra = criterios_de_busqueda.filtro(c)
    archivos, vistas, raices, identidad = [], set(), {}, {}
    for ruta in rutas:
        if not ruta.incluida or not os.path.isdir(ruta.ruta):
            continue
        raiz = ntpath.normpath(ruta.ruta)
        pendientes = [raiz]
        while pendientes:
            control.punto()
            carpeta = pendientes.pop()
            clave = ntpath.normcase(carpeta)
            if clave in vistas:         # ya alcanzada por otra ruta
                continue
            try:
                with os.scandir(carpeta) as entradas:
                    entradas = sorted(entradas, key=lambda e: e.name.casefold())
            except OSError:
                r.omitidos.append(carpeta)
                continue
            vistas.add(clave)
            r.por_carpeta[clave] = 0
            protegida = reglas.protegido(rutas, ntpath.join(carpeta, "x"), ordenes)
            for e in entradas:
                try:
                    info = e.stat(follow_symlinks=False)
                    enlace = e.is_symlink() or e.is_junction()
                except OSError:
                    r.omitidos.append(e.path)
                    continue
                if stat.S_ISDIR(info.st_mode) or enlace:
                    if enlace or info.st_file_attributes & _NO_SE_RECORRE:
                        r.omitidos.append(e.path)
                    elif reglas.entra(rutas, ntpath.join(e.path, "x")):
                        pendientes.append(e.path)
                elif stat.S_ISREG(info.st_mode):
                    if not entra(e.path, info.st_size, info.st_mtime):
                        continue
                    archivo = Archivo(e.path, info.st_size,
                                      getattr(info, "st_birthtime", info.st_ctime),
                                      info.st_mtime, protegida)
                    if c.contar_enlaces:
                        try:        # scandir no da los enlaces en Windows: stat completo
                            completo = os.stat(e.path)
                            archivo.enlaces = completo.st_nlink
                            identidad[e.path] = (completo.st_dev, completo.st_ino)
                        except OSError:
                            pass
                    archivos.append(archivo)
                    raices[e.path] = raiz
                    r.por_carpeta[clave] += 1
                    extension = ntpath.splitext(e.name)[1][1:].upper()
                    r.por_extension[extension] = (r.por_extension.get(extension, 0)
                                                  + info.st_size)
                    r.bytes += info.st_size
    r.archivos = len(archivos)
    r.carpetas = len(vistas)
    return archivos, raices, identidad


def _por_hash(conjuntos, metodo, limite, plantilla, fases, control, omitidos):
    """Parte cada conjunto por el hash de sus archivos; una fase por unidad."""
    por_unidad = defaultdict(list)
    for c in conjuntos:
        for a in c:
            por_unidad[reglas.unidad(a.ruta)].append(a)
    valor = {}
    for unidad in sorted(por_unidad):
        lote = por_unidad[unidad]
        fases.nueva(plantilla % (metodo, unidad), 0, len(lote))
        for n, a in enumerate(lote, 1):
            control.punto()
            try:
                if os.path.getsize(a.ruta) != a.tamano:
                    raise OSError("cambio de tamano")
                valor[a.ruta] = hashes.hash_de_archivo(a.ruta, metodo, limite)
                if limite is None:
                    a.hash = valor[a.ruta]
            except OSError:
                omitidos.append(a.ruta)
            fases.avance(n, len(lote))
    partidos = []
    for c in conjuntos:
        iguales = defaultdict(list)
        for a in c:
            if a.ruta in valor:
                iguales[valor[a.ruta]].append(a)
        partidos += [g for g in iguales.values() if len(g) > 1]
    return partidos


def _byte_a_byte(conjuntos, fases, control, omitidos):
    """Parte cada conjunto comparando cada archivo con uno de cada clase ya formada."""
    total = sum(len(c) for c in conjuntos)
    fases.nueva(BYTE_A_BYTE, 0, total)
    hechos, partidos = 0, []
    for c in conjuntos:
        clases = []
        for a in c:
            control.punto()
            try:
                clase = next((k for k in clases if _iguales(k[0].ruta, a.ruta)), None)
                if clase is None:
                    clases.append([a])
                else:
                    clase.append(a)
            except OSError:
                omitidos.append(a.ruta)
            hechos += 1
            fases.avance(hechos, total)
        partidos += [k for k in clases if len(k) > 1]
    return partidos


def _iguales(una, otra):
    with open(una, "rb") as f, open(otra, "rb") as g:
        while True:
            bloque = f.read(hashes.BLOQUE)
            if bloque != g.read(hashes.BLOQUE):
                return False
            if not bloque:
                return True
