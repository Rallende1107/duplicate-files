"""Pagina Archivos duplicados (REQ-007): lista de grupos, marcas a mano y barra de estado.

Las marcas viven en el resultado (core.analisis); aqui solo se pinta y se pide marcar. El
panel del Asistente de Seleccion (REQ-008) esta en gui.asistente y el menu de fila (REQ-009)
en gui.menu_fila; sus entradas y los atajos llaman a los metodos de Duplicados. Los filtros
(REQ-010) ocultan filas sin quitarlas del resultado: que filas pasan lo decide core.filtros y
el menu esta en gui.filtros. La busqueda, Previsualizar y el reproductor (REQ-011) estan en
gui.busqueda, gui.previsualizar y gui.reproductor. Los modos de lista (REQ-012): la lista con
vista previa es esta misma tabla con una columna mas; las miniaturas, gui.miniaturas. La ayuda
va deshabilitada hasta su REQ (plan DC-10).
"""

import ctypes
import functools
import ntpath
import os
import subprocess
import time

from PySide6.QtCore import (QAbstractTableModel, QFileInfo, QItemSelectionModel, QModelIndex,
                            QSize, Qt, Signal)
from PySide6.QtGui import QAction, QColor, QFont, QKeySequence, QPen, QPixmap, QShortcut
from PySide6.QtWidgets import (QApplication, QDialog, QDialogButtonBox, QFileIconProvider,
                               QFrame, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMenu,
                               QMessageBox, QPushButton,
                               QStackedWidget, QStyle, QStyledItemDelegate, QTableView, QVBoxLayout,
                               QWidget)

from core import acciones, ajustes, formato, rutas, seleccion
from core.filtros import Filtros, visibles, vista
from gui import filtros as menu_filtros
from gui import menu_fila, tema
from gui.asistente import Asistente
from gui.busqueda import Busqueda
from gui.componentes import icono, imagen
from gui.miniaturas import Mosaico
from gui.previsualizar import Previsualizar, cargar, es_imagen
from gui.reproductor import Reproductor

COLUMNAS = ("", "Nombre de archivo", "Ruta", "Unidad", "G", "Tamaño", "Creado", "Modificado",
            "Tipo de Archivo", "Hash", "Enlaces")
CASILLA, NOMBRE, RUTA, UNIDAD, GRUPO, TAMANO, CREADO, MODIFICADO, TIPO, HASH, ENLACES = range(11)
VISTA = 11                      # "Vista previa": solo en ese modo, se ve delante del nombre (17a)
MODOS = ("detalles", "vista_previa", "miniaturas")     # en ajustes.json, "modo_de_lista"
ALTO_CON_IMAGEN, ALTO_SIN_IMAGEN = 94, 31              # filas de la lista con vista previa
# el desplegable de la busqueda (17m); "Enlaces", solo si se contaron (REQ-020 D-03)
BUSCABLES = [(COLUMNAS[c], c) for c in (NOMBRE, RUTA, UNIDAD, TAMANO, CREADO, MODIFICADO, TIPO,
                                        HASH, ENLACES)]
# columna de core.seleccion (reglas y patron del Asistente, REQ-013) -> columna de la lista
COLUMNA_DE = {seleccion.NOMBRE: NOMBRE, seleccion.RUTA: RUTA, seleccion.UNIDAD: UNIDAD,
              seleccion.TAMANO: TAMANO, seleccion.CREADO: CREADO,
              seleccion.MODIFICADO: MODIFICADO, seleccion.TIPO_DE_ARCHIVO: TIPO,
              seleccion.HASH: HASH, seleccion.ENLACES: ENLACES}
SIN_MARCAS = "No hay archivos marcados para eliminar."
DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre")


def mensaje_de_marcas(resultado):
    if resultado is None or not resultado.marcados:
        return SIN_MARCAS
    return "%d Archivo(s) Marcado(s) (%s)" % (resultado.marcados,
                                              formato.tamano(resultado.bytes_marcados))


def fecha_larga(instante):
    """"domingo, 6 de diciembre de 2026" (D-04)."""
    t = time.localtime(instante)
    return "%s, %d de %s de %d" % (DIAS[t.tm_wday], t.tm_mday, MESES[t.tm_mon - 1], t.tm_year)


def fecha_y_hora(instante):
    return time.strftime("%d-%m-%Y %H:%M:%S", time.localtime(instante))


def texto_de(a, columna):
    """Lo que se lee en esa columna para el archivo: la lista y la busqueda (REQ-011)."""
    if columna == NOMBRE:
        return ntpath.basename(a.ruta)
    if columna == RUTA:
        return ntpath.dirname(a.ruta).rstrip("\\") + "\\"
    if columna == UNIDAD:
        return rutas.unidad(a.ruta)
    if columna == GRUPO:
        return str(a.grupo)
    if columna == TAMANO:
        return formato.tamano(a.tamano)
    if columna == CREADO:
        return fecha_y_hora(a.creado)
    if columna == MODIFICADO:
        return fecha_y_hora(a.modificado)
    if columna == TIPO:
        return tipo_de_archivo(ntpath.splitext(a.ruta)[1].lower())
    if columna == HASH:
        return a.hash
    if columna == ENLACES:          # 0: no se contaron (REQ-020)
        return str(a.enlaces) if a.enlaces else ""
    return ""


class _InfoDeArchivo(ctypes.Structure):
    _fields_ = [("icono", ctypes.c_void_p), ("indice", ctypes.c_int),
                ("atributos", ctypes.c_uint32), ("nombre", ctypes.c_wchar * 260),
                ("tipo", ctypes.c_wchar * 80)]


@functools.lru_cache(maxsize=None)
def tipo_de_archivo(extension):
    """El nombre que Windows da al tipo (".png" -> "Archivo PNG"); una consulta por extension."""
    if hasattr(ctypes, "windll"):
        info = _InfoDeArchivo()
        normal, nombre_del_tipo, sin_abrir = 0x80, 0x400, 0x10
        if ctypes.windll.shell32.SHGetFileInfoW("x" + extension, normal, ctypes.byref(info),
                                                ctypes.sizeof(info),
                                                nombre_del_tipo | sin_abrir):
            return info.tipo
    return ("Archivo " + extension[1:].upper()).strip()


class _Ejecucion(ctypes.Structure):
    """SHELLEXECUTEINFOW, para pedir el dialogo Propiedades de Windows."""
    _fields_ = [("tamano", ctypes.c_uint32), ("mascara", ctypes.c_ulong),
                ("ventana", ctypes.c_void_p), ("verbo", ctypes.c_wchar_p),
                ("archivo", ctypes.c_wchar_p), ("parametros", ctypes.c_wchar_p),
                ("carpeta", ctypes.c_wchar_p), ("mostrar", ctypes.c_int),
                ("instancia", ctypes.c_void_p), ("lista", ctypes.c_void_p),
                ("clase", ctypes.c_wchar_p), ("clave", ctypes.c_void_p),
                ("tecla", ctypes.c_uint32), ("icono", ctypes.c_void_p),
                ("proceso", ctypes.c_void_p)]


# Las tres abren otra ventana de Windows; ninguna modifica el archivo.

def _abrir(ruta):
    os.startfile(ruta)


def _explorador(ruta):
    subprocess.Popen('explorer /select,"%s"' % ruta)


def _propiedades(ruta):
    por_lista_de_ids, normal = 0xC, 1
    info = _Ejecucion(mascara=por_lista_de_ids, verbo="properties", archivo=ruta,
                      mostrar=normal)
    info.tamano = ctypes.sizeof(info)
    if not ctypes.windll.shell32.ShellExecuteExW(ctypes.byref(info)):
        raise OSError("sin propiedades")


class Modelo(QAbstractTableModel):
    """Una fila por archivo, grupo tras grupo, sobre un Resultado."""

    marcas = Signal()

    def __init__(self):
        super().__init__()
        self.resultado = None
        self._filas = []                # los archivos, grupo tras grupo
        self.sombreado_filas = False
        self.sombreado_grupos = True
        self._iconos = {}               # extension -> icono de Windows
        self._proveedor = QFileIconProvider()
        self._dibujos = {}
        self.con_vista = False          # la columna "Vista previa" (REQ-012)
        self._previas = {}              # ruta -> lo que se pinta en ella, al pintarse

    def fijar(self, resultado):
        self.beginResetModel()
        self._previas.clear()
        self.resultado = resultado
        self._filas = [a for grupo in (resultado.grupos if resultado else ()) for a in grupo]
        self.endResetModel()
        self.marcas.emit()

    def mostrar(self, filas):
        """Solo esas filas: las que dejan pasar los filtros (REQ-010)."""
        self.beginResetModel()
        self._filas = list(filas)
        self.endResetModel()
        self.marcas.emit()

    def filas(self):
        return list(self._filas)

    def fijar_vista(self, con_vista):
        """Pone o quita la columna "Vista previa"; reinicia la lista."""
        if con_vista != self.con_vista:
            self.beginResetModel()
            self.con_vista = con_vista
            self.endResetModel()

    def alto(self, fila):
        """Alto de la fila en la lista con vista previa (17a)."""
        return ALTO_CON_IMAGEN if es_imagen(self._filas[fila].ruta) else ALTO_SIN_IMAGEN

    def previa(self, fila):
        """Lo de "Vista previa": la miniatura, o el icono grande del tipo si no es imagen."""
        ruta = self._filas[fila].ruta
        if ruta not in self._previas:
            leida = cargar(ruta, True)[0] if es_imagen(ruta) else None
            if leida is not None:
                self._previas[ruta] = QPixmap.fromImage(leida.scaled(
                    tema.RESULT_PREVIEW_WIDTH - 2, ALTO_CON_IMAGEN - 2,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation))
            else:
                self._previas[ruta] = self._icono_del_tipo(ruta).pixmap(24, 24)
        return self._previas[ruta]

    def sincronizar(self):
        """Saca las filas de los archivos que ya no estan en el resultado. No reinicia la
        lista: las filas que quedan conservan la seleccion."""
        quedan = {id(a) for grupo in self.resultado.grupos for a in grupo}
        fila = len(self._filas)
        while fila:
            fin = fila
            while fila and id(self._filas[fila - 1]) not in quedan:
                fila -= 1
            if fila < fin:
                self.beginRemoveRows(QModelIndex(), fila, fin - 1)
                del self._filas[fila:fin]
                self.endRemoveRows()
            else:
                fila -= 1
        self.marcas.emit()

    def fijar_sombreados(self, filas, grupos):
        self.sombreado_filas, self.sombreado_grupos = filas, grupos
        self._repintar()

    def _repintar(self):
        if self._filas:
            self.dataChanged.emit(self.index(0, 0),
                                  self.index(len(self._filas) - 1, len(COLUMNAS) - 1))

    def nombres_cambiados(self):
        """Se renombraron archivos (REQ-016): repinta sin reiniciar la lista."""
        self._previas.clear()
        self._repintar()

    def marcas_cambiadas(self):
        """Las marcas cambiaron fuera del modelo (el Asistente)."""
        self._repintar()
        self.marcas.emit()

    def archivo(self, fila):
        return self._filas[fila]

    def empieza_grupo(self, fila):
        return fila > 0 and self._filas[fila].grupo != self._filas[fila - 1].grupo

    def linea_de_grupo(self, fila):
        """La linea negra sobre el grupo: solo con el sombreado de grupos (17c)."""
        return self.sombreado_grupos and self.empieza_grupo(fila)

    def conmutar(self, fila):
        """Marca o desmarca el archivo de la fila; el resultado decide si se puede."""
        a = self.archivo(fila)
        self.resultado.marcar(a, not a.marcado)
        self.dataChanged.emit(self.index(fila, 0), self.index(fila, len(COLUMNAS) - 1))
        self.marcas.emit()

    def fondo(self, fila):
        if self.sombreado_grupos and self._filas[fila].grupo % 2 == 0:
            return tema.STATE_GROUP_ALT
        if self.sombreado_filas and fila % 2:
            return tema.BACKGROUND_PANEL_MUTED
        return tema.BACKGROUND_CONTENT

    def texto(self, fila, columna):
        return texto_de(self._filas[fila], columna)

    def casilla(self, fila):
        """"candado", "aspa" o "casilla": lo que se pinta en la primera columna."""
        a = self.archivo(fila)
        return "candado" if a.protegido else "aspa" if a.marcado else "casilla"

    def _dibujo(self, clave):
        if clave not in self._dibujos:
            nombre, color = {"candado": ("lock", tema.BRAND_DANGER),
                             "aspa": ("x", tema.TEXT_PRIMARY),
                             "casilla": ("square", tema.BORDER_CHECKBOX),
                             "carpeta": ("folder", tema.ICON_FOLDER),
                             "unidad": ("monitor", tema.ICON_BLUE)}[clave]
            self._dibujos[clave] = imagen(nombre, color, tema.LIST_ICON,
                                          3 if clave == "aspa" else 2)
        return self._dibujos[clave]

    def _icono_del_tipo(self, ruta):
        extension = ntpath.splitext(ruta)[1].lower()
        if extension not in self._iconos:
            self._iconos[extension] = self._proveedor.icon(QFileInfo(ruta))
        return self._iconos[extension]

    # ---- lo que pide la vista ----

    def rowCount(self, padre=QModelIndex()):
        return 0 if padre.isValid() else len(self._filas)

    def columnCount(self, padre=QModelIndex()):
        return 0 if padre.isValid() else len(COLUMNAS) + self.con_vista

    def headerData(self, seccion, orientacion, rol=Qt.ItemDataRole.DisplayRole):
        if orientacion == Qt.Orientation.Horizontal:
            if rol == Qt.ItemDataRole.DisplayRole:
                return "Vista previa" if seccion == VISTA else COLUMNAS[seccion]
            if rol == Qt.ItemDataRole.TextAlignmentRole:
                return Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        return None

    def data(self, indice, rol=Qt.ItemDataRole.DisplayRole):
        fila, columna = indice.row(), indice.column()
        if rol == Qt.ItemDataRole.DisplayRole:
            return self.texto(fila, columna)
        if rol == Qt.ItemDataRole.BackgroundRole:
            return QColor(self.fondo(fila))
        if rol == Qt.ItemDataRole.DecorationRole:
            if columna == CASILLA:
                return self._dibujo(self.casilla(fila))
            if columna == NOMBRE:
                return self._icono_del_tipo(self.archivo(fila).ruta)
            if columna == RUTA:
                return self._dibujo("carpeta")
            if columna == UNIDAD:
                return self._dibujo("unidad")
        if rol == Qt.ItemDataRole.FontRole:
            if self.archivo(fila).marcado:      # cursiva tachada, en toda la fila (15d)
                fuente = QFont()
                fuente.setItalic(True)
                fuente.setStrikeOut(True)
                return fuente
        if rol == Qt.ItemDataRole.TextAlignmentRole and columna in (GRUPO, ENLACES):
            return Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        return None


class _Delegado(QStyledItemDelegate):
    """Lo normal, mas la linea negra de 1 px sobre la primera fila de cada grupo."""

    def paint(self, pintor, opcion, indice):
        super().paint(pintor, opcion, indice)
        if indice.column() == VISTA:                    # centrado en su celda (17a)
            dibujo = indice.model().previa(indice.row())
            caja = QStyle.alignedRect(Qt.LayoutDirection.LeftToRight,
                                      Qt.AlignmentFlag.AlignCenter,
                                      dibujo.deviceIndependentSize().toSize(), opcion.rect)
            pintor.drawPixmap(caja.topLeft(), dibujo)
        if indice.model().linea_de_grupo(indice.row()):
            pintor.save()
            pintor.setPen(QPen(QColor(tema.TEXT_PRIMARY), 1))
            pintor.drawLine(opcion.rect.topLeft(), opcion.rect.topRight())
            pintor.restore()


def _insignia(nombre):
    """Embudo y "N filtrados": en la barra superior y en la de estado (17n, 19a)."""
    caja = QFrame()
    caja.setObjectName(nombre)
    fila = QHBoxLayout(caja)
    fila.setContentsMargins(6, 0, 8, 0)
    fila.setSpacing(4)
    dibujo = QLabel()
    dibujo.setPixmap(imagen("funnel", tema.TEXT_SECONDARY, 16))
    caja.texto = QLabel()
    fila.addWidget(dibujo)
    fila.addWidget(caja.texto)
    caja.hide()
    return caja


class BarraEstado(QFrame):
    def __init__(self):
        super().__init__()
        self.setFixedHeight(tema.STATUS_BAR_HEIGHT)
        dibujo = QLabel()
        dibujo.setPixmap(imagen("fingerprint", tema.TEXT_ON_BRAND, 20))
        self.modo = QLabel("Modo Regular (Hash)")
        self.recuento, self.tamano, self.fecha = QLabel(), QLabel(), QLabel()
        self.recuento.setObjectName("cifra")
        self.tamano.setObjectName("cifra")
        self.seleccion = QLabel()
        caja = QFrame()
        caja.setObjectName("seleccion")
        caja.setFixedHeight(tema.STATUS_BAR_HEIGHT - 8)
        interior = QHBoxLayout(caja)
        interior.setContentsMargins(8, 0, 8, 0)
        interior.setSpacing(8)
        casilla = QLabel()
        casilla.setPixmap(imagen("square", tema.BORDER_CONTROL, 14))
        interior.addWidget(casilla)
        interior.addWidget(self.seleccion)
        self.filtrados = _insignia("insignia")
        self.filtrados.setFixedHeight(tema.STATUS_BAR_HEIGHT - 8)
        fila = QHBoxLayout(self)
        fila.setContentsMargins(8, 0, 16, 0)
        fila.setSpacing(8)
        for w in (dibujo, self.modo, self.recuento, self.tamano):
            fila.addWidget(w)
            fila.addSpacing(8 if w is not dibujo else 0)
        fila.addWidget(self.fecha)
        fila.addStretch()
        fila.addWidget(self.filtrados)
        fila.addSpacing(24)
        fila.addWidget(caja)

    def fijar(self, resultado):
        hay = resultado is not None
        self.recuento.setText("%d archivos" % (resultado.en_grupos if hay else 0))
        self.tamano.setText(formato.tamano(resultado.bytes_en_grupos if hay else 0))
        self.fecha.setText(fecha_larga(resultado.terminado) if hay else "")

    def fijar_seleccion(self, n):
        self.seleccion.setText("%d Seleccionado" % n)

    def fijar_filtrados(self, n):
        """None: sin filtros, la insignia no se ve."""
        self.filtrados.setVisible(n is not None)
        self.filtrados.texto.setText("%d filtrados" % (n or 0))


class Duplicados(QWidget):
    lista_cambiada = Signal()       # se quitaron filas: cambia el recuento de la pestana

    def __init__(self, carpeta_ajustes=None):
        super().__init__()
        self._carpeta = carpeta_ajustes
        self.menu = None                # el menu de fila abierto por ultima vez
        self.filtrado = Filtros()       # los filtros activos (REQ-010); no se recuerdan
        self.modelo = Modelo()
        self.lista = self._lista()
        self.barra = BarraEstado()
        self.panel = Asistente(carpeta_ajustes)
        self.panel.ambito = self._ambito
        self.panel.texto_de = lambda a, columna: texto_de(a, COLUMNA_DE[columna])
        self.panel.fila = self.actual
        self.panel.cambio.connect(self.modelo.marcas_cambiadas)
        self.panel.cerrado.connect(lambda: self._abrir_asistente(False))
        self.modelo.marcas.connect(self._al_cambiar_las_marcas)
        self.lista.clicked.connect(self._al_pulsar)
        self.lista.selectionModel().selectionChanged.connect(self._al_seleccionar)
        self.modelo.modelReset.connect(self._al_seleccionar)
        self.lista.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.lista.customContextMenuRequested.connect(self._al_pedir_menu)
        self.lista.doubleClicked.connect(lambda i: i.column() != CASILLA and self.abrir())
        self.atajos = {}                # Supr y Ctrl+H llegan con su REQ (D-04)
        for teclas, hacer in (
                ("Return", self.abrir), ("Enter", self.abrir),
                ("Ctrl+Return", self._con_una(self.mostrar_carpeta)),
                ("Ctrl+Enter", self._con_una(self.mostrar_carpeta)),
                ("Shift+Del", self.quitar_seleccionados), ("Ctrl+Del", self.quitar_marcados),
                ("Ctrl+Shift+Del", self._con_una(self.quitar_arbol)),
                ("F6", lambda: self.copiar("todo")), ("Ctrl+F6", lambda: self.copiar("ruta")),
                ("Shift+F6", lambda: self.copiar("nombre")), ("F5", self.actualizar_lista),
                ("Ctrl+P", self.propiedades), ("F4", lambda: self.abrir_previsualizar(True)),
                ("F2", self._con_una(self.renombrar_uno))):
            atajo = QShortcut(QKeySequence(teclas), self.lista)
            atajo.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            atajo.activated.connect(hacer)
            self.atajos[teclas] = atajo

        self.busqueda = Busqueda(self, BUSCABLES)
        self.busqueda.cerrado.connect(lambda: self.abrir_busqueda(False))
        self.busqueda.hide()
        self.reproductor = Reproductor()
        self.reproductor.cerrado.connect(lambda: self.abrir_reproductor(False))
        self.reproductor.ampliado.connect(self._ampliar_reproductor)
        self.reproductor.hide()
        self.mosaico = Mosaico(self)
        f2 = QShortcut(QKeySequence("F2"), self.mosaico)       # tambien en miniaturas (REQ-016)
        f2.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        f2.activated.connect(self._con_una(self.renombrar_uno))
        self.pila = QStackedWidget()
        self.pila.addWidget(self.lista)
        self.pila.addWidget(self.mosaico)
        self.modelo.modelReset.connect(self._alturas)
        self.modo = 0
        self._altas = False             # hay filas con el alto de la vista previa
        self.derecha = QVBoxLayout()
        self.derecha.setSpacing(4)
        self.derecha.addWidget(self.busqueda)
        self.derecha.addWidget(self.pila, 1)
        self.derecha.addWidget(self.reproductor)
        centro = QHBoxLayout()
        centro.setContentsMargins(4, 0, 4, 0)
        centro.setSpacing(8)
        centro.addLayout(self._columna_de_iconos())
        centro.addWidget(self.panel)
        centro.addLayout(self.derecha, 1)
        pagina = QVBoxLayout(self)
        pagina.setContentsMargins(0, 6, 0, 0)
        pagina.setSpacing(6)
        pagina.addLayout(self._barra_superior())
        pagina.addLayout(centro, 1)
        pagina.addWidget(self.barra)

        datos = ajustes.leer(self._carpeta)
        self.rangos = {c: menu_filtros.rango_guardado(datos, c) for c in menu_filtros.RANGOS}
        grupos = datos.get("sombreado_grupos") is not False
        self.sombreado_grupos.setChecked(grupos)        # si vienen los dos, gana el de grupos
        self.sombreado_filas.setChecked(datos.get("sombreado_filas") is True and not grupos)
        self._aplicar_sombreados()
        self.sombreado_filas.toggled.connect(       # son excluyentes (17c)
            lambda marcado: marcado and self.sombreado_grupos.setChecked(False))
        self.sombreado_grupos.toggled.connect(
            lambda marcado: marcado and self.sombreado_filas.setChecked(False))
        self.sombreado_filas.toggled.connect(self._al_cambiar_los_sombreados)
        self.sombreado_grupos.toggled.connect(self._al_cambiar_los_sombreados)
        self._abrir_asistente(datos.get("asistente_abierto") is not False, recordar=False)
        for boton in (self.asistente, self.laterales[0]):
            boton.clicked.connect(self._abrir_asistente)
        guardadas = datos.get("previsualizar")
        self.previa = Previsualizar(self, guardadas if isinstance(guardadas, dict) else {})
        self.previa.cerrada.connect(lambda: self.abrir_previsualizar(False))
        self.previa.casillas_cambiadas.connect(self._guardar_casillas)
        self.modelo.marcas.connect(self.previa.refrescar_marcas)
        self.laterales[1].clicked.connect(self.abrir_previsualizar)
        self.laterales[2].clicked.connect(self.abrir_reproductor)
        self.laterales[3].clicked.connect(self.abrir_busqueda)
        guardado = datos.get("modo_de_lista")
        self.fijar_modo(MODOS.index(guardado) if guardado in MODOS else 0, recordar=False)
        self.fijar(None)

    def fijar(self, resultado):
        """El resultado del ultimo analisis (None si no hay): reemplaza la lista y quita los
        filtros; "Mostrar todos los archivos..." es un modo y se queda."""
        self.filtrado = Filtros(grupos_enteros=self.filtrado.grupos_enteros)
        self.previa.olvidar()
        self.modelo.fijar(resultado)
        self.barra.fijar(resultado)
        self.panel.fijar(resultado)
        self._enlaces()
        self.aplicar_filtros()

    def con_enlaces(self):
        return bool(self.modelo.resultado and self.modelo.resultado.con_enlaces)

    def _enlaces(self):
        """La columna "Enlaces" y su opcion en la busqueda, solo si se contaron (D-03)."""
        con = self.con_enlaces()
        self.lista.setColumnHidden(ENLACES, not con)
        combo = self.busqueda.columna
        i = [c for _, c in BUSCABLES].index(ENLACES)
        combo.model().item(i).setEnabled(con)
        if not con and combo.currentIndex() == i:
            combo.setCurrentIndex(0)

    # ---- armado ----

    def _barra_superior(self):
        rotulo = QLabel("Archivos duplicados")
        rotulo.setObjectName("rotuloPagina")
        self.asistente = QPushButton("Asistente de Selección")
        self.asistente.setObjectName("asistente")
        self.asistente.setIcon(icono("user-search", tema.TEXT_SECONDARY, 20))
        self.asistente.setCheckable(True)
        self.modos = []
        for i, nombre in enumerate(("rows-3", "list", "layout-grid")):
            modo = QPushButton()
            modo.setObjectName("modo")
            modo.setIcon(icono(nombre, tema.ICON_BLUE if i == 2 else tema.TEXT_SECONDARY, 20))
            modo.setCheckable(True)
            modo.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            modo.clicked.connect(lambda _=False, m=i: self.fijar_modo(m))
            self.modos.append(modo)
        self.vista = QPushButton("Vista")
        self.vista.setObjectName("desplegable")
        self.vista.setIcon(icono("eye", tema.TEXT_SECONDARY, 20))
        self.vista.setMenu(self._menu_vista())
        self.filtros = QPushButton("₀ Filtros")
        self.filtros.setObjectName("desplegable")
        self.filtros.setIcon(icono("funnel", tema.TEXT_SECONDARY, 20))
        self.filtros.setMenu(menu_filtros.MenuFiltros(self))
        self.actualizar = QPushButton("Actualizar Filtros")
        self.actualizar.setIcon(icono("refresh-cw", tema.TEXT_SECONDARY, 18))
        self.actualizar.clicked.connect(self.aplicar_filtros)
        self.limpiar = QPushButton(menu_filtros.LIMPIAR)
        self.limpiar.setIcon(icono("funnel-x", tema.TEXT_SECONDARY, 18))
        self.limpiar.clicked.connect(self.limpiar_filtros)
        self.filtradas = _insignia("filtradas")
        info = QLabel()
        info.setPixmap(imagen("info", tema.ICON_BLUE, 18))
        self.mensaje = QLabel(SIN_MARCAS)
        self.mensaje.setObjectName("mensaje")

        fila = QHBoxLayout()
        fila.setContentsMargins(16, 0, 8, 0)
        fila.setSpacing(6)
        fila.addWidget(rotulo)
        fila.addSpacing(14)
        for boton in (self.asistente, *self.modos, self.vista, self.filtros, self.actualizar,
                      self.limpiar, self.filtradas):
            if isinstance(boton, QPushButton):
                boton.setIconSize(QSize(20, 20))
            boton.setFixedHeight(tema.LIST_MODE_BUTTON)
            fila.addWidget(boton)
        fila.addSpacing(8)
        fila.addWidget(info)
        fila.addWidget(self.mensaje)
        fila.addStretch()
        return fila

    def _menu_vista(self):
        menu = QMenu(self)
        self.detalles = QAction("Vista de detalles", menu, checkable=True)
        self.detalles.triggered.connect(lambda: self.fijar_modo(0))
        self.miniaturas = QAction("Vista de miniaturas", menu, checkable=True)
        self.miniaturas.triggered.connect(lambda: self.fijar_modo(2))
        self.sombreado_filas = QAction("Sombreado alterno de filas", menu, checkable=True)
        self.sombreado_grupos = QAction("Sombreado alterno de grupos", menu, checkable=True)
        menu.addActions([self.detalles, self.miniaturas])
        menu.addSeparator()
        menu.addActions([self.sombreado_filas, self.sombreado_grupos])
        return menu

    def _columna_de_iconos(self):
        columna = QVBoxLayout()
        columna.setSpacing(4)
        self.laterales = []
        for nombre in ("user-search", "image", "circle-play", "search", None):
            boton = QPushButton("" if nombre else "?")
            boton.setObjectName("lateral")
            if nombre:
                boton.setIcon(icono(nombre, tema.TEXT_SECONDARY, 28))
                boton.setIconSize(QSize(28, 28))
            boton.setEnabled(nombre is not None)       # la ayuda no tiene REQ
            boton.setCheckable(True)
            self.laterales.append(boton)
            columna.addWidget(boton)
        columna.addStretch()
        return columna

    def _lista(self):
        lista = QTableView()
        lista.setModel(self.modelo)
        lista.setItemDelegate(_Delegado(lista))
        lista.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        lista.setSelectionMode(QTableView.SelectionMode.ExtendedSelection)
        lista.setEditTriggers(QTableView.EditTrigger.NoEditTriggers)
        lista.setShowGrid(False)
        lista.setWordWrap(False)
        lista.setIconSize(QSize(tema.LIST_ICON, tema.LIST_ICON))
        lista.setHorizontalScrollMode(QTableView.ScrollMode.ScrollPerPixel)
        filas = lista.verticalHeader()
        filas.hide()
        filas.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        filas.setDefaultSectionSize(tema.GRID_ROW_HEIGHT)
        cabecera = lista.horizontalHeader()
        cabecera.setHighlightSections(False)
        cabecera.setMinimumSectionSize(tema.RESULT_COLUMN_WIDTHS[CASILLA])
        for columna, ancho in enumerate(tema.RESULT_COLUMN_WIDTHS):
            cabecera.resizeSection(columna, ancho)
        cabecera.setSectionResizeMode(CASILLA, QHeaderView.ResizeMode.Fixed)
        return lista

    # ---- lo que pasa ----

    def _al_pulsar(self, indice):
        if indice.column() == CASILLA:
            self.modelo.conmutar(indice.row())

    # ---- menu de fila y atajos (REQ-009) ----

    def menu_de(self, fila):
        """El menu de esa fila. Si no estaba seleccionada pasa a ser la unica; si lo
        estaba, la seleccion se conserva (SPEC 12.14)."""
        indice = self.modelo.index(fila, NOMBRE)
        seleccion_de_filas = self.lista.selectionModel()
        if not seleccion_de_filas.isRowSelected(fila):
            seleccion_de_filas.select(indice, QItemSelectionModel.SelectionFlag.ClearAndSelect
                                      | QItemSelectionModel.SelectionFlag.Rows)
        seleccion_de_filas.setCurrentIndex(indice, QItemSelectionModel.SelectionFlag.NoUpdate)
        if self.menu is not None:
            self.menu.deleteLater()
        self.menu = menu_fila.menu(self)
        return self.menu

    def _al_pedir_menu(self, punto):
        indice = self.lista.indexAt(punto)
        if indice.isValid():
            self.menu_de(indice.row()).popup(self.lista.viewport().mapToGlobal(punto))

    def seleccionados(self):
        """Los archivos de las filas seleccionadas, en el orden de la lista."""
        filas = sorted(i.row() for i in self.lista.selectionModel().selectedRows())
        return [self.modelo.archivo(f) for f in filas]

    def actual(self):
        """El archivo de la "fila pulsada": la fila actual si esta seleccionada."""
        elegidos = self.seleccionados()
        indice = self.lista.currentIndex()
        if indice.isValid() and any(a is self.modelo.archivo(indice.row()) for a in elegidos):
            return self.modelo.archivo(indice.row())
        return elegidos[0] if elegidos else None

    def _con_una(self, hacer):
        """Para los atajos de entradas que el menu de varias filas no tiene (D-11)."""
        return lambda: len(self.seleccionados()) == 1 and hacer()

    def _con_los_que_se_puede(self, archivos, hacer):
        fallan = []
        for a in archivos:
            try:
                if not os.path.isfile(a.ruta):
                    raise OSError("no existe")
                hacer(a.ruta)
            except OSError:
                fallan.append(a.ruta)
        if fallan:
            self._avisar("No se pudo abrir:\n%s\n\nPuede que el archivo ya no exista."
                         % "\n".join(fallan))

    def _avisar(self, texto):
        QMessageBox.warning(self, self.window().windowTitle(), texto)

    def abrir(self):
        """Cada fila seleccionada, con el programa asociado en Windows."""
        self._con_los_que_se_puede(self.seleccionados(), _abrir)

    def mostrar_carpeta(self):
        if self.actual():
            self._con_los_que_se_puede([self.actual()], _explorador)

    def propiedades(self):
        if self.actual():
            self._con_los_que_se_puede([self.actual()], _propiedades)

    def copiar(self, que):
        """Al portapapeles, una linea por fila: "todo" (ruta y nombre), "ruta" o "nombre"."""
        parte = {"todo": lambda r: r, "nombre": ntpath.basename,
                 "ruta": lambda r: ntpath.dirname(r).rstrip("\\") + "\\"}[que]
        elegidos = self.seleccionados()
        if elegidos:
            QApplication.clipboard().setText("\n".join(parte(a.ruta) for a in elegidos))

    def marcar_donde(self, referencia, alcance, valor=True):
        self.panel.operar(lambda r: seleccion.marcar_donde(r, referencia, alcance, valor))

    def marcar_seleccionados(self, valor=True):
        elegidos = self.seleccionados()
        self.panel.operar(lambda r: seleccion.marcar_estos(r, elegidos, valor))

    def desmarcar_todo(self):
        self.panel.operar(seleccion.desmarcar_todo)

    def invertir(self):
        self.panel.operar(seleccion.invertir)

    def proteger(self, carpeta, valor=True):
        """Protege o desprotege la carpeta con sus subcarpetas; se recuerda en los ajustes.

        La proteccion de la ruta de busqueda se lee de las rutas guardadas en este momento.
        """
        datos = ajustes.leer(self._carpeta)
        ordenes = rutas.ordenar(rutas.ordenes_de_ajustes(datos.get("carpetas_protegidas")),
                                carpeta, valor)
        datos["carpetas_protegidas"] = rutas.ordenes_a_ajustes(ordenes)
        ajustes.guardar(datos, self._carpeta)
        de_busqueda = rutas.de_ajustes(datos.get("rutas"))
        resultado = self.modelo.resultado           # entero: tambien las filas ocultas
        self.panel.operar(lambda _: resultado.proteger(carpeta, de_busqueda, ordenes))

    def quitar(self, archivos):
        """Quita filas de la lista; el disco no se toca (tambien tras eliminar, REQ-014)."""
        if not archivos:
            return
        seleccion.quitar(self.modelo.resultado, archivos)
        self.modelo.sincronizar()
        self.barra.fijar(self.modelo.resultado)
        self._indicadores()
        self._al_seleccionar()
        self.lista_cambiada.emit()

    def quitar_seleccionados(self):
        self.quitar(self.seleccionados())

    def quitar_marcados(self):
        resultado = self.modelo.resultado
        self.quitar([a for g in resultado.grupos for a in g if a.marcado] if resultado else [])

    def quitar_arbol(self, carpeta=None):
        """Las filas de la carpeta (por defecto, la de la fila pulsada) y sus subcarpetas."""
        if carpeta is None and self.actual():
            carpeta = ntpath.dirname(self.actual().ruta)
        if carpeta:
            self.quitar([a for g in self.modelo.resultado.grupos for a in g
                          if rutas.dentro(a.ruta, carpeta)])

    # ---- renombrar (REQ-016) ----

    def pedir_nombre(self, nombre):
        """Dialogo "Renombrar archivo" (D-03); el nombre nuevo o None. Los tests la sustituyen."""
        dialogo = QDialog(self)
        dialogo.setWindowTitle("Renombrar archivo")
        campo = QLineEdit(nombre)
        campo.setMinimumWidth(360)
        campo.setSelection(0, len(ntpath.splitext(nombre)[0]))
        botones = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                                   | QDialogButtonBox.StandardButton.Cancel)
        botones.button(QDialogButtonBox.StandardButton.Ok).setText("Aceptar")
        botones.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        botones.accepted.connect(dialogo.accept)
        botones.rejected.connect(dialogo.reject)
        caja = QVBoxLayout(dialogo)
        caja.addWidget(campo)
        caja.addWidget(botones)
        return campo.text() if dialogo.exec() else None

    def renombrar_uno(self):
        """"Renombrar Archivo" (F2): solo con una fila; pasa por core.acciones."""
        a = self.actual()
        if a is None:
            return
        nombre = self.pedir_nombre(ntpath.basename(a.ruta))
        if nombre is None or nombre == ntpath.basename(a.ruta):
            return
        try:
            nueva = acciones.renombrar_uno(a, nombre)
        except OSError as e:
            self._avisar("No se pudo renombrar %s: %s" % (a.ruta, e.strerror or e.args[0]))
            return
        self.renombrados([(a, nueva)])

    def renombrados(self, cambios):
        """Los archivos tienen otro nombre en disco: la lista lo refleja; marcas igual."""
        for a, nueva in cambios:
            a.ruta = nueva
        self.modelo.nombres_cambiados()
        self.mosaico._cambio_la_lista()
        self._al_seleccionar()

    def actualizar_lista(self):
        """Quita las filas de los archivos que ya no estan en el disco; no analiza."""
        if self.modelo.resultado is not None:
            self.quitar(seleccion.ausentes(self.modelo.resultado))

    # ---- filtros (REQ-010) ----

    def poner_filtro(self, campo, valor):
        """Activa ese filtro con ese valor; si ya lo tenia, lo quita (las casillas de marcas
        y los predefinidos son excluyentes: el valor nuevo sustituye al anterior)."""
        if campo != "grupos_enteros" and getattr(self.filtrado, campo) == valor:
            valor = None
        setattr(self.filtrado, campo, valor)
        self.aplicar_filtros()

    def alternar_rango(self, campo):
        activo = getattr(self.filtrado, campo) is not None
        self.poner_filtro(campo, None if activo
                          else menu_filtros.limites(campo, self.rangos[campo]))

    def fijar_rango(self, campo, rango):
        """El OK del dialogo: guarda el rango y deja el filtro activo con el."""
        rango = menu_filtros.ordenado(campo, rango)
        self.rangos[campo] = rango
        datos = ajustes.leer(self._carpeta)
        datos["filtro_" + campo] = rango
        ajustes.guardar(datos, self._carpeta)
        setattr(self.filtrado, campo, menu_filtros.limites(campo, rango))
        self.aplicar_filtros()

    def editar_rango(self, campo):
        dialogo = menu_filtros.DialogoRango(campo, self.rangos[campo], self)
        if dialogo.exec():
            self.fijar_rango(campo, dialogo.rango())

    def filtrar_seleccion(self):
        if self.filtrado.seleccion is not None:
            self.poner_filtro("seleccion", None)
        elif self.seleccionados():
            self.poner_filtro("seleccion", frozenset(id(a) for a in self.seleccionados()))

    def filtrar_ruta(self, carpeta, arbol=False):
        self.poner_filtro("ruta", (carpeta, arbol))

    def filtrar_grupo(self, grupo):
        self.poner_filtro("grupo", grupo)

    def filtrar_tipo(self, ruta):
        self.poner_filtro("tipo", ntpath.splitext(ruta)[1].lower())

    def limpiar_filtros(self):
        self.filtrado = Filtros(grupos_enteros=self.filtrado.grupos_enteros)
        self.aplicar_filtros()

    def aplicar_filtros(self):
        """Vuelve a mirar que filas pasan ("Actualizar Filtros"); cambiar una marca no lo hace."""
        resultado = self.modelo.resultado
        self.modelo.mostrar(visibles(resultado, self.filtrado) if resultado else [])
        self._indicadores()

    def _indicadores(self):
        n, activo = self.modelo.rowCount(), self.filtrado.activos() > 0
        self.filtros.setText(menu_filtros.subindice(self.filtrado.activos()) + " Filtros")
        for w in (self.actualizar, self.limpiar, self.filtradas):
            w.setVisible(activo)
        self.filtradas.texto.setText("%d filtrados" % n)
        self.barra.fijar_filtrados(n if activo else None)
        self.panel.mostrar_filtrado(activo)
        self.busqueda.actualizar()

    def _ambito(self):
        """Sobre que opera el Asistente: con filtro, solo las filas a la vista (D-03)."""
        if self.filtrado.activos() and self.modelo.resultado is not None:
            return vista(self.modelo.resultado, self.modelo.filas())
        return None

    def _abrir_asistente(self, abierto, recordar=True):
        """Los dos botones y la "✕" del panel lo abren y lo cierran; se recuerda (D-07)."""
        self.panel.setVisible(abierto)
        self.asistente.setChecked(abierto)
        self.laterales[0].setChecked(abierto)
        if recordar:
            datos = ajustes.leer(self._carpeta)
            datos["asistente_abierto"] = abierto
            ajustes.guardar(datos, self._carpeta)

    def _al_cambiar_las_marcas(self):
        self.mensaje.setText(mensaje_de_marcas(self.modelo.resultado))

    def _al_seleccionar(self, *_):
        self.barra.fijar_seleccion(len(self.lista.selectionModel().selectedRows()))
        if self.previa.isVisible():
            self.previa.mostrar(self.actual())

    # ---- paneles (REQ-011) ----

    def texto_de(self, archivo, columna):
        return texto_de(archivo, columna)

    def grupos_a_la_vista(self):
        """Los archivos de la lista, en grupos y en su orden."""
        grupos = []
        for a in self.modelo.filas():
            if grupos and grupos[-1][0].grupo == a.grupo:
                grupos[-1].append(a)
            else:
                grupos.append([a])
        return grupos

    def seleccionar_fila(self, fila):
        indice = self.modelo.index(fila, NOMBRE)
        self.lista.selectionModel().setCurrentIndex(
            indice, QItemSelectionModel.SelectionFlag.ClearAndSelect
            | QItemSelectionModel.SelectionFlag.Rows)
        self.lista.scrollTo(indice)

    def seleccionar_archivo(self, archivo):
        filas = self.modelo.filas()
        fila = next((i for i, a in enumerate(filas) if a is archivo), None)
        if fila is not None:
            self.seleccionar_fila(fila)

    def marcar_archivo(self, archivo, valor):
        """Desde Previsualizar; el resultado decide si se puede (protegidos)."""
        self.modelo.resultado.marcar(archivo, valor)
        self.modelo.marcas_cambiadas()

    def filtrar_texto(self, texto, ids):
        """"Usar como filtro": conserva la seleccion que siga a la vista (SPEC 12.16)."""
        elegidos, actual = self.seleccionados(), self.actual()
        self.filtrado.texto = (texto, ids)
        self.aplicar_filtros()
        filas = {id(a): i for i, a in enumerate(self.modelo.filas())}
        marcas = self.lista.selectionModel()
        for a in elegidos:
            if id(a) in filas:
                marcas.select(self.modelo.index(filas[id(a)], NOMBRE),
                              QItemSelectionModel.SelectionFlag.Select
                              | QItemSelectionModel.SelectionFlag.Rows)
        if actual is not None and id(actual) in filas:
            marcas.setCurrentIndex(self.modelo.index(filas[id(actual)], NOMBRE),
                                   QItemSelectionModel.SelectionFlag.NoUpdate)

    def abrir_busqueda(self, abierto):
        self.busqueda.setVisible(abierto)
        self.laterales[3].setChecked(abierto)
        if abierto:
            self.busqueda.campo.setFocus()

    def abrir_previsualizar(self, abierto):
        """Previsualizar y el reproductor son excluyentes (20r)."""
        if abierto:
            self.abrir_reproductor(False)
        self.laterales[1].setChecked(abierto)
        self.lista.setProperty("previa", abierto)        # otro amarillo para la seleccion (17g)
        self.lista.style().unpolish(self.lista)
        self.lista.style().polish(self.lista)
        if abierto:
            self.previa.mostrar(self.actual())
            self.previa.show()
            self.previa.raise_()
        elif self.previa.isVisible():
            self.previa.hide()

    def abrir_reproductor(self, abierto):
        if abierto:
            self.abrir_previsualizar(False)
        elif self.reproductor.flotante():
            self._ampliar_reproductor(False)
        self.laterales[2].setChecked(abierto)
        self.reproductor.setVisible(abierto)

    def _ampliar_reproductor(self, flotante):
        """"Ampliar" saca la franja a una ventana; "contraer" la devuelve (20j)."""
        visible = not self.reproductor.isHidden()
        if flotante:
            self.derecha.removeWidget(self.reproductor)
            self.reproductor.setParent(self, Qt.WindowType.Window)
        else:
            self.reproductor.setParent(self, Qt.WindowType.Widget)
            self.derecha.addWidget(self.reproductor)
        self.reproductor.como_ventana(flotante)
        self.reproductor.setVisible(visible)

    # ---- modos de lista (REQ-012) ----

    def fijar_modo(self, modo, recordar=True):
        """0 detalles, 1 lista con vista previa, 2 miniaturas: uno solo y se recuerda.
        Las marcas se conservan; al pasar a miniaturas se pierde la seleccion (20k)."""
        for i, boton in enumerate(self.modos):
            boton.setChecked(i == modo)
        self.detalles.setChecked(modo == 0)            # la vista previa no va en el menu
        self.miniaturas.setChecked(modo == 2)
        if modo == 2 and self.modo != 2:
            self.lista.clearSelection()
        self.modo = modo
        self.modelo.fijar_vista(modo == 1)
        cabecera = self.lista.horizontalHeader()
        if modo == 1:
            cabecera.moveSection(cabecera.visualIndex(VISTA), NOMBRE)
            cabecera.resizeSection(VISTA, tema.RESULT_PREVIEW_WIDTH)
        self._enlaces()
        self._alturas()
        self.pila.setCurrentIndex(1 if modo == 2 else 0)
        if recordar:
            datos = ajustes.leer(self._carpeta)
            datos["modo_de_lista"] = MODOS[modo]
            ajustes.guardar(datos, self._carpeta)

    def _alturas(self):
        """Con vista previa, las filas de imagen son mas altas (17a)."""
        if self.modelo.con_vista or self._altas:
            for fila in range(self.modelo.rowCount()):
                self.lista.setRowHeight(fila, self.modelo.alto(fila) if self.modelo.con_vista
                                        else tema.GRID_ROW_HEIGHT)
        self._altas = self.modelo.con_vista

    def _guardar_casillas(self, valores):
        datos = ajustes.leer(self._carpeta)
        datos["previsualizar"] = valores
        ajustes.guardar(datos, self._carpeta)

    def _aplicar_sombreados(self):
        self.modelo.fijar_sombreados(self.sombreado_filas.isChecked(),
                                     self.sombreado_grupos.isChecked())

    def _al_cambiar_los_sombreados(self):
        self._aplicar_sombreados()
        datos = ajustes.leer(self._carpeta)
        datos["sombreado_filas"] = self.sombreado_filas.isChecked()
        datos["sombreado_grupos"] = self.sombreado_grupos.isChecked()
        ajustes.guardar(datos, self._carpeta)
