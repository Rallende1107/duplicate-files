"""Pagina Ubicacion de busqueda (REQ-005): arbol de carpetas y tabla de rutas por unidad.

Las reglas de las rutas viven en core.rutas; aqui solo se eligen, se pintan y se guardan.
"Buscar duplicados" y "Mostrar archivos" van deshabilitados hasta su REQ (D-01), igual que
"Crear carpeta virtual". La zona "Opciones avanzadas de busqueda" todavia no se muestra.
"""

import ntpath
import os
from pathlib import PureWindowsPath

from PySide6.QtCore import QSize, QStandardPaths, QStorageInfo, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (QCheckBox, QHBoxLayout, QLabel, QLineEdit, QMenu,
                               QMessageBox, QProgressBar, QPushButton, QSplitter,
                               QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from core import ajustes, formato, rutas
from gui import tema
from gui.componentes import Cabecera, icono, imagen
from main import __app_name__

_LUGAR = QStandardPaths.StandardLocation
CARPETAS_DE_USUARIO = (
    ("Escritorio", _LUGAR.DesktopLocation), ("Documentos", _LUGAR.DocumentsLocation),
    ("Imágenes", _LUGAR.PicturesLocation), ("Música", _LUGAR.MusicLocation),
    ("Vídeos", _LUGAR.MoviesLocation), ("Descargas", _LUGAR.DownloadLocation),
)
COLUMNAS = ("Rutas de búsqueda", "Estado", "Protegido", "Analizar Subcarpetas",
            "Buscar duplicados", "Mostrar archivos", "")       # la ultima, de relleno
_DATO = Qt.ItemDataRole.UserRole


def _unidad(ruta):
    return ntpath.splitdrive(ruta)[0].upper() + "\\"


def _con_barra(ruta):
    return ruta.rstrip("\\") + "\\"


class Conmutador(QPushButton):
    """Boton de celda con icono y valor ("Si", "No", "Incluido(s)")."""

    def __init__(self, texto, nombre_icono, color):
        super().__init__(texto)
        self.setIcon(icono(nombre_icono, color))
        self.setFixedSize(tema.TOGGLE_WIDTH, tema.TOGGLE_HEIGHT)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)


class Flecha(QPushButton):
    """Boton de anadir o quitar, entre los dos paneles."""

    def __init__(self, nombre_icono):
        super().__init__()
        self.setIcon(icono(nombre_icono, tema.BRAND_SECONDARY, 22))
        self.setIconSize(QSize(22, 22))
        self.setFixedSize(tema.ARROW_BUTTON_WIDTH, tema.ARROW_BUTTON_HEIGHT)


class Medida(QProgressBar):
    """Barra de ocupacion de una unidad."""

    def __init__(self, porcentaje):
        super().__init__()
        self.setRange(0, 100)
        self.setValue(porcentaje)
        self.setTextVisible(False)
        self.setFixedSize(tema.METER_WIDTH, tema.METER_HEIGHT)


class TablaRutas(QTreeWidget):
    """Tabla de rutas; acepta carpetas arrastradas desde el Explorador (D-10)."""

    carpetas_soltadas = Signal(list)

    def __init__(self):
        super().__init__()
        self.setAcceptDrops(True)

    def dragEnterEvent(self, evento):
        if evento.mimeData().hasUrls():
            evento.acceptProposedAction()

    dragMoveEvent = dragEnterEvent

    def dropEvent(self, evento):
        carpetas = [u.toLocalFile() for u in evento.mimeData().urls()]
        self.carpetas_soltadas.emit([c for c in carpetas if os.path.isdir(c)])
        evento.acceptProposedAction()


class Ubicacion(QWidget):
    def __init__(self, carpeta_ajustes=None):
        super().__init__()
        self._carpeta = carpeta_ajustes
        self.rutas = rutas.de_ajustes(ajustes.leer(carpeta_ajustes).get("rutas"))
        self._plegadas = set()
        self._controles = {}
        self._ic_carpeta = QIcon(imagen("folder", tema.ICON_FOLDER, tema.LIST_ICON))
        self._ic_equipo = QIcon(imagen("monitor", tema.ICON_BLUE, tema.LIST_ICON))

        divisor = QSplitter(Qt.Orientation.Horizontal)
        divisor.setChildrenCollapsible(False)
        divisor.addWidget(self._panel_carpetas())
        divisor.addWidget(self._panel_rutas())
        divisor.setStretchFactor(1, 1)
        divisor.setSizes([tema.FOLDER_PANEL_WIDTH, 10000])
        pagina = QHBoxLayout(self)
        pagina.setContentsMargins(4, 8, 4, 4)
        pagina.addWidget(divisor)

        self.actualizar_carpetas()
        self._pintar()

    # ---- carpetas disponibles ----

    def _panel_carpetas(self):
        self.campo = QLineEdit()
        self.campo.returnPressed.connect(self.ir_a)
        self.arbol = QTreeWidget()
        self.arbol.setHeaderHidden(True)
        self.arbol.itemExpanded.connect(self._cargar)
        self.arbol.itemSelectionChanged.connect(self._al_seleccionar)
        self.boton_anadir = Flecha("circle-arrow-right")
        self.boton_anadir.clicked.connect(self._anadir_del_arbol)
        self.boton_quitar = Flecha("circle-arrow-left")
        self.boton_quitar.clicked.connect(self.quitar)
        flechas = QVBoxLayout()
        flechas.setSpacing(10)
        flechas.addStretch()
        flechas.addWidget(self.boton_anadir)
        flechas.addWidget(self.boton_quitar)
        flechas.addStretch()
        centro = QHBoxLayout()
        centro.setSpacing(2)
        centro.addWidget(self.arbol, 1)
        centro.addLayout(flechas)

        self.ocultos = QCheckBox("Mostrar ocultos")
        self.ocultos.toggled.connect(self.actualizar_carpetas)
        virtual = QPushButton("Crear carpeta virtual")
        virtual.setIcon(icono("folder-plus"))
        virtual.setEnabled(False)
        actualizar = QPushButton("Actualizar Carpetas")
        actualizar.setIcon(icono("refresh-cw"))
        actualizar.clicked.connect(self.actualizar_carpetas)
        botones = QHBoxLayout()
        botones.addWidget(virtual)
        botones.addWidget(actualizar)
        botones.addStretch()

        panel = QWidget()
        caja = QVBoxLayout(panel)
        caja.setContentsMargins(0, 0, 4, 0)
        caja.setSpacing(8)
        caja.addWidget(Cabecera("Carpetas disponibles", "folder-plus", ayuda=True))
        caja.addWidget(self.campo)
        caja.addLayout(centro, 1)
        caja.addWidget(self.ocultos)
        caja.addLayout(botones)
        return panel

    def actualizar_carpetas(self):
        """Vuelve a leer el arbol desde el primer nivel (D-06)."""
        self.arbol.clear()
        self._unidades = []
        for texto, lugar in CARPETAS_DE_USUARIO:
            ruta = QStandardPaths.writableLocation(lugar)
            if ruta and os.path.isdir(ruta):
                self._nodo(self.arbol, texto, ntpath.normpath(ruta), self._ic_carpeta)
        for volumen in QStorageInfo.mountedVolumes():
            ruta = ntpath.normpath(volumen.rootPath())
            nombre = "%s (%s)" % (volumen.name(), ruta[:2]) if volumen.name() else ruta
            self._unidades.append(self._nodo(self.arbol, nombre, ruta, self._ic_equipo))
        self._al_seleccionar()

    def _nodo(self, padre, texto, ruta, ic):
        nodo = QTreeWidgetItem(padre, [texto])
        nodo.setIcon(0, ic)
        nodo.setData(0, _DATO, ruta)
        if rutas.tiene_subcarpetas(ruta, self.ocultos.isChecked()):
            nodo.setChildIndicatorPolicy(
                QTreeWidgetItem.ChildIndicatorPolicy.ShowIndicator)
        return nodo

    def _cargar(self, nodo):
        """Lee las subcarpetas de un nodo la primera vez que se despliega."""
        if nodo.childCount():
            return
        for ruta in rutas.subcarpetas(nodo.data(0, _DATO), self.ocultos.isChecked()):
            self._nodo(nodo, ntpath.basename(ruta), ruta, self._ic_carpeta)

    def ir_a(self):
        """Despliega el arbol hasta la ruta escrita y la selecciona; si no esta, avisa."""
        texto = self.campo.text().strip()
        if not texto:
            return
        nodo = self._buscar(texto) if os.path.isdir(texto) else None
        if nodo is None:
            self._avisar("No se puede encontrar " + texto)
            return
        self.arbol.setCurrentItem(nodo)
        self.arbol.scrollToItem(nodo)

    def _buscar(self, ruta):
        partes = PureWindowsPath(ntpath.normcase(ntpath.normpath(ruta))).parts
        nodo = next((u for u in self._unidades
                     if ntpath.normcase(u.data(0, _DATO)) == partes[0]), None)
        for parte in partes[1:]:
            if nodo is None:
                break
            self._cargar(nodo)
            nodo.setExpanded(True)
            hijos = [nodo.child(i) for i in range(nodo.childCount())]
            nodo = next((h for h in hijos if ntpath.normcase(h.text(0)) == parte), None)
        return nodo

    def _avisar(self, texto):
        aviso = QMessageBox(self)
        aviso.setWindowTitle(__app_name__)
        aviso.setText(texto)
        aviso.addButton("Aceptar", QMessageBox.ButtonRole.AcceptRole)
        aviso.exec()

    def _anadir_del_arbol(self):
        nodo = self.arbol.currentItem()
        if nodo is not None:
            self.anadir(nodo.data(0, _DATO))

    # ---- rutas de busqueda ----

    def _panel_rutas(self):
        self.tabla = TablaRutas()
        self.tabla.setObjectName("rutas")
        self.tabla.setHeaderLabels(COLUMNAS)
        self.tabla.setRootIsDecorated(False)
        self.tabla.setIndentation(0)
        self.tabla.setHorizontalScrollMode(QTreeWidget.ScrollMode.ScrollPerPixel)
        cabecera = self.tabla.header()
        cabecera.setDefaultAlignment(Qt.AlignmentFlag.AlignCenter)
        cabecera.setTextElideMode(Qt.TextElideMode.ElideNone)
        cabecera.resizeSection(0, tema.ROUTE_COLUMN_WIDTH)
        for columna in range(1, len(COLUMNAS) - 1):
            cabecera.resizeSection(columna, tema.TOGGLE_COLUMN_WIDTH)
        for columna in (3, 4):      # no caben: se recortan por la derecha, como en DCP
            self.tabla.headerItem().setTextAlignment(
                columna, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.tabla.itemSelectionChanged.connect(self._al_seleccionar)
        self.tabla.carpetas_soltadas.connect(lambda carpetas: [self.anadir(c) for c in carpetas])
        self.rotulo = QLabel("Arrastre carpetas a analizar")
        self.rotulo.setObjectName("rotulo")
        centrado = QVBoxLayout(self.tabla.viewport())
        centrado.addWidget(self.rotulo, 0, Qt.AlignmentFlag.AlignCenter)

        self.boton_eliminar = QPushButton("Eliminar esta carpeta de la lista")
        self.boton_eliminar.setIcon(icono("folder-minus"))
        self.boton_eliminar.clicked.connect(self.quitar)
        todo = QPushButton("Eliminar todo de la lista")
        todo.setIcon(icono("eraser"))
        todo.clicked.connect(self.vaciar)
        actualizar = QPushButton("Actualizar lista")
        actualizar.setIcon(icono("refresh-cw"))
        actualizar.clicked.connect(lambda: self._pintar(self.seleccionada()))
        self.agrupar = QCheckBox("Agrupar unidades")
        self.agrupar.setChecked(True)
        self.agrupar.toggled.connect(lambda: self._pintar(self.seleccionada()))
        carpeta = QLabel()
        carpeta.setPixmap(imagen("folder", tema.TEXT_SECONDARY, tema.LIST_ICON))
        self.contador = QLabel()
        barra = QHBoxLayout()
        for w in (self.boton_eliminar, todo, actualizar, self.agrupar):
            barra.addWidget(w)
        barra.addStretch()
        barra.addWidget(carpeta)
        barra.addWidget(self.contador)

        panel = QWidget()
        caja = QVBoxLayout(panel)
        caja.setContentsMargins(4, 0, 0, 0)
        caja.setSpacing(8)
        caja.addWidget(Cabecera("Rutas de búsqueda", "folder", ayuda=True))
        caja.addWidget(self.tabla, 1)
        caja.addLayout(barra)
        return panel

    def anadir(self, ruta):
        """Suma la carpeta a las rutas (si ya estaba, no se repite) y la deja seleccionada."""
        r = rutas.anadir(self.rutas, ruta)
        self._guardar()
        self._pintar(r)
        return r

    def quitar(self):
        r = self.seleccionada()
        if r is not None:
            self.rutas.remove(r)
            self._guardar()
            self._pintar()

    def vaciar(self):
        self.rutas.clear()
        self._guardar()
        self._pintar()

    def conmutar(self, r, campo):
        """Cambia Estado ("incluida"), Protegido ("protegida") o "subcarpetas" de una ruta."""
        setattr(r, campo, not getattr(r, campo))
        self._guardar()
        self._pintar(r)

    def seleccionada(self):
        fila = self.tabla.currentItem()
        indice = fila.data(0, _DATO) if fila is not None and fila.isSelected() else None
        return self.rutas[indice] if indice is not None else None

    def controles(self, r):
        """Los botones de la fila de una ruta, por nombre de columna."""
        return self._controles[self.rutas.index(r)]

    def _guardar(self):
        datos = ajustes.leer(self._carpeta)
        datos["rutas"] = rutas.a_ajustes(self.rutas)
        ajustes.guardar(datos, self._carpeta)

    def _pintar(self, seleccion=None):
        """Rehace la tabla; de paso vuelve a mirar si cada ruta existe y el espacio libre."""
        self.tabla.clear()
        self._controles = {}
        self.grupos = []
        agrupar = self.agrupar.isChecked()
        grupo, unidad, n = None, None, 0
        for r in sorted(self.rutas, key=lambda r: ntpath.normcase(_con_barra(r.ruta))):
            if agrupar and _unidad(r.ruta) != unidad:
                self._cerrar(grupo)
                unidad, n = _unidad(r.ruta), 0
                grupo = self._grupo(unidad)
            fila = self._fila(grupo or self.tabla.invisibleRootItem(), r, n % 2)
            n += 1
            if r is seleccion:
                self.tabla.setCurrentItem(fila)
        self._cerrar(grupo)
        for unidad, grupo in self.grupos:
            grupo.setExpanded(unidad not in self._plegadas)
        self.rotulo.setVisible(not self.rutas)
        self.contador.setText(str(sum(r.incluida for r in self.rutas)))
        self._al_seleccionar()

    def _grupo(self, unidad):
        grupo = QTreeWidgetItem(self.tabla)
        grupo.setFlags(Qt.ItemFlag.ItemIsEnabled)
        grupo.setFirstColumnSpanned(True)
        self._alto(grupo, tema.DRIVE_HEADER_HEIGHT)
        self.grupos.append((unidad, grupo))

        plegar = QPushButton()
        plegar.setObjectName("plegar")
        plegar.setFixedSize(22, 22)
        plegar.setIconSize(QSize(20, 20))

        def flecha():
            plegar.setIcon(icono("circle-chevron-down" if unidad in self._plegadas
                                 else "circle-chevron-up", tema.TEXT_PRIMARY, 20))

        def alternar():
            self._plegadas ^= {unidad}
            grupo.setExpanded(unidad not in self._plegadas)
            flecha()

        plegar.clicked.connect(alternar)
        flecha()
        equipo = QLabel()
        equipo.setPixmap(imagen("monitor", tema.ICON_BLUE, 24))
        info = QStorageInfo(unidad)
        lista = info.isValid() and info.isReady() and info.bytesTotal() > 0
        nombre = QLabel("%s (%s)" % (info.name(), unidad[:-1])
                        if lista and info.name() else unidad)
        nombre.setObjectName("unidad")
        caja = QWidget()
        fila = QHBoxLayout(caja)
        fila.setContentsMargins(2, 0, 0, 0)
        fila.setSpacing(8)
        for w in (plegar, equipo, nombre):
            fila.addWidget(w)
        if lista:          # una unidad desconectada va sin barra ni texto de espacio
            libre = info.bytesFree() * 100 // info.bytesTotal()      # truncado, como DCP
            espacio = QLabel("%s (%d%% Espacio Libre)"
                             % (formato.tamano(info.bytesTotal()), libre))
            espacio.setObjectName("espacio")
            fila.addWidget(Medida(100 - libre))
            fila.addWidget(espacio)
        fila.addStretch()
        self.tabla.setItemWidget(grupo, 0, caja)
        return grupo

    def _cerrar(self, grupo):
        """Linea verde bajo la ultima fila del grupo."""
        if grupo is None:
            return
        linea = QTreeWidgetItem(grupo)
        linea.setFlags(Qt.ItemFlag.NoItemFlags)
        linea.setFirstColumnSpanned(True)
        self._alto(linea, 2)
        linea.setBackground(0, QColor(tema.ICON_GREEN))

    def _fila(self, padre, r, alterna):
        fila = QTreeWidgetItem(padre, [_con_barra(r.ruta)])
        fila.setData(0, _DATO, self.rutas.index(r))
        self._alto(fila, tema.TOGGLE_ROW_HEIGHT)
        if alterna:
            for columna in range(len(COLUMNAS)):
                fila.setBackground(columna, QColor(tema.BACKGROUND_PANEL_MUTED))
        if not r.incluida:
            fila.setForeground(0, QColor(tema.TEXT_SECONDARY))
        nombre_icono, color = self._icono_de(r)
        if nombre_icono:
            fila.setIcon(0, QIcon(imagen(nombre_icono, color, tema.LIST_ICON)))
        else:                       # sin icono, pero el texto no se corre
            hueco = QPixmap(tema.LIST_ICON, tema.LIST_ICON)
            hueco.fill(Qt.GlobalColor.transparent)
            fila.setIcon(0, QIcon(hueco))

        c = self._controles[self.rutas.index(r)] = {}
        c["estado"] = self._celda(
            fila, 1, Conmutador("Incluido(s)", "check", tema.ICON_GREEN_DARK) if r.incluida
            else Conmutador("Excluido(s)", "x", tema.BRAND_DANGER), r, "incluida")
        if not r.incluida:          # una fila excluida no muestra sus otros controles
            return fila
        c["protegido"] = self._celda(
            fila, 2, Conmutador("Sí", "lock", tema.BRAND_DANGER) if r.protegida
            else Conmutador("No", "lock", tema.TEXT_SECONDARY), r, "protegida")
        c["subcarpetas"] = self._celda(
            fila, 3, Conmutador("Sí" if r.subcarpetas else "No", "folder-tree",
                                tema.ICON_BLUE), r, "subcarpetas")
        c["buscar"] = self._celda(fila, 4, Conmutador("Sí", "search", tema.TEXT_SECONDARY))
        c["buscar"].setMenu(QMenu(c["buscar"]))
        c["mostrar"] = self._celda(fila, 5, Conmutador("No", "folder-x", tema.TEXT_SECONDARY))
        return fila

    @staticmethod
    def _alto(elemento, alto):
        for columna in range(len(COLUMNAS)):
            elemento.setSizeHint(columna, QSize(0, alto))

    @staticmethod
    def _icono_de(r):
        if not r.incluida:
            return ("folder-lock", tema.ICON_FOLDER) if r.protegida else (None, None)
        if not os.path.isdir(r.ruta):
            return "triangle-alert", tema.ICON_ORANGE
        return ("folder-lock" if r.protegida else "folder"), tema.ICON_FOLDER

    def _celda(self, fila, columna, boton, r=None, campo=None):
        if campo:
            boton.clicked.connect(lambda: self.conmutar(r, campo))
        else:
            boton.setEnabled(False)
        caja = QWidget()
        centrado = QHBoxLayout(caja)
        centrado.setContentsMargins(0, 0, 0, 0)
        centrado.addWidget(boton, 0, Qt.AlignmentFlag.AlignCenter)
        self.tabla.setItemWidget(fila, columna, caja)
        return boton

    def _al_seleccionar(self):
        self.boton_anadir.setEnabled(bool(self.arbol.selectedItems()))
        hay = self.seleccionada() is not None
        self.boton_quitar.setEnabled(hay)
        self.boton_eliminar.setEnabled(hay)
