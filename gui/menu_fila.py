"""Menu contextual de una fila de Archivos duplicados (REQ-009): SPEC 5.3, 12.13 y 12.14.

Aqui solo se arma el menu: cada entrada llama a un metodo de la pagina (gui.duplicados). Lo
que llega con otro REQ va visible y deshabilitado (plan DC-10): es la entrada sin `hacer`.
Los atajos se escriben como en DCP; los que funcionan los pone la pagina. Con un filtro activo
(REQ-010) las entradas de marcado llevan "(Dentro de los archivos filtrados)" (19f).
"""

import ntpath

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QMenu

from core import seleccion as s
from gui import tema
from gui.componentes import icono
from gui.filtros import LIMPIAR, de_contexto

# (texto, icono, alcance); None es un separador y sin alcance va deshabilitada (Zip: REQ-025)
MARCAR = (
    ("Marcar todos los archivos de este tipo", "file-x", s.TIPO),
    ("Marcar todos los archivos encontrados en esta carpeta", "folder-x", s.CARPETA),
    ("Marcar todos los archivos encontrados en este árbol de carpetas", "folder-tree", s.ARBOL),
    ("Marcar todos los archivos encontrados en esta unidad", "hard-drive", s.UNIDAD),
    ("Marcar todos los archivos que se encuentran en este archivo Zip", "file-archive", None),
    None,
    ("Marcar todos los archivos fuera de esta carpeta que tienen un duplicado dentro de esta"
     " carpeta", "file-plus", s.FUERA_DE_CARPETA),
    ("Marcar todos los archivos fuera de este árbol de carpetas que tienen un duplicado dentro"
     " de este árbol de carpetas", "file-plus", s.FUERA_DE_ARBOL),
    ("Marcar los archivos de esta carpeta que tienen duplicados en otro lugar.", "file-minus",
     s.EN_CARPETA_CON_FUERA),
    ("Marcar los archivos de este árbol de carpetas que tienen duplicados en otro lugar.",
     "file-minus", s.EN_ARBOL_CON_FUERA),
)
DESMARCAR = (
    ("Desmarcar todos los archivos de este tipo", "file", s.TIPO),
    ("Desmarcar todos los archivos en esta carpeta", "folder", s.CARPETA),
    ("Desmarcar todos los archivos de este árbol de carpetas", "folder-tree", s.ARBOL),
    ("Desmarcar todos los archivos encontrados en esta unidad", "hard-drive", s.UNIDAD),
    ("Desmarcar todos los archivos que se encuentran en este archivo Zip", "file-archive",
     None),
    None,
    ("Desmarcar todos los archivos fuera de esta carpeta que tienen un duplicado dentro de"
     " esta carpeta", "file-plus", s.FUERA_DE_CARPETA),
    ("Desmarcar todos los archivos fuera de este árbol de carpetas que tienen un duplicado"
     " dentro de este árbol de carpetas", "file-plus", s.FUERA_DE_ARBOL),
)
# las de una carpeta superior (17f): sin tipo, unidad ni Zip
MARCAR_EN_SUPERIOR = tuple(e for e in MARCAR if e and e[2] not in (s.TIPO, s.UNIDAD, None))


NOMBRE = "menuDeFila"       # para la hoja de estilos de gui.tema
DENTRO = " (Dentro de los archivos filtrados)"


def superiores(ruta):
    """Las carpetas por encima de la del archivo, desde la raiz de la unidad (17e)."""
    carpeta, lista = ntpath.dirname(ruta), []
    while ntpath.dirname(carpeta) != carpeta:
        carpeta = ntpath.dirname(carpeta)
        lista.insert(0, carpeta)
    return lista


def _literal(texto):
    """Un nombre de archivo o carpeta dentro de un menu: "&" no es una tecla de acceso."""
    return texto.replace("&", "&&")


def _entrada(menu, texto, dibujo=None, hacer=None, color=tema.TEXT_SECONDARY, atajo=""):
    accion = menu.addAction(texto + ("\t" + atajo if atajo else ""))
    if dibujo:
        accion.setIcon(icono(dibujo, color))
    if hacer:
        accion.triggered.connect(lambda _=False: hacer())
    accion.setEnabled(hacer is not None)
    return accion


def _casilla(menu, texto, marcada, hacer):
    accion = menu.addAction(texto)
    accion.setCheckable(True)
    accion.setChecked(marcada)
    if hacer:
        accion.triggered.connect(lambda _=False: hacer())
    accion.setEnabled(hacer is not None)
    return accion


def _submenu(menu, texto, dibujo, activo=True):
    sub = menu.addMenu(icono(dibujo), texto)
    sub.setObjectName(NOMBRE)
    sub.menuAction().setEnabled(activo)
    return sub


def _marcas(menu, entradas, pagina, archivo, carpeta, valor):
    for entrada in entradas:
        if entrada is None:
            menu.addSeparator()
            continue
        texto, dibujo, alcance = entrada
        referencia = archivo if alcance in (s.TIPO, s.UNIDAD) else carpeta
        _entrada(menu, texto, dibujo, alcance and (
            lambda r=referencia, al=alcance: pagina.marcar_donde(r, al, valor)))


def _proteccion(menu, pagina, carpeta):
    _entrada(menu, "Proteger carpeta", "lock", lambda: pagina.proteger(carpeta, True),
             tema.BRAND_DANGER)
    _entrada(menu, "Desproteger carpeta", "lock-open", lambda: pagina.proteger(carpeta, False))


def _filtros(menu, pagina, n, archivo=None):
    """El rotulo, las casillas y, con algun filtro, "Limpiar otros filtros" (19f). Las de
    ruta, grupo y tipo solo en el menu de una fila; activas, muestran su valor."""
    rotulo = _entrada(menu, "Filtros", "funnel", lambda: None)
    cursiva = QFont(menu.font())
    cursiva.setItalic(True)
    rotulo.setFont(cursiva)
    filtrado = pagina.filtrado
    _casilla(menu, "Filtrar por la selección - %d Seleccionado" % n,
             filtrado.seleccion is not None, pagina.filtrar_seleccion)
    if archivo is not None:
        activos = {campo: texto for texto, campo in de_contexto(filtrado)}
        carpeta = ntpath.dirname(archivo.ruta)
        for campo, texto, hacer in (
                ("ruta", "Filtrarlo Ruta", lambda: pagina.filtrar_ruta(carpeta)),
                ("grupo", "Filtrarlo Grupo", lambda: pagina.filtrar_grupo(archivo.grupo)),
                ("tipo", "Filtrarlo Tipo de Archivo", lambda: pagina.filtrar_tipo(archivo.ruta))):
            if campo in activos:
                _casilla(menu, activos[campo], True, lambda c=campo: pagina.poner_filtro(c, None))
            else:
                _casilla(menu, texto, False, hacer)
        _casilla(menu, "Filtrarlo Archivo comprimido", False, None)            # REQ-025
    if filtrado.activos():
        _entrada(menu, LIMPIAR, "funnel-x", pagina.limpiar_filtros)


def _copiar(menu, pagina):
    sub = _submenu(menu, "Copiar nombre(s) de ruta/archivo al portapapeles", "clipboard-copy")
    _entrada(sub, "Ruta + Nombre de archivo", hacer=lambda: pagina.copiar("todo"), atajo="F6")
    _entrada(sub, "Ruta", hacer=lambda: pagina.copiar("ruta"), atajo="CTRL+F6")
    _entrada(sub, "Nombre de archivo", hacer=lambda: pagina.copiar("nombre"),
             atajo="Shift+F6")


def _de_una(menu, pagina, archivo):
    """El menu de 08d."""
    nombre, carpeta = _literal(ntpath.basename(archivo.ruta)), ntpath.dirname(archivo.ruta)
    dentro = DENTRO if pagina.filtrado.activos() else ""
    _entrada(menu, "Abrir " + nombre, "monitor", pagina.abrir, atajo="Enter")
    _entrada(menu, "Previsualizar", "camera", lambda: pagina.abrir_previsualizar(True),
             atajo="F4")
    menu.addSeparator()
    _entrada(menu, "Eliminar " + nombre, "trash", atajo="Del")                 # REQ-014
    _marcas(_submenu(menu, "Marcar" + dentro, "file-x"), MARCAR, pagina, archivo.ruta, carpeta,
            True)
    _marcas(_submenu(menu, "Desmarcar" + dentro, "file"), DESMARCAR, pagina, archivo.ruta,
            carpeta, False)
    _entrada(menu, "Desmarcar todo" + dentro, "file", pagina.desmarcar_todo)
    _entrada(menu, "Invertir marcas de selección" + dentro, "refresh-cw", pagina.invertir)
    menu.addSeparator()
    _proteccion(menu, pagina, carpeta)
    menu.addSeparator()
    encima = superiores(archivo.ruta)
    sub = _submenu(menu, "Carpetas superiores", "folder", bool(encima))
    for superior in encima:
        nivel = _submenu(sub, _literal(superior.rstrip("\\") + "\\"), "folder")
        _marcas(_submenu(nivel, "Marcar", "file-x"), MARCAR_EN_SUPERIOR, pagina, None,
                superior, True)
        _entrada(nivel, "Filtrarlo", "funnel", lambda c=superior: pagina.filtrar_ruta(c, True))
        _entrada(nivel, "Quitar este árbol de carpetas de la lista", "eraser",
                 lambda c=superior: pagina.quitar_arbol(c))
        _proteccion(nivel, pagina, superior)
        _entrada(nivel, "Añadir esta carpeta a la lista de ignorados", "file-check")  # REQ-025
    menu.addSeparator()
    _filtros(menu, pagina, 1, archivo)
    menu.addSeparator()
    _submenu(menu, "Lista de ignorados", "file-check", False)                  # REQ-025
    _entrada(menu, "Eliminar seleccionados de la lista", "eraser", pagina.quitar_seleccionados,
             atajo="Shift+Del")
    _entrada(menu, "Eliminar Marcados de Lista", "eraser", pagina.quitar_marcados,
             atajo="CTRL+Del")
    _entrada(menu, "Quitar este árbol de carpetas de la lista", "eraser",
             lambda: pagina.quitar_arbol(carpeta), atajo="CTRL+Shift+Del")
    menu.addSeparator()
    _copiar(menu, pagina)
    _entrada(menu, "Mostrar carpeta en el Explorador de Windows", "folder-search",
             pagina.mostrar_carpeta, atajo="CTRL+Enter")
    _entrada(menu, "Enviar a Herramienta hash", "fingerprint", atajo="CTRL+H")  # REQ-029
    menu.addSeparator()
    _entrada(menu, "Renombrar Archivo", "file-pen", atajo="F2")                # REQ-016
    menu.addSeparator()
    _entrada(menu, "Actualizar lista", "refresh-cw", pagina.actualizar_lista, atajo="F5")
    _entrada(menu, "Propiedades", "file-search", pagina.propiedades, atajo="CTRL+P")


def _de_varias(menu, pagina, n):
    """El menu corto de 18a."""
    _entrada(menu, "%d Seleccionado" % n)
    _entrada(menu, "Abrir %d Seleccionado" % n, "monitor", pagina.abrir)
    menu.addSeparator()
    _entrada(menu, "Eliminar %d Seleccionado" % n, "trash", atajo="Del")       # REQ-014
    _entrada(menu, "Marcar todos los seleccionados", "file-x",
             lambda: pagina.marcar_seleccionados(True))
    _entrada(menu, "Desmarcar todos los seleccionados", "file",
             lambda: pagina.marcar_seleccionados(False))
    menu.addSeparator()
    _filtros(menu, pagina, n)
    menu.addSeparator()
    _submenu(menu, "Lista de ignorados", "file-check", False)                  # REQ-025
    _entrada(menu, "Eliminar seleccionados de la lista", "eraser", pagina.quitar_seleccionados,
             atajo="Shift+Del")
    menu.addSeparator()
    _copiar(menu, pagina)
    _entrada(menu, "Enviar a Herramienta hash", "fingerprint", atajo="CTRL+H")  # REQ-029
    _entrada(menu, "Actualizar lista", "refresh-cw", pagina.actualizar_lista, atajo="F5")
    _entrada(menu, "Propiedades", "file-search", pagina.propiedades, atajo="CTRL+P")


def menu(pagina):
    """El menu que corresponde a la seleccion de la pagina: una fila o varias."""
    m = QMenu(pagina.lista)
    m.setObjectName(NOMBRE)
    elegidos = pagina.seleccionados()
    if len(elegidos) > 1:
        _de_varias(m, pagina, len(elegidos))
    else:
        _de_una(m, pagina, pagina.actual())
    return m
