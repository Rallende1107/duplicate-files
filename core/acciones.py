"""Acciones sobre los archivos marcados: el unico punto que borra, mueve, copia, renombra o
vincula en disco.

Que se elimina lo decide `preparar` (protegidos fuera; con "Proteccion", nunca un grupo
entero, REQ-014 D-02). `eliminar` y `trasladar` corren en un hilo de trabajo: no tocan el
resultado, devuelven lo hecho para que la interfaz lo quite de la lista desde el hilo
principal.

Borrado (REQ-014 D-03): con la Papelera, siempre el shell de Windows; sin ella, el shell borra
de forma permanente o, sin shell, se borra directo. Mover (REQ-015 D-03): por el shell o lo
que hace el sistema (renombrar en la misma unidad; copiar y borrar entre unidades). Nunca hay
dialogos de Windows: la confirmacion es la del programa.
"""

import ctypes
import ntpath
import os
import shutil
import subprocess
import tempfile
from ctypes import wintypes
from dataclasses import dataclass, field

from core import formato
from core import rutas as reglas

# casillas de "Eliminar archivos", todas marcadas por defecto (10); en ajustes.json, "eliminar"
OPCIONES = ("papelera", "shell", "saltar", "carpetas_vacias", "proteccion")

# casillas de "Mover/Copiar archivos" (10b): solo "Sobrescribir" va desmarcada
OPCIONES_TRASLADO = ("sobrescribir", "shell", "saltar", "carpetas_vacias", "proteccion")
PLANO, ESTRUCTURA = "plano", "estructura"       # desplegable de subcarpetas (REQ-015 D-01)

_TOLERANCIA = 0.001        # segundos: la fecha guardada y la leida son el mismo float


def opciones_de_ajustes(valor):
    """Las cinco casillas guardadas; lo que falta o no se entiende vale marcada (D-04)."""
    valor = valor if isinstance(valor, dict) else {}
    return {k: valor.get(k) is not False for k in OPCIONES}


def traslado_de_ajustes(valor):
    """"mover_copiar" de ajustes.json; lo que falta o no se entiende vale lo de 10b."""
    valor = valor if isinstance(valor, dict) else {}
    datos = {k: valor.get(k) is not False for k in OPCIONES_TRASLADO}
    datos["sobrescribir"] = valor.get("sobrescribir") is True
    datos["destino"] = valor["destino"] if isinstance(valor.get("destino"), str) else ""
    datos["subcarpetas"] = ESTRUCTURA if valor.get("subcarpetas") == ESTRUCTURA else PLANO
    return datos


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
    hechos: list = field(default_factory=list)         # Archivo movido o copiado (REQ-015)
    renombrados: list = field(default_factory=list)    # (Archivo, ruta nueva) (REQ-016)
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
        _carpetas_vacias(informe, informe.eliminados, raices,
                         lambda c: borrar(c, papelera, shell), registro)
    registro("%d archivo(s) eliminado(s) (%s)" % (len(informe.eliminados),
                                                   formato.tamano(informe.bytes)))
    return informe


# ---- mover y copiar (REQ-015) ----

def destino_de(archivo, destino, subcarpetas=PLANO, raices=()):
    """Ruta que tendra el archivo en `destino`.

    Con ESTRUCTURA se recrean las carpetas desde su ruta de busqueda (la mas especifica que
    lo contiene): C:\\Fotos\\2020\\a.jpg bajo C:\\Fotos va a <destino>\\2020\\a.jpg.
    """
    nombre = ntpath.basename(archivo.ruta)
    if subcarpetas == ESTRUCTURA:
        dentro = [r for r in raices if reglas.dentro(archivo.ruta, r)]
        if dentro:
            raiz = max((ntpath.normpath(r) for r in dentro), key=len)
            relativa = ntpath.relpath(ntpath.dirname(archivo.ruta), raiz)
            if relativa != ".":
                return ntpath.join(destino, relativa, nombre)
    return ntpath.join(destino, nombre)


def _problema_de_destino(destino):
    """Motivo por el que no se puede escribir en la carpeta de destino, o ""."""
    if not destino or not os.path.isdir(destino):
        return "la carpeta de destino no existe"
    if not os.access(destino, os.W_OK):
        return "no se puede escribir en la carpeta de destino"
    return ""


def _clave(ruta):
    return ntpath.normcase(ntpath.normpath(ruta))


def _choque(a, ruta, sobrescribir, usadas):
    """El nombre de destino no sirve: motivo, o "" si sirve (D-02: nunca se renombra solo)."""
    if _clave(ruta) == _clave(a.ruta):
        return "el destino es el propio archivo"
    if _clave(ruta) in usadas:
        return "nombre repetido entre los marcados"
    if os.path.lexists(ruta) and not sobrescribir:
        return "ya existe en el destino"
    return ""


def comprobar(resultado, destino, opciones, raices=(), registro=None):
    """"Comprobar primero si hay problemas": no toca nada; devuelve el numero de problemas.

    Revisa lo que haria "Mover archivos" (con "Proteccion"); el espacio se calcula para
    copiarlos todos, el caso que mas ocupa.
    """
    registro = registro or (lambda texto: None)
    problemas = 0

    def problema(texto):
        nonlocal problemas
        problemas += 1
        registro(texto)

    motivo = _problema_de_destino(destino)
    if motivo:
        problema("Problema: %s (%s)" % (motivo, destino))
    for grupo in resultado.grupos if resultado else ():
        for a in grupo:
            if a.marcado and a.protegido:
                registro("Protegido, se saltará: %s" % a.ruta)
    archivos, conservados = preparar(resultado, opciones["proteccion"])
    for a in conservados:
        registro("Se conservará al mover por Protección: %s" % a.ruta)
    usadas = set()
    for a in archivos:
        try:
            _sin_cambios(a)
        except OSError as e:
            problema("Problema: %s (%s)" % (a.ruta, _motivo(e)))
            continue
        ruta = destino_de(a, destino, opciones["subcarpetas"], raices)
        choque = _choque(a, ruta, opciones["sobrescribir"], usadas)
        usadas.add(_clave(ruta))
        if choque:
            problema("Problema: %s (%s: %s)" % (a.ruta, choque, ruta))
    if not motivo and archivos:
        necesario = sum(a.tamano for a in archivos)
        libre = shutil.disk_usage(destino).free
        if libre < necesario:
            problema("Problema: espacio insuficiente en la unidad de destino (se necesitan %s, "
                     "hay %s libres)" % (formato.tamano(necesario), formato.tamano(libre)))
    registro("%d problema(s)" % problemas if problemas else "Sin problemas")
    return problemas


def trasladar(archivos, destino, opciones, mover, raices=(), registro=None, control=None,
              conservados=(), operar=None):
    """Mueve (`mover`) o copia `archivos` (de `preparar`) a `destino`; devuelve el Informe.

    Lo hecho va en `informe.hechos`. Un nombre que choca es un archivo problematico (D-02).
    "Eliminar carpetas vacias" solo cuenta al mover (D-03). `operar(origen, destino, mover,
    shell)` se cambia en los tests.
    """
    registro = registro or (lambda texto: None)
    operar = operar or trasladar_en_windows
    informe = Informe()
    for a in conservados:
        registro("Conservado por Protección: %s" % a.ruta)
    motivo = _problema_de_destino(destino)
    if motivo:
        informe.detenido = motivo
        registro("Error: %s (%s). Operación detenida." % (motivo, destino))
        archivos = ()
    hecho, hechos = ("Movido", "movido(s)") if mover else ("Copiado", "copiado(s)")
    usadas = set()
    for a in archivos:
        if control is not None and control.cancelado:
            informe.cancelado = True
            registro("Cancelado por el usuario.")
            break
        ruta = destino_de(a, destino, opciones["subcarpetas"], raices)
        try:
            _sin_cambios(a)
            choque = _choque(a, ruta, opciones["sobrescribir"], usadas)
            if choque:
                raise OSError(choque)
            operar(a.ruta, ruta, mover, opciones["shell"])
        except OSError as e:
            motivo = _motivo(e)
            if not opciones["saltar"]:
                informe.detenido = motivo
                registro("Error: %s (%s). Operación detenida." % (a.ruta, motivo))
                break
            informe.saltados.append((a.ruta, motivo))
            registro("Saltado: %s (%s)" % (a.ruta, motivo))
            continue
        usadas.add(_clave(ruta))
        informe.hechos.append(a)
        registro("%s: %s a %s" % (hecho, a.ruta, ruta))
    if mover and opciones["carpetas_vacias"] and informe.hechos:
        _carpetas_vacias(informe, informe.hechos, raices,
                         lambda c: borrar_en_windows(c, False, opciones["shell"]), registro)
    registro("%d archivo(s) %s (%s)" % (len(informe.hechos), hechos,
                                        formato.tamano(sum(a.tamano for a in informe.hechos))))
    return informe


# ---- renombrar (REQ-016) ----

_NO_VALIDOS = set('<>:"/\\|?*') | {chr(i) for i in range(32)}


def renombrado_de_ajustes(valor):
    """"renombrar" de ajustes.json; lo que falta o no se entiende vale lo de 10c."""
    valor = valor if isinstance(valor, dict) else {}
    return {"prefijo": valor["prefijo"] if isinstance(valor.get("prefijo"), str) else "",
            "sufijo": valor["sufijo"] if isinstance(valor.get("sufijo"), str) else "_DUPLICATE"}


def nombre_nuevo(archivo, prefijo, sufijo):
    """prefijo + nombre sin extension + sufijo + extension (D-02); /g grupo, /h hash."""
    def comodines(texto):
        return texto.replace("/g", str(archivo.grupo)).replace("/h", archivo.hash)
    base, extension = ntpath.splitext(ntpath.basename(archivo.ruta))
    return comodines(prefijo) + base + comodines(sufijo) + extension


def _problema_de_nombre(ruta, nombre):
    """Motivo por el que `ruta` no puede llamarse `nombre`, o ""."""
    if not nombre.strip(" ."):
        return "nombre vacío"
    if any(c in _NO_VALIDOS for c in nombre) or nombre.endswith((" ", ".")):
        return "el nombre tiene caracteres no válidos"
    nueva = ntpath.join(ntpath.dirname(ruta), nombre)
    if _clave(nueva) != _clave(ruta) and os.path.lexists(nueva):
        return "ya existe un archivo con ese nombre"
    return ""


def renombrar(archivos, prefijo, sufijo, saltar, registro=None, control=None, conservados=()):
    """Renombra `archivos` (de `preparar`) en su carpeta; devuelve el Informe.

    Lo hecho va en `informe.renombrados` como (archivo, ruta nueva): el archivo no se toca
    aqui, lo actualiza la interfaz. Un nombre que ya existe es problematico y nunca se
    sobrescribe (D-01); `saltar` es "Saltar archivos problematicos" de "Eliminar archivos".
    """
    registro = registro or (lambda texto: None)
    informe = Informe()
    for a in conservados:
        registro("Conservado por Protección: %s" % a.ruta)
    for a in archivos:
        if control is not None and control.cancelado:
            informe.cancelado = True
            registro("Cancelado por el usuario.")
            break
        nombre = nombre_nuevo(a, prefijo, sufijo)
        nueva = ntpath.join(ntpath.dirname(a.ruta), nombre)
        if not a.hash and "/h" in prefijo + sufijo:
            registro("Sin hash para /h (el método de comparación no lo da): %s" % a.ruta)
        try:
            _sin_cambios(a)
            motivo = ("el nombre no cambia" if _clave(nueva) == _clave(a.ruta)
                      else _problema_de_nombre(a.ruta, nombre))
            if motivo:
                raise OSError(motivo)
            os.rename(a.ruta, nueva)        # en Windows nunca sobrescribe
        except OSError as e:
            motivo = _motivo(e)
            if not saltar:
                informe.detenido = motivo
                registro("Error: %s (%s). Operación detenida." % (a.ruta, motivo))
                break
            informe.saltados.append((a.ruta, motivo))
            registro("Saltado: %s (%s)" % (a.ruta, motivo))
            continue
        informe.renombrados.append((a, nueva))
        registro("Renombrado: %s a %s" % (a.ruta, nombre))
    registro("%d archivo(s) renombrado(s)" % len(informe.renombrados))
    return informe


def renombrar_uno(archivo, nombre):
    """F2 (CAMBIO-02): renombra ese archivo, protegido o no; devuelve la ruta nueva.

    Nombre vacio, con caracteres no validos o que ya existe: OSError con el motivo y no se
    toca nada.
    """
    motivo = _problema_de_nombre(archivo.ruta, nombre)
    if motivo:
        raise OSError(motivo)
    nueva = ntpath.join(ntpath.dirname(archivo.ruta), nombre)
    if nueva != archivo.ruta:
        os.rename(archivo.ruta, nueva)
    return nueva


# ---- vincular (REQ-017) ----

ATAJO, SIMBOLICO, DURO = "atajo", "simbolico", "duro"
NOMBRES_DE_VINCULO = {ATAJO: "atajos", SIMBOLICO: "enlaces simbólicos", DURO: "enlaces"}
SIN_SIMBOLICOS = ("No se pueden crear enlaces simbólicos: hace falta ejecutar como "
                  "administrador o activar el Modo de desarrollador de Windows.")


def simbolicos_permitidos():
    """D-02: se prueba a crear un enlace simbolico en una carpeta temporal."""
    with tempfile.TemporaryDirectory() as carpeta:
        try:
            os.symlink(ntpath.join(carpeta, "a"), ntpath.join(carpeta, "b"))
        except OSError:
            return False
    return True


def nombre_de_vinculo(ruta, tipo):
    """D-03: el acceso directo es foto.png.lnk; los enlaces conservan el nombre."""
    return ruta + ".lnk" if tipo == ATAJO else ruta


def _mismo_volumen(a, b):
    return os.stat(a).st_dev == os.stat(b).st_dev


def destino_de_vinculo(archivo, quedan, tipo):
    """El primer archivo del grupo que no se sustituye, en el orden de la lista, que existe
    y, para enlaces duros, esta en el mismo volumen; o None."""
    for otro in quedan:
        if not os.path.isfile(otro.ruta):
            continue
        if tipo == DURO and not _mismo_volumen(otro.ruta, archivo.ruta):
            continue
        return otro.ruta
    return None


def vincular(resultado, archivos, tipo, opciones, registro=None, control=None, conservados=(),
             crear=None, borrar=None, probar=None):
    """Sustituye `archivos` (de `preparar`) por un vinculo de `tipo`; devuelve el Informe.

    Por archivo (D-01): renombrar el original a un nombre temporal, crear el vinculo con su
    nombre y mandar el original a donde va en "Eliminar archivos" (`opciones` de esa
    subpestana). Si algo falla, el original vuelve a su nombre y es un archivo problematico.
    Lo sustituido va en `informe.hechos`. `crear(tipo, destino, vinculo)`, `borrar` y
    `probar` se cambian en los tests.
    """
    registro = registro or (lambda texto: None)
    crear = crear or crear_vinculo
    borrar = borrar or borrar_en_windows
    probar = probar or simbolicos_permitidos
    informe = Informe()
    if tipo == SIMBOLICO and archivos and not probar():
        informe.detenido = SIN_SIMBOLICOS
        registro("Error: %s" % SIN_SIMBOLICOS)
        return informe
    sustituir = {id(a) for a in archivos}
    quedan = {}
    for grupo in resultado.grupos if resultado else ():
        resto = [a for a in grupo if id(a) not in sustituir]
        for a in grupo:
            quedan[id(a)] = resto
    for a in conservados:
        registro("Conservado por Protección: %s" % a.ruta)
    for a in archivos:
        if control is not None and control.cancelado:
            informe.cancelado = True
            registro("Cancelado por el usuario.")
            break
        destino = destino_de_vinculo(a, quedan.get(id(a), ()), tipo)
        if destino is None:
            informe.saltados.append((a.ruta, "sin archivo adecuado al que vincular"))
            registro("Saltado: %s (sin archivo adecuado al que vincular)" % a.ruta)
            continue
        try:
            _sin_cambios(a)
            _sustituir(a.ruta, destino, tipo, opciones, crear, borrar)
        except OSError as e:
            motivo = _motivo(e)
            if not opciones["saltar"]:
                informe.detenido = motivo
                registro("Error: %s (%s). Operación detenida." % (a.ruta, motivo))
                break
            informe.saltados.append((a.ruta, motivo))
            registro("Saltado: %s (%s)" % (a.ruta, motivo))
            continue
        informe.hechos.append(a)
        registro("Vinculado: %s a %s" % (nombre_de_vinculo(a.ruta, tipo), destino))
    registro("%d archivo(s) sustituido(s) por %s" % (len(informe.hechos),
                                                    NOMBRES_DE_VINCULO[tipo]))
    return informe


def _sustituir(ruta, destino, tipo, opciones, crear, borrar):
    """Renombrar a temporal, crear el vinculo y borrar el original; si falla, deshacer."""
    vinculo = nombre_de_vinculo(ruta, tipo)
    if tipo == ATAJO and os.path.lexists(vinculo):
        raise OSError("ya existe un archivo con ese nombre")
    temporal = ruta + ".vinculando"
    if os.path.lexists(temporal):
        raise OSError("ya existe %s" % ntpath.basename(temporal))
    os.rename(ruta, temporal)
    try:
        crear(tipo, destino, vinculo)
    except OSError:
        os.rename(temporal, ruta)
        raise
    try:
        borrar(temporal, opciones["papelera"], opciones["shell"])
    except OSError:
        os.remove(vinculo)
        os.rename(temporal, ruta)
        raise


def crear_vinculo(tipo, destino, vinculo):
    """Un enlace con os.link / os.symlink, o un acceso directo de Windows por WScript.Shell."""
    if tipo == DURO:
        os.link(destino, vinculo)
    elif tipo == SIMBOLICO:
        os.symlink(destino, vinculo)
    else:
        guion = ("$a = (New-Object -ComObject WScript.Shell).CreateShortcut($env:DF_VINCULO); "
                 "$a.TargetPath = $env:DF_DESTINO; "
                 "$a.WorkingDirectory = Split-Path -Parent $env:DF_DESTINO; $a.Save()")
        entorno = dict(os.environ, DF_VINCULO=vinculo, DF_DESTINO=destino)
        salida = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                                 guion], env=entorno, capture_output=True, text=True,
                                creationflags=subprocess.CREATE_NO_WINDOW)
        if salida.returncode or not os.path.isfile(vinculo):
            raise OSError("Windows no pudo crear el acceso directo")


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


def _carpetas_vacias(informe, quitados, raices, borrar, registro):
    """Las carpetas que quedaron vacias por la operacion, subiendo sin pasar de su raiz."""
    pendientes = sorted({ntpath.dirname(a.ruta) for a in quitados}, key=lambda c: -len(c))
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
            borrar(carpeta)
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


_FO_MOVE, _FO_COPY, _FO_DELETE = 1, 2, 3
_FOF_SILENT, _FOF_NOCONFIRMATION, _FOF_ALLOWUNDO, _FOF_NOERRORUI = 0x4, 0x10, 0x40, 0x400
_FOF_NOCONFIRMMKDIR = 0x200


def trasladar_en_windows(origen, destino, mover, shell):
    """Mueve o copia un archivo a `destino` (ruta completa), creando las carpetas que falten.

    Si `destino` existe se sobrescribe: si no se pidio, `trasladar` ya lo freno antes.
    """
    os.makedirs(ntpath.dirname(destino), exist_ok=True)
    if shell:
        banderas = _FOF_SILENT | _FOF_NOCONFIRMATION | _FOF_NOERRORUI | _FOF_NOCONFIRMMKDIR
        op = _Operacion(None, _FO_MOVE if mover else _FO_COPY, origen + "\0", destino + "\0",
                        banderas, False, None, None)
        codigo = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
        if (codigo or op.fAnyOperationsAborted or not os.path.lexists(destino)
                or (mover and os.path.lexists(origen))):
            raise OSError("Windows no pudo %s (código %d)" % ("moverlo" if mover
                                                              else "copiarlo", codigo))
    elif not mover:
        shutil.copy2(origen, destino)
    elif ntpath.normcase(ntpath.splitdrive(origen)[0]) == \
            ntpath.normcase(ntpath.splitdrive(destino)[0]):
        os.replace(origen, destino)                 # misma unidad: renombrar
    else:
        shutil.copy2(origen, destino)               # entre unidades: copiar y borrar
        os.remove(origen)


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
