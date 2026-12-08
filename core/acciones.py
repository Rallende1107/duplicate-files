"""Acciones sobre los archivos marcados (REQ-014): el unico punto que borra del disco.

Que se elimina lo decide `preparar` (protegidos fuera; con "Proteccion", nunca un grupo
entero, D-02). `eliminar` corre en un hilo de trabajo: no toca el resultado, devuelve los
eliminados para que la interfaz los quite de la lista desde el hilo principal.

Borrado (D-03): con la Papelera, siempre el shell de Windows; sin ella, el shell borra de
forma permanente o, sin shell, se borra directo. Nunca hay dialogos de Windows: la
confirmacion es la del programa (D-01).
"""

import ctypes
import ntpath
import os
from ctypes import wintypes
from dataclasses import dataclass, field

from core import formato
from core import rutas as reglas

# casillas de "Eliminar archivos", todas marcadas por defecto (10); en ajustes.json, "eliminar"
OPCIONES = ("papelera", "shell", "saltar", "carpetas_vacias", "proteccion")

_TOLERANCIA = 0.001        # segundos: la fecha guardada y la leida son el mismo float


def opciones_de_ajustes(valor):
    """Las cinco casillas guardadas; lo que falta o no se entiende vale marcada (D-04)."""
    valor = valor if isinstance(valor, dict) else {}
    return {k: valor.get(k) is not False for k in OPCIONES}


def preparar(resultado, proteccion=True):
    """(a eliminar, conservados por "Proteccion"), en el orden de la lista.

    Un protegido no se elimina nunca. Con `proteccion`, en un grupo con todos sus archivos
    marcados se conserva el primero (D-02).
    """
    eliminar, conservados = [], []
    for grupo in resultado.grupos if resultado else ():
        marcados = [a for a in grupo if a.marcado and not a.protegido]
        if proteccion and marcados and len(marcados) == len(grupo):
            conservados.append(marcados.pop(0))
        eliminar += marcados
    return eliminar, conservados


@dataclass
class Informe:
    eliminados: list = field(default_factory=list)     # Archivo
    saltados: list = field(default_factory=list)       # (ruta, motivo)
    carpetas: list = field(default_factory=list)       # carpetas vacias eliminadas
    detenido: str = ""      # motivo del fallo duro; vacio si no hubo
    cancelado: bool = False

    @property
    def bytes(self):
        return sum(a.tamano for a in self.eliminados)


def eliminar(archivos, opciones, raices=(), registro=None, control=None, conservados=(),
             borrar=None):
    """Elimina `archivos` (de `preparar`) y devuelve el Informe.

    `raices`: rutas de busqueda; las carpetas vacias no se borran fuera de ellas ni la propia
    raiz (D-05). `registro(texto)` recibe una linea por archivo. `control` (analisis.Control)
    permite cancelar entre archivos. `borrar(ruta, papelera, shell)` se cambia en los tests.
    """
    registro = registro or (lambda texto: None)
    borrar = borrar or borrar_en_windows
    papelera, shell = opciones["papelera"], opciones["shell"]
    informe = Informe()
    for a in conservados:
        registro("Conservado por Protección: %s" % a.ruta)
    hecho = "Enviado a la Papelera" if papelera else "Eliminado"
    for a in archivos:
        if control is not None and control.cancelado:
            informe.cancelado = True
            registro("Cancelado por el usuario.")
            break
        try:
            _sin_cambios(a)
            borrar(a.ruta, papelera, shell)
        except OSError as e:
            motivo = _motivo(e)
            if not opciones["saltar"]:
                informe.detenido = motivo
                registro("Error: %s (%s). Operación detenida." % (a.ruta, motivo))
                break
            informe.saltados.append((a.ruta, motivo))
            registro("Saltado: %s (%s)" % (a.ruta, motivo))
            continue
        informe.eliminados.append(a)
        registro("%s: %s" % (hecho, a.ruta))
    if opciones["carpetas_vacias"] and informe.eliminados:
        _carpetas_vacias(informe, raices, papelera, shell, borrar, registro)
    registro("%d archivo(s) eliminado(s) (%s)" % (len(informe.eliminados),
                                                   formato.tamano(informe.bytes)))
    return informe


def _sin_cambios(a):
    """El archivo sigue ahi con el tamano y la fecha del analisis; si no, OSError."""
    try:
        info = os.stat(a.ruta)
    except FileNotFoundError:
        raise OSError("ya no existe") from None
    if info.st_size != a.tamano or abs(info.st_mtime - a.modificado) > _TOLERANCIA:
        raise OSError("cambió desde el análisis")


def _motivo(error):
    return error.strerror or (error.args[0] if error.args else "error")


def _carpetas_vacias(informe, raices, papelera, shell, borrar, registro):
    """Las carpetas que quedaron vacias por la operacion, subiendo sin pasar de su raiz."""
    pendientes = sorted({ntpath.dirname(a.ruta) for a in informe.eliminados},
                        key=lambda c: -len(c))
    vistas = set()
    while pendientes:
        carpeta = pendientes.pop(0)
        clave = ntpath.normcase(carpeta)
        if clave in vistas or not _bajo_una_raiz(carpeta, raices):
            continue
        vistas.add(clave)
        try:
            if os.listdir(carpeta):
                continue
            borrar(carpeta, papelera, shell)
        except OSError:
            continue        # una carpeta que no se puede borrar no detiene nada
        informe.carpetas.append(carpeta)
        registro("Carpeta vacía eliminada: %s" % carpeta)
        pendientes.append(ntpath.dirname(carpeta))


def _bajo_una_raiz(carpeta, raices):
    """Dentro de una ruta de busqueda y no la ruta misma."""
    return any(reglas.dentro(ntpath.join(carpeta, "x"), r) and
               ntpath.normcase(ntpath.normpath(carpeta)) != ntpath.normcase(ntpath.normpath(r))
               for r in raices)


# ---- Windows ----

class _Operacion(ctypes.Structure):
    """SHFILEOPSTRUCTW."""
    _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT),
                ("pFrom", wintypes.LPCWSTR), ("pTo", wintypes.LPCWSTR),
                ("fFlags", ctypes.c_ushort), ("fAnyOperationsAborted", wintypes.BOOL),
                ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", wintypes.LPCWSTR)]


_FO_DELETE = 3
_FOF_SILENT, _FOF_NOCONFIRMATION, _FOF_ALLOWUNDO, _FOF_NOERRORUI = 0x4, 0x10, 0x40, 0x400


def borrar_en_windows(ruta, papelera, shell):
    """Un archivo o una carpeta vacia: a la Papelera o, sin ella, por el shell o directo."""
    if papelera or shell:
        banderas = _FOF_SILENT | _FOF_NOCONFIRMATION | _FOF_NOERRORUI
        if papelera:
            banderas |= _FOF_ALLOWUNDO
        op = _Operacion(None, _FO_DELETE, ruta + "\0", None, banderas, False, None, None)
        codigo = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
        if codigo or op.fAnyOperationsAborted or os.path.lexists(ruta):
            raise OSError("Windows no pudo eliminarlo (código %d)" % codigo)
    elif os.path.isdir(ruta):
        os.rmdir(ruta)
    else:
        os.remove(ruta)
