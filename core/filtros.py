"""Filtros de la lista de duplicados (REQ-010): que filas se ven, sin quitarlas del resultado.

Lo observado en DCP esta en SPEC 12.15: una fila se ve si cumple todos los filtros activos;
los de marcas son excluyentes entre si, igual que los ajustes predefinidos.
"""

import fnmatch
import ntpath
from dataclasses import dataclass, fields

from core import rutas
from core.analisis import Resultado

# filtros de marcas: se usa uno a la vez
MARCADO, NO_MARCADO = "marcado", "no_marcado"
GRUPO_CON_MARCAS, GRUPO_SIN_MARCAS = "grupo_con_marcas", "grupo_sin_marcas"
GRUPO_ALGUNOS, GRUPO_TODOS = "grupo_algunos", "grupo_todos"
PROTEGIDO = "protegido"

# ajustes predefinidos de Opciones (SPEC 12.15); fijos hasta REQ-031
PREDEFINIDOS = {
    "Documentos": "*.doc*;*.xls*;*.ppt*;*.mdb;*.accdb;*.pdf;*.txt;*.odt;*.ods",
    "Imágenes": "*.bmp;*.jp*g;*.gif;*.tif*;*.png;*.pcx;*.tga;*.ico;*.heic;*.webp;*.jfif;*.jxr;"
                "*.avif",
    "Imágenes- (RAW)": "*.raw;*.cr2;*.cr3;*.nef;*.dng;*.arw;*.crw;*.kdc;*.mos;*.srw;*.orf;*.raf;"
                       "*.rw2;*.x3f;*.3fr;*.mrw;*.dcr;*.erf;*.mef;*.pef;*.sr2;*.iiq;*.psd",
    "Audio / Música": "*.mp3;*.ogg;*.wma;*.wav;*.ape;*.flac;*.m4p;*.m4a;*.aac",
    "Vídeo": "*.mov;*.avi;*.mp4;*.mpg;*.mpeg;*.wmv;*.flv;*.3gp;*.asf;*.3g2;*.webm;*.mkv;*.vob;"
             "*.m4v;*.mts;*.sec;*.ts",
    "Todo": "*",
}


@dataclass
class Filtros:
    """Los filtros activos; None es inactivo. Los rangos son (minimo, maximo), incluidos."""
    marcas: str = None
    grupos_archivos: tuple = None
    grupos_tamano: tuple = None         # bytes que suma el grupo
    tamano_archivo: tuple = None        # bytes de cada archivo
    predefinido: str = None             # clave de PREDEFINIDOS
    seleccion: frozenset = None         # id() de los archivos seleccionados al activarlo
    ruta: tuple = None                  # (carpeta, con subcarpetas)
    grupo: int = None
    tipo: str = None                    # extension con punto, en minusculas
    texto: tuple = None                 # "Usar como filtro" (REQ-011): (texto, id() que coinciden)
    grupos_enteros: bool = False        # "Mostrar todos los archivos de los grupos filtrados"

    def activos(self):
        """Cuantos filtros hay activos; "Mostrar todos..." es un modo, no cuenta."""
        return sum(getattr(self, f.name) is not None for f in fields(self)
                   if f.name != "grupos_enteros")


def _en(rango, valor):
    return rango[0] <= valor <= rango[1]


def _pasa_marcas(clave, a, grupo):
    marcados = sum(x.marcado for x in grupo)
    return {MARCADO: a.marcado, NO_MARCADO: not a.marcado,
            GRUPO_CON_MARCAS: marcados > 0, GRUPO_SIN_MARCAS: marcados == 0,
            GRUPO_ALGUNOS: 0 < marcados < len(grupo), GRUPO_TODOS: marcados == len(grupo),
            PROTEGIDO: a.protegido}[clave]


def _pasa(f, a, grupo):
    nombre = ntpath.basename(a.ruta).lower()
    return all((
        f.marcas is None or _pasa_marcas(f.marcas, a, grupo),
        f.grupos_archivos is None or _en(f.grupos_archivos, len(grupo)),
        f.grupos_tamano is None or _en(f.grupos_tamano, sum(x.tamano for x in grupo)),
        f.tamano_archivo is None or _en(f.tamano_archivo, a.tamano),
        f.predefinido is None or any(fnmatch.fnmatchcase(nombre, p.lower())
                                     for p in PREDEFINIDOS[f.predefinido].split(";")),
        f.seleccion is None or id(a) in f.seleccion,
        f.ruta is None or rutas.dentro(a.ruta, f.ruta[0], f.ruta[1]),
        f.grupo is None or a.grupo == f.grupo,
        f.tipo is None or ntpath.splitext(nombre)[1] == f.tipo,
        f.texto is None or id(a) in f.texto[1],
    ))


def coincide(texto, buscado, mayusculas=False, completa=False):
    """La busqueda del panel (REQ-011, SPEC 12.16): por defecto dentro del texto y sin
    distinguir mayusculas; "completa" exige la columna entera."""
    if not mayusculas:
        texto, buscado = texto.casefold(), buscado.casefold()
    return texto == buscado if completa else buscado in texto


def visibles(resultado, f):
    """Los archivos que se ven, en el orden de la lista."""
    filas = []
    for grupo in resultado.grupos:
        pasan = [a for a in grupo if _pasa(f, a, grupo)]
        filas += grupo if pasan and f.grupos_enteros else pasan
    return filas


def vista(resultado, archivos):
    """Un Resultado con los mismos archivos y solo los de `archivos`, para marcar dentro de lo
    filtrado. No renumera los grupos."""
    quedan = {id(a) for a in archivos}
    v = Resultado()
    v.grupos = [g for g in ([a for a in grupo if id(a) in quedan] for grupo in resultado.grupos)
                if g]
    return v
