"""Pagina Carpetas duplicadas (REQ-019): arbol de grupos, Asistente reducido e informacion.

Que carpetas forman grupo y que se marca lo decide core.carpetas; las marcas son las de los
archivos, compartidas con la lista de archivos duplicados (D-04). La busqueda, la ayuda y
"Filtros" van deshabilitados: no se exploraron en DCP (4.4).
"""

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QFrame, QHBoxLayout, QHeaderView,
                               QLabel, QPushButton, QScrollArea, QTableWidget,
                               QTableWidgetItem, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
                               QWidget)

from core import ajustes, carpetas, formato, seleccion
from gui import tema
from gui.asistente import Asistente, Regla, _desplegable
from gui.componentes import BotonAyuda, LineaInformativa, icono, imagen
from gui.duplicados import fecha_larga

SIN_MARCAS = "No hay carpetas duplicadas marcadas."
VINCULADA = ("La lista de carpetas duplicadas está vinculada a la lista de archivos duplicados. "
             "Los cambios realizados aquí se reflejan allí y viceversa.")
NOTA = ("En función de sus criterios y filtros de análisis, estas carpetas podrían contener "
        "otros archivos que NO están duplicados.")
UN_CLICK = "marcar_carpetas_con_un_click"           # clave de ajustes.json (D-04)


def grupos_de_carpetas(n):
    """"1 Grupo de Carpeta" / "N Grupos de Carpetas" (09, 13e)."""
    return "1 Grupo de Carpeta" if n == 1 else "%d Grupos de Carpetas" % n


def mensaje_de_carpetas(grupos):
    n, archivos = carpetas.recuento(grupos)
    if not n:
        return SIN_MARCAS
    return "%d carpeta(s) duplicada(s) marcada(s). (%d archivos - %s)" % (
        n, len(archivos), formato.tamano(sum(a.tamano for a in archivos)))


def _dibujo(nombre, color, lado=tema.LIST_ICON):
    etiqueta = QLabel()
    etiqueta.setPixmap(imagen(nombre, color, lado))
    return etiqueta


class FilaCarpeta(QWidget):
    """Una carpeta del arbol: marca (candado o aspa), unidad, carpeta, ruta y tamano."""

    pulsada = Signal(object)

    def __init__(self, carpeta):
        super().__init__()
        self.carpeta = carpeta
        self.marca = QPushButton()
        self.marca.setObjectName("marcaCarpeta")
        self.marca.setIconSize(QSize(tema.LIST_ICON, tema.LIST_ICON))
        self.marca.clicked.connect(lambda: self.pulsada.emit(self.carpeta))
        self.ruta = QLabel(carpeta.ruta)
        self.ruta.setObjectName("contenida" if carpeta.contenida else "rutaCarpeta")
        tamano = QLabel(formato.tamano(carpeta.tamano))
        tamano.setObjectName("mono")
        fila = QHBoxLayout(self)
        fila.setContentsMargins(0, 0, 0, 0)
        fila.setSpacing(4)
        for w in (self.marca, _dibujo("monitor", tema.ICON_BLUE),
                  _dibujo("folder", tema.ICON_FOLDER), self.ruta):
            fila.addWidget(w)
        fila.addSpacing(8)
        fila.addWidget(tamano)
        fila.addStretch()
        self.actualizar()

    def estado(self):
        """"aspa" si esta marcada; si no, "candado", como en 09 y 13e."""
        return "aspa" if self.carpeta.marcada else "candado"

    def actualizar(self):
        aspa = self.estado() == "aspa"
        self.marca.setIcon(icono("x", tema.TEXT_PRIMARY) if aspa
                           else icono("lock", tema.BRAND_DANGER))
        self.marca.setToolTip("Protegida" if self.carpeta.protegida else "")
        fuente = self.ruta.font()
        fuente.setItalic(self.carpeta.contenida)
        fuente.setStrikeOut(aspa)
        self.ruta.setFont(fuente)


class CabeceraGrupo(QWidget):
    """"Grupo de Carpeta N", su tamano en monoespaciado y una linea (09)."""

    def __init__(self, n, tamano):
        super().__init__()
        titulo = QLabel("Grupo de Carpeta %d" % n)
        titulo.setObjectName("negrita")
        cifra = QLabel(formato.tamano(tamano))
        cifra.setObjectName("mono")
        linea = QFrame()
        linea.setObjectName("lineaGrupo")
        linea.setFixedSize(200, 1)
        fila = QHBoxLayout(self)
        fila.setContentsMargins(0, 0, 0, 0)
        fila.setSpacing(8)
        for w in (_dibujo("folders", tema.ICON_GREEN, 18), titulo, cifra, linea):
            fila.addWidget(w)
        fila.addStretch()


class AsistenteCarpetas(Asistente):
    """Asistente de Seleccion reducido (CAMBIO-04): una estrategia, una regla, patron de
    texto sobre la ruta (D-05), Desmarcar todo e Invertir. No se recuerda nada."""

    def __init__(self):
        QFrame.__init__(self)       # el armado es otro: no el de Asistente
        self._carpeta = None
        self.resultado = None
        self.grupos = lambda: []    # los grupos mostrados; lo da la pagina
        self._foto = None
        self.avisos = []
        self.setFixedWidth(tema.ASSISTANT_PANEL_WIDTH)
        interior = QWidget()
        self._cuerpo = QVBoxLayout(interior)
        self._cuerpo.setContentsMargins(8, 4, 8, 8)
        self._cuerpo.setSpacing(6)
        self._por_grupo_carpetas()
        self._cuerpo.addWidget(self._separador())
        self._por_texto()
        self.columna_patron.clear()
        self.columna_patron.addItem("Ruta", seleccion.RUTA)
        self._cuerpo.addWidget(self._separador())
        self._operaciones_carpetas()
        self._cuerpo.addStretch()
        desplazable = QScrollArea()
        desplazable.setWidgetResizable(True)
        desplazable.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        desplazable.setWidget(interior)
        panel = QVBoxLayout(self)
        panel.setContentsMargins(1, 1, 1, 1)
        panel.setSpacing(0)
        panel.addLayout(self._cabecera())
        panel.addWidget(self._separador())
        panel.addWidget(desplazable, 1)

    def _por_grupo_carpetas(self):
        self.por_grupo, capa = self._seccion("Seleccionar por grupo", abierta=True)
        self.estrategia = _desplegable((("Todas las carpetas menos una en cada grupo",
                                         "todas_menos_una"),))
        capa.addWidget(self.estrategia, 0, Qt.AlignmentFlag.AlignLeft)
        rotulo = QLabel("Marcar preferentemente, cuando sea posible (por orden de preferencia):")
        rotulo.setObjectName("negrita")
        capa.addWidget(rotulo)
        llave = QFrame()
        llave.setObjectName("reglas")
        self._filas = QVBoxLayout(llave)
        self._filas.setContentsMargins(0, 2, 0, 2)
        self.regla = Regla(4)               # "Nombre de ruta más larga de cada grupo"
        self.reglas = [self.regla]
        self._filas.addWidget(self.regla)
        capa.addWidget(llave)
        self.boton_restablecer = QPushButton("Restablecer")
        self.boton_restablecer.clicked.connect(self.restablecer)
        capa.addWidget(self.boton_restablecer, 0, Qt.AlignmentFlag.AlignRight)
        self.dejar_marcas = QCheckBox("Dejar marcas existentes sin cambios")
        capa.addWidget(self.dejar_marcas)
        self.seleccionar = QPushButton("Seleccionar por grupo")
        self.seleccionar.setIcon(icono("files", tema.TEXT_SECONDARY, 18))
        self.seleccionar.setMinimumWidth(188)
        self.seleccionar.clicked.connect(self._seleccionar)
        capa.addWidget(self.seleccionar, 0, Qt.AlignmentFlag.AlignLeft)

    def _operaciones_carpetas(self):
        self.deshacer = QPushButton("Deshacer la última operación de selección")
        self.deshacer.setIcon(icono("undo-2", tema.BRAND_DANGER, 18))
        self.deshacer.clicked.connect(self._deshacer)
        self.deshacer.hide()
        self._cuerpo.addWidget(self.deshacer, 0, Qt.AlignmentFlag.AlignHCenter)
        self.desmarcar = QPushButton("Desmarcar todo")
        self.desmarcar.setIcon(icono("eraser", tema.TEXT_SECONDARY, 18))
        self.desmarcar.clicked.connect(
            lambda: self.operar(lambda r: carpetas.desmarcar_todo(r, self.grupos())))
        self.invertir = QPushButton("Invertir marcas de selección")
        self.invertir.setIcon(icono("refresh-cw", tema.TEXT_SECONDARY, 18))
        self.invertir.clicked.connect(
            lambda: self.operar(lambda r: carpetas.invertir(r, self.grupos())))
        fila = QHBoxLayout()
        fila.setSpacing(8)
        fila.addWidget(self.desmarcar)
        fila.addWidget(self.invertir)
        fila.addStretch()
        self._cuerpo.addLayout(fila)

    def restablecer(self):
        self.regla.opcion.setCurrentIndex(0)
        self.regla.casilla.setChecked(False)

    def operar(self, operacion):
        if self.resultado is None:
            return
        foto = seleccion.marcas(self.resultado)
        operacion(self.resultado)
        self._recordar(foto)
        self.cambio.emit()

    def _seleccionar(self):
        reglas = [self.regla.opcion.currentData()] if self.regla.casilla.isChecked() else []
        dejar = self.dejar_marcas.isChecked()
        self.operar(lambda r: carpetas.por_grupo(r, self.grupos(), reglas, dejar))

    def _por_patron(self, valor):
        patron = self.patron.text()
        opciones = dict(mayusculas=self.mayusculas.isChecked(),
                        completa=self.completa.isChecked() and not self.regular.isChecked(),
                        regular=self.regular.isChecked(), valor=valor,
                        dejar_marcas=self.dejar_patron.isChecked())
        self.operar(lambda r: carpetas.por_patron(r, self.grupos(), patron, **opciones))


class Informacion(QFrame):
    """"Informacion sobre la carpeta seleccionada" (CAMBIO-05)."""

    cerrado = Signal()

    def __init__(self):
        super().__init__()
        titulo = QLabel("Información sobre la carpeta seleccionada")
        titulo.setObjectName("tituloInformacion")
        ayuda = BotonAyuda()
        ayuda.setEnabled(False)
        self.cerrar = QPushButton()
        self.cerrar.setObjectName("cuadrado")
        self.cerrar.setIcon(icono("x", tema.TEXT_SECONDARY, 16))
        self.cerrar.clicked.connect(self.cerrado)
        arriba = QHBoxLayout()
        arriba.setSpacing(6)
        arriba.addWidget(_dibujo("folder-search", tema.ICON_BLUE, 22))
        arriba.addWidget(titulo)
        arriba.addStretch()
        arriba.addWidget(ayuda)
        arriba.addWidget(self.cerrar)
        self.tabla = QTableWidget(0, 2)
        self.tabla.setHorizontalHeaderLabels(["Nombre de archivo", "Tamaño"])
        self.tabla.verticalHeader().hide()
        self.tabla.verticalHeader().setDefaultSectionSize(tema.GRID_ROW_HEIGHT)
        self.tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla.setShowGrid(False)
        cabecera = self.tabla.horizontalHeader()
        cabecera.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        cabecera.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        nota = QLabel("<b>Nota:</b> " + NOTA)
        nota.setWordWrap(True)
        abajo = QHBoxLayout()
        abajo.setSpacing(10)
        abajo.addWidget(_dibujo("triangle-alert", tema.ICON_ORANGE, 32))
        abajo.addWidget(nota, 1)
        caja = QVBoxLayout(self)
        caja.setContentsMargins(6, 6, 6, 6)
        caja.setSpacing(8)
        caja.addLayout(arriba)
        caja.addWidget(self.tabla, 1)
        caja.addLayout(abajo)

    def mostrar(self, carpeta):
        """Los archivos analizados de la carpeta, con la ruta relativa a ella."""
        archivos = carpeta.archivos if carpeta else []
        self.tabla.setRowCount(len(archivos))
        for fila, a in enumerate(sorted(archivos, key=lambda a: a.ruta.casefold())):
            nombre = QTableWidgetItem(a.ruta[len(carpeta.ruta):].lstrip("\\"))
            tamano = QTableWidgetItem(formato.tamano(a.tamano))
            self.tabla.setItem(fila, 0, nombre)
            self.tabla.setItem(fila, 1, tamano)

    def nombres(self):
        return [self.tabla.item(f, 0).text() for f in range(self.tabla.rowCount())]


class BarraCarpetas(QFrame):
    """Barra de estado en BRAND_SECONDARY: modo, "N Grupos de Carpetas", tamano y fecha (09)."""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(tema.STATUS_BAR_HEIGHT)
        self.recuento, self.tamano, self.fecha = QLabel(), QLabel(), QLabel()
        self.recuento.setObjectName("cifra")
        self.tamano.setObjectName("cifra")
        fila = QHBoxLayout(self)
        fila.setContentsMargins(8, 0, 16, 0)
        fila.setSpacing(16)
        fila.addWidget(_dibujo("fingerprint", tema.TEXT_ON_BRAND, 20))
        fila.addWidget(QLabel("Modo Regular (Hash)"))
        for w in (self.recuento, self.tamano, self.fecha):
            fila.addWidget(w)
        fila.addStretch()

    def fijar(self, resultado, grupos):
        self.recuento.setText(grupos_de_carpetas(len(grupos)))
        self.tamano.setText(formato.tamano(sum(carpetas.tamano(g) for g in grupos)))
        self.fecha.setText(fecha_larga(resultado.terminado) if resultado else "")


class Carpetas(QWidget):
    cambio = Signal()       # las marcas cambiaron aqui: la lista de archivos se repinta

    def __init__(self, carpeta_ajustes=None):
        super().__init__()
        self._carpeta = carpeta_ajustes
        self.resultado = None
        self.n_pagina = 1
        self.filas = []             # FilaCarpeta de la pagina a la vista

        self.asistente = AsistenteCarpetas()
        self.asistente.grupos = self.grupos
        self.asistente.cambio.connect(self._tras_marcar)
        self.asistente.cerrado.connect(lambda: self._abrir(0, False))
        self.informacion = Informacion()
        self.informacion.cerrado.connect(lambda: self._abrir(1, False))
        self.barra = BarraCarpetas()

        self.un_click = QCheckBox("Marcar automáticamente carpetas con un click")
        self.un_click.setChecked(ajustes.leer(self._carpeta).get(UN_CLICK) is not False)
        self.un_click.toggled.connect(self._guardar)
        self.arbol = QTreeWidget()
        self.arbol.setHeaderHidden(True)
        self.arbol.setIndentation(18)
        self.arbol.itemClicked.connect(self._al_pulsar)
        self.arbol.itemSelectionChanged.connect(self._al_seleccionar)
        self.paginadores = [self._paginador(), self._paginador()]
        self.filtros = QPushButton("Filtros")
        self.filtros.setIcon(icono("funnel", tema.TEXT_SECONDARY, 20))
        self.filtros.setEnabled(False)          # no explorado (4.4)
        arriba = QHBoxLayout()
        arriba.setSpacing(16)
        arriba.addWidget(self.paginadores[0])
        arriba.addWidget(self.filtros)
        arriba.addStretch()
        centro = QVBoxLayout()
        centro.setSpacing(6)
        centro.addWidget(self.un_click)
        centro.addLayout(arriba)
        centro.addWidget(self.arbol, 1)
        centro.addWidget(self.paginadores[1], 0, Qt.AlignmentFlag.AlignLeft)

        medio = QHBoxLayout()
        medio.setContentsMargins(4, 0, 4, 0)
        medio.setSpacing(8)
        medio.addLayout(self._columna_de_iconos())
        medio.addWidget(self.asistente)
        medio.addLayout(centro, 2)
        medio.addWidget(self.informacion, 1)
        pagina = QVBoxLayout(self)
        pagina.setContentsMargins(0, 6, 0, 0)
        pagina.setSpacing(6)
        pagina.addLayout(self._barra_superior())
        linea = LineaInformativa(VINCULADA)
        linea.setContentsMargins(16, 0, 8, 0)
        pagina.addWidget(linea)
        pagina.addLayout(medio, 1)
        pagina.addWidget(self.barra)
        self._abrir(0, True)
        self._abrir(1, True)
        self.fijar(None)

    # ---- armado ----

    def _barra_superior(self):
        rotulo = QLabel("Carpetas Duplicadas")
        rotulo.setObjectName("rotuloPagina")
        self.estado = QLabel(SIN_MARCAS)
        self.estado.setObjectName("mensaje")
        self.actualizar = QPushButton()
        self.actualizar.setIcon(icono("refresh-cw", tema.TEXT_SECONDARY, 18))
        self.actualizar.setToolTip("Actualizar")
        self.actualizar.clicked.connect(self.recalcular)
        fila = QHBoxLayout()
        fila.setContentsMargins(16, 0, 8, 0)
        fila.setSpacing(6)
        fila.addWidget(rotulo)
        fila.addSpacing(10)
        fila.addWidget(_dibujo("x", tema.ICON_RED))
        fila.addWidget(self.estado)
        fila.addSpacing(8)
        fila.addWidget(self.actualizar)
        fila.addStretch()
        return fila

    def _columna_de_iconos(self):
        columna = QVBoxLayout()
        columna.setSpacing(4)
        self.laterales = []
        for i, nombre in enumerate(("user-search", "folder-search", "search", None)):
            boton = QPushButton("" if nombre else "?")
            boton.setObjectName("lateral")
            if nombre:
                boton.setIcon(icono(nombre, tema.TEXT_SECONDARY, 28))
                boton.setIconSize(QSize(28, 28))
            boton.setCheckable(True)
            boton.setEnabled(i < 2)         # la busqueda y la ayuda no se exploraron
            if i < 2:
                boton.clicked.connect(lambda abierto, i=i: self._abrir(i, abierto))
            self.laterales.append(boton)
            columna.addWidget(boton)
        columna.addStretch()
        return columna

    def _paginador(self):
        caja = QWidget()
        fila = QHBoxLayout(caja)
        fila.setContentsMargins(0, 0, 0, 0)
        fila.setSpacing(4)
        caja.anterior = QPushButton()
        caja.anterior.setObjectName("cuadrado")
        caja.anterior.setIcon(icono("chevron-left"))
        caja.anterior.clicked.connect(lambda: self.ir_a(self.n_pagina - 1))
        caja.texto = QLabel()
        caja.siguiente = QPushButton()
        caja.siguiente.setObjectName("cuadrado")
        caja.siguiente.setIcon(icono("chevron-right"))
        caja.siguiente.clicked.connect(lambda: self.ir_a(self.n_pagina + 1))
        for w in (caja.anterior, caja.texto, caja.siguiente):
            fila.addWidget(w)
        return caja

    def _abrir(self, i, abierto):
        """El Asistente (0) y la informacion (1): su boton lateral y su "✕"."""
        (self.asistente, self.informacion)[i].setVisible(abierto)
        self.laterales[i].setChecked(abierto)

    def _guardar(self):
        datos = ajustes.leer(self._carpeta)
        datos[UN_CLICK] = self.un_click.isChecked()
        ajustes.guardar(datos, self._carpeta)

    # ---- datos ----

    def grupos(self):
        return self.resultado.grupos_carpetas if self.resultado else []

    def fijar(self, resultado):
        """El resultado del ultimo analisis; sus grupos de carpetas ya vienen calculados."""
        self.resultado = resultado
        self.asistente.resultado = resultado
        self.asistente._recordar(None)
        self.n_pagina = 1
        self.pintar()

    def recalcular(self):
        """Tras quitar o renombrar archivos, o con el boton actualizar."""
        if self.resultado is not None and self.resultado.con_carpetas:
            self.resultado.grupos_carpetas = carpetas.grupos_de_carpetas(self.resultado)
        self.n_pagina = min(self.n_pagina, carpetas.paginas(self.grupos()))
        self.pintar()

    def ir_a(self, n):
        if 1 <= n <= carpetas.paginas(self.grupos()):
            self.n_pagina = n
            self.pintar()

    def pintar(self):
        """La pagina de grupos a la vista, el paginador, el estado y la barra."""
        self.arbol.clear()
        self.filas = []
        for grupo in carpetas.pagina(self.grupos(), self.n_pagina):
            cabeza = QTreeWidgetItem(self.arbol)
            self.arbol.setItemWidget(cabeza, 0, CabeceraGrupo(grupo[0].grupo,
                                                              carpetas.tamano(grupo)))
            for c in grupo:
                item = QTreeWidgetItem(cabeza)
                fila = FilaCarpeta(c)
                fila.pulsada.connect(self._alternar)
                item.setData(0, Qt.ItemDataRole.UserRole, len(self.filas))
                self.arbol.setItemWidget(item, 0, fila)
                self.filas.append(fila)
                for ruta, tamano in c.subcarpetas:
                    hija = QTreeWidgetItem(item, ["%s   %s" % (ruta, formato.tamano(tamano))])
                    hija.setIcon(0, icono("folder", tema.ICON_FOLDER))
            cabeza.setExpanded(True)
        total = carpetas.paginas(self.grupos())
        for p in self.paginadores:
            p.texto.setText("Página %d / %d" % (self.n_pagina, total))
            p.anterior.setEnabled(self.n_pagina > 1)
            p.siguiente.setEnabled(self.n_pagina < total)
        self.barra.fijar(self.resultado, self.grupos())
        self.informacion.mostrar(None)
        self.refrescar()

    def refrescar(self):
        """Las marcas cambiaron (aqui o en la lista de archivos): marcas y estado."""
        for fila in self.filas:
            fila.actualizar()
        self.estado.setText(mensaje_de_carpetas(self.grupos()))

    # ---- marcar ----

    def _alternar(self, carpeta):
        if self.resultado is not None and carpetas.alternar(self.resultado, carpeta):
            self._tras_marcar()

    def _tras_marcar(self):
        self.refrescar()
        self.cambio.emit()

    def _al_pulsar(self, item, _columna=0):
        """Con "Marcar automaticamente..." el clic en la fila alterna la marca (D-04)."""
        carpeta = self._carpeta_de(item)
        if carpeta is not None and self.un_click.isChecked():
            self._alternar(carpeta)

    def _al_seleccionar(self):
        elegidos = self.arbol.selectedItems()
        self.informacion.mostrar(self._carpeta_de(elegidos[0]) if elegidos else None)

    def _carpeta_de(self, item):
        """La carpeta de un item del arbol; None si es un grupo o una subcarpeta."""
        i = item.data(0, Qt.ItemDataRole.UserRole)
        return self.filas[i].carpeta if isinstance(i, int) else None

    def fila_de(self, carpeta):
        return next(f for f in self.filas if f.carpeta is carpeta)

    def item_de(self, carpeta):
        """El item del arbol de esa carpeta (tests y demo)."""
        for i in range(self.arbol.topLevelItemCount()):
            cabeza = self.arbol.topLevelItem(i)
            for j in range(cabeza.childCount()):
                if self._carpeta_de(cabeza.child(j)) is carpeta:
                    return cabeza.child(j)
        return None
