"""Ventana Previsualizar (REQ-011): SPEC 12.11, 12.13 y 12.16; capturas 08o, 17g a 17j, 20e a
20i, 20o y 20q.

Sigue a la fila seleccionada de la pagina (gui.duplicados). Marcar pasa por la pagina, que pide
la marca al resultado; aqui solo se pinta. Las imagenes las lee Qt; AVIF, Pillow (D-05).
"""

import ntpath

from PySide6.QtCore import QPoint, QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QImage, QImageReader, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QFrame, QHBoxLayout, QHeaderView,
                               QLabel, QPushButton, QScrollArea, QSlider,
                               QTableWidget, QTableWidgetItem, QToolButton, QVBoxLayout, QWidget)

from core import formato
from gui import tema
from gui.componentes import BotonAyuda, icono, imagen

# las que lee Qt en este entorno, sin las de documento, y AVIF con Pillow (D-05)
FORMATOS = frozenset(bytes(f).decode() for f in QImageReader.supportedImageFormats()) \
    - {"pdf", "svg", "svgz"} | {"avif"}
CASILLAS = {"ajustar": True, "orientacion": True, "etiquetas": False, "miniaturas": True}  # 08o
MINIATURA = 70                          # ancho por defecto de una miniatura (17g)


def extension(ruta):
    return ntpath.splitext(ruta)[1][1:].lower()


def es_imagen(ruta):
    return extension(ruta) in FORMATOS


def cargar(ruta, orientar):
    """(QImage, (ancho, alto) guardado); (None, None) si no se puede leer."""
    if extension(ruta) == "avif":
        try:
            from PIL import Image, ImageOps
            with Image.open(ruta) as im:
                guardado = im.size
                if orientar:
                    im = ImageOps.exif_transpose(im)
                im = im.convert("RGBA")
                return (QImage(im.tobytes(), im.width, im.height,
                               QImage.Format.Format_RGBA8888).copy(), guardado)
        except (OSError, ValueError):
            return None, None
    lector = QImageReader(ruta)
    lector.setAutoTransform(orientar)
    guardado = lector.size()
    leida = lector.read()
    if leida.isNull():
        return None, None
    return leida, (guardado.width(), guardado.height())


def etiquetas(ruta, leida, guardado):
    """Las filas de "Mostrar Etiquetas" (17h, 20o); las EXIF llegan con REQ-021."""
    dpi = lambda puntos: "%d dpi" % round(puntos * 0.0254)
    profundidad = 32 if leida.hasAlphaChannel() else min(leida.depth(), 24)
    return [("Archivo:", ntpath.basename(ruta)),
            ("Ruta:", ntpath.dirname(ruta).rstrip("\\") or ntpath.dirname(ruta)),
            ("Tamaño:", "%d x %d" % guardado),
            ("Resolución X:", dpi(leida.dotsPerMeterX())),
            ("Resolución Y:", dpi(leida.dotsPerMeterY())),
            ("Profundidad:", "%d Bit" % profundidad)]


def con_aspa(pixmap):
    """La miniatura de un archivo marcado, cruzada por un aspa (20i)."""
    pm = QPixmap(pixmap)
    pintor = QPainter(pm)
    pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
    pintor.setPen(QPen(QColor(tema.TEXT_PRIMARY), 3))
    r = QRect(QPoint(0, 0), pm.deviceIndependentSize().toSize())
    pintor.drawLine(r.topLeft(), r.bottomRight())
    pintor.drawLine(r.topRight(), r.bottomLeft())
    pintor.end()
    return pm


class Casilla(QToolButton):
    """La casilla de marcado: cuadro, aspa grande o candado, como en la lista."""

    def __init__(self, lado):
        super().__init__()
        self.setObjectName("casillaPrevia")
        self.lado = lado
        self.setIconSize(QSize(lado, lado))
        self.setAutoRaise(True)

    def fijar(self, archivo):
        if archivo.protegido:
            dibujo = imagen("lock", tema.BRAND_DANGER, self.lado)
        elif archivo.marcado:
            dibujo = imagen("x", tema.TEXT_PRIMARY, self.lado, 3)
        else:
            dibujo = imagen("square", tema.BORDER_CHECKBOX, self.lado)
        self.setIcon(dibujo)
        self.setEnabled(not archivo.protegido)


def _tamano_e_insignia(archivo):
    fila = QHBoxLayout()
    fila.setSpacing(2)
    fila.addStretch()
    tamano = QLabel(formato.tamano(archivo.tamano))
    tamano.setObjectName("mono")
    insignia = QLabel(extension(archivo.ruta).upper())
    insignia.setObjectName("insignia")
    fila.addWidget(tamano)
    fila.addWidget(insignia)
    return fila, tamano, insignia


class Miniatura(QFrame):
    """Una copia del grupo en la columna derecha: casilla, tamano, insignia y miniatura."""

    def __init__(self, ventana, archivo):
        super().__init__()
        self.ventana, self.archivo = ventana, archivo
        self.setObjectName("miniatura")
        self.casilla = Casilla(16)
        self.casilla.clicked.connect(lambda: ventana.marcar(archivo))
        self.dibujo = QLabel()
        self.dibujo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cabeza, _, _ = _tamano_e_insignia(archivo)
        derecha = QVBoxLayout()
        derecha.setSpacing(2)
        derecha.addLayout(cabeza)
        derecha.addWidget(self.dibujo)
        fila = QHBoxLayout(self)
        fila.setContentsMargins(4, 2, 4, 2)
        fila.addWidget(self.casilla)
        fila.addLayout(derecha, 1)

    def pintar(self, lado, actual):
        self.setProperty("actual", actual)
        self.style().unpolish(self)
        self.style().polish(self)
        self.casilla.fijar(self.archivo)
        leida = self.ventana.leida(self.archivo.ruta)
        if leida is None:
            self.dibujo.setPixmap(imagen("square", tema.BORDER_CONTROL, lado // 2))
            return
        pm = QPixmap.fromImage(leida.scaled(lado, lado, Qt.AspectRatioMode.KeepAspectRatio,
                                            Qt.TransformationMode.SmoothTransformation))
        self.dibujo.setPixmap(con_aspa(pm) if self.archivo.marcado else pm)

    def mousePressEvent(self, evento):
        self.ventana.pagina.seleccionar_archivo(self.archivo)


class Previsualizar(QWidget):
    """La ventana flotante. `pagina` da los grupos a la vista, selecciona y marca."""

    cerrada = Signal()
    casillas_cambiadas = Signal(dict)

    def __init__(self, pagina, casillas):
        super().__init__(pagina, Qt.WindowType.Window)
        self.setWindowTitle("Previsualizar")
        self.setWindowIcon(icono("image", tema.ICON_BLUE, 32))
        self.pagina = pagina
        self.archivo = None
        self._leidas = {}               # (ruta, orientar) -> QImage o None
        self._situada = False

        unidad = QLabel()
        unidad.setPixmap(imagen("monitor", tema.ICON_BLUE, 40))
        self.marca = Casilla(18)
        self.marca.clicked.connect(lambda: self.archivo and self.marcar(self.archivo))
        self.nombre = QLabel()
        self.nombre.setObjectName("nombrePrevia")
        self.ruta = QLabel()
        self.ruta.setObjectName("rutaPrevia")
        textos = QVBoxLayout()
        textos.setSpacing(0)
        textos.addWidget(self.nombre)
        textos.addWidget(self.ruta)
        self.anterior = QPushButton(icono("chevron-left", tema.TEXT_SECONDARY, 22), "")
        self.siguiente = QPushButton(icono("chevron-right", tema.TEXT_SECONDARY, 22), "")
        for flecha in (self.anterior, self.siguiente):
            flecha.setObjectName("flechaGrupo")
        self.anterior.clicked.connect(lambda: self.ir_a_grupo(-1))
        self.siguiente.clicked.connect(lambda: self.ir_a_grupo(1))
        self.grupo = QLabel()
        caja_grupo = QFrame()
        caja_grupo.setObjectName("grupoPrevia")
        fila_grupo = QHBoxLayout(caja_grupo)
        fila_grupo.setContentsMargins(4, 4, 4, 4)
        fila_grupo.addWidget(self.anterior)
        fila_grupo.addWidget(self.grupo)
        fila_grupo.addWidget(self.siguiente)
        cabecera = QHBoxLayout()
        cabecera.addWidget(unidad)
        cabecera.addWidget(self.marca, 0, Qt.AlignmentFlag.AlignTop)
        cabecera.addLayout(textos)
        cabecera.addStretch()
        cabecera.addWidget(caja_grupo, 0, Qt.AlignmentFlag.AlignTop)

        self.cabeza_imagen = QWidget()
        cabeza, self.tamano, self.insignia = _tamano_e_insignia_vacia()
        self.cabeza_imagen.setLayout(cabeza)
        self.imagen = QLabel()
        self.imagen.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lienzo = QScrollArea()
        self.lienzo.setObjectName("lienzoPrevia")
        self.lienzo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lienzo.setWidget(self.imagen)
        centro = QVBoxLayout()
        centro.addWidget(self.cabeza_imagen)
        centro.addWidget(self.lienzo, 1)

        self.tabla = QTableWidget(0, 2)
        self.tabla.setObjectName("etiquetas")
        self.tabla.setHorizontalHeaderLabels(["Etiquetas", ""])
        self.tabla.verticalHeader().hide()
        self.tabla.setShowGrid(False)
        self.tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.tabla.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.tabla.verticalHeader().setDefaultSectionSize(16)
        self.tabla.setColumnWidth(0, 90)
        self.tabla.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.tabla.setWordWrap(False)
        self.tabla.setFixedWidth(330)

        self.columna = QWidget()
        self.lista_miniaturas = QVBoxLayout(self.columna)
        self.lista_miniaturas.setContentsMargins(0, 0, 0, 0)
        self.lista_miniaturas.setSpacing(4)
        self.lista_miniaturas.addStretch()
        self.miniaturas = []
        self.columna_scroll = QScrollArea()
        self.columna_scroll.setObjectName("miniaturas")
        self.columna_scroll.setWidgetResizable(True)
        self.columna_scroll.setWidget(self.columna)
        self.columna_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        cuerpo = QHBoxLayout()
        cuerpo.addLayout(centro, 1)
        cuerpo.addWidget(self.tabla)
        cuerpo.addWidget(self.columna_scroll)

        self.casillas = {}
        pie = QHBoxLayout()
        for clave, texto in (("ajustar", "Ajustar Imagen"), ("orientacion", "Orientación correcta"),
                             ("etiquetas", "Mostrar Etiquetas"),
                             ("miniaturas", "Mostrar miniaturas")):
            casilla = QCheckBox(texto)
            guardada = casillas.get(clave)
            casilla.setChecked(guardada if isinstance(guardada, bool) else CASILLAS[clave])
            casilla.toggled.connect(self._al_cambiar_casilla)
            self.casillas[clave] = casilla
            pie.addWidget(casilla)
            pie.addSpacing(6)
        self.ayuda = BotonAyuda()
        self.ayuda.setEnabled(False)            # la ayuda no tiene REQ
        pie.addWidget(self.ayuda)
        pie.addStretch()
        self.flechas = QLabel()                 # decorativo (SPEC 12.16)
        self.flechas.setPixmap(imagen("maximize-2", tema.TEXT_SECONDARY, 16))
        self.deslizante = QSlider(Qt.Orientation.Horizontal)
        self.deslizante.setRange(40, 200)
        self.deslizante.setValue(MINIATURA)
        self.deslizante.setFixedWidth(110)
        self.deslizante.valueChanged.connect(lambda _: self._pintar_miniaturas())
        pie.addWidget(self.flechas)
        pie.addWidget(self.deslizante)

        caja = QVBoxLayout(self)
        caja.setContentsMargins(10, 6, 10, 10)
        caja.addLayout(cabecera)
        caja.addLayout(cuerpo, 1)
        caja.addLayout(pie)
        self._visibilidad()

    # ---- datos ----

    def leida(self, ruta):
        """La imagen del archivo, con la orientacion pedida; None si no es imagen."""
        orientar = self.casillas["orientacion"].isChecked()
        clave = (ruta, orientar)
        if clave not in self._leidas:
            self._leidas[clave] = cargar(ruta, orientar)[0] if es_imagen(ruta) else None
        return self._leidas[clave]

    def olvidar(self):
        """Otro resultado: las imagenes leidas ya no sirven."""
        self._leidas.clear()

    def _grupo_de(self, archivo):
        grupos = self.pagina.grupos_a_la_vista()
        for i, g in enumerate(grupos):
            if any(a is archivo for a in g):
                return grupos, i
        return grupos, None

    def _con_imagen(self, grupo):
        return next((a for a in grupo if es_imagen(a.ruta)), None)

    def destino(self, paso):
        """El primer archivo con imagen del grupo anterior (-1) o siguiente (1) que la tiene."""
        if self.archivo is None:
            return None
        grupos, i = self._grupo_de(self.archivo)
        if i is None:
            return None
        orden = range(i - 1, -1, -1) if paso < 0 else range(i + 1, len(grupos))
        return next((self._con_imagen(grupos[j]) for j in orden
                     if self._con_imagen(grupos[j])), None)

    # ---- lo que pide la pagina ----

    def mostrar(self, archivo):
        """El archivo de la fila seleccionada; sin seleccion, el primero del Grupo 1 (20q)."""
        if archivo is None:
            grupos = self.pagina.grupos_a_la_vista()
            archivo = grupos[0][0] if grupos else None
        self.archivo = archivo
        self.refrescar()

    def refrescar(self):
        a = self.archivo
        imagen_leida = self.leida(a.ruta) if a else None
        hay = imagen_leida is not None
        self.marca.setVisible(a is not None)
        if a is not None:
            self.marca.fijar(a)
            self.grupo.setText("Grupo %d" % a.grupo)
        else:
            self.grupo.setText("")
        self.nombre.setText(ntpath.basename(a.ruta) if hay else "")      # 17j: sin texto
        self.ruta.setText(ntpath.dirname(a.ruta).rstrip("\\") + "\\" if hay else "")
        self.anterior.setEnabled(self.destino(-1) is not None)
        self.siguiente.setEnabled(self.destino(1) is not None)
        for clave in ("ajustar", "orientacion"):
            self.casillas[clave].setEnabled(hay)
        self.cabeza_imagen.setVisible(hay)
        if hay:
            self.tamano.setText(formato.tamano(a.tamano))
            self.insignia.setText(extension(a.ruta).upper())
        self._pintar_imagen()
        self._pintar_etiquetas(a, imagen_leida)
        self._armar_miniaturas(hay)
        self._visibilidad()

    def ir_a_grupo(self, paso):
        destino = self.destino(paso)
        if destino is not None:
            self.pagina.seleccionar_archivo(destino)

    def marcar(self, archivo):
        self.pagina.marcar_archivo(archivo, not archivo.marcado)

    # ---- pintar ----

    def _pintar_imagen(self):
        leida = self.leida(self.archivo.ruta) if self.archivo else None
        if leida is None:
            self.lienzo.setWidgetResizable(True)
            self.imagen.setPixmap(imagen("image", tema.BORDER_CONTROL, 160))
            return
        pm = QPixmap.fromImage(leida)
        if self.casillas["ajustar"].isChecked():
            self.lienzo.setWidgetResizable(True)
            hueco = self.lienzo.viewport().size()
            if pm.width() > hueco.width() or pm.height() > hueco.height():
                pm = pm.scaled(hueco, Qt.AspectRatioMode.KeepAspectRatio,
                               Qt.TransformationMode.SmoothTransformation)
            self.imagen.setPixmap(pm)
        else:
            self.lienzo.setWidgetResizable(False)
            self.imagen.setPixmap(pm)
            self.imagen.adjustSize()

    def _pintar_etiquetas(self, archivo, leida):
        filas = etiquetas(archivo.ruta, leida, self._guardado(archivo.ruta)) if leida else []
        self.tabla.setRowCount(len(filas))
        for i, (clave, valor) in enumerate(filas):
            self.tabla.setItem(i, 0, QTableWidgetItem(clave))
            self.tabla.setItem(i, 1, QTableWidgetItem(valor))

    def _guardado(self, ruta):
        return cargar(ruta, False)[1] if extension(ruta) == "avif" else \
            (lambda s: (s.width(), s.height()))(QImageReader(ruta).size())

    def _armar_miniaturas(self, hay):
        for m in self.miniaturas:
            self.lista_miniaturas.removeWidget(m)
            m.hide()
            m.deleteLater()
        self.miniaturas = []
        if hay:
            grupos, i = self._grupo_de(self.archivo)
            for a in grupos[i] if i is not None else [self.archivo]:
                m = Miniatura(self, a)
                self.lista_miniaturas.insertWidget(len(self.miniaturas), m)
                self.miniaturas.append(m)
        self._pintar_miniaturas()

    def _pintar_miniaturas(self):
        lado = self.deslizante.value()
        for m in self.miniaturas:
            m.pintar(lado, m.archivo is self.archivo)
        self.columna_scroll.setFixedWidth(lado + 70)

    def refrescar_marcas(self):
        if self.archivo is not None:
            self.marca.fijar(self.archivo)
            self._pintar_miniaturas()

    def _visibilidad(self):
        """Sin "Mostrar miniaturas" se van la columna, el deslizante y su icono (SPEC 12.16)."""
        con_miniaturas = self.casillas["miniaturas"].isChecked() and bool(self.miniaturas)
        self.columna_scroll.setVisible(con_miniaturas)
        self.deslizante.setVisible(self.casillas["miniaturas"].isChecked())
        self.flechas.setVisible(self.casillas["miniaturas"].isChecked())
        hay = self.archivo is not None and self.leida(self.archivo.ruta) is not None
        self.tabla.setVisible(self.casillas["etiquetas"].isChecked() and hay)

    def _al_cambiar_casilla(self):
        if self.archivo is not None:
            self.refrescar()
        self._visibilidad()
        self.casillas_cambiadas.emit(self.valores())

    def valores(self):
        return {clave: c.isChecked() for clave, c in self.casillas.items()}

    # ---- ventana ----

    def showEvent(self, evento):
        if not self._situada:           # la primera vez, sobre la ventana principal (D-03)
            self._situada = True
            self.resize(985, 592)
            marco = self.pagina.window().frameGeometry()
            self.move(marco.center() - self.rect().center())
        super().showEvent(evento)

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        if self.archivo is not None:
            self._pintar_imagen()

    def closeEvent(self, evento):
        super().closeEvent(evento)
        self.cerrada.emit()


def _tamano_e_insignia_vacia():
    fila = QHBoxLayout()
    fila.setContentsMargins(0, 0, 0, 0)
    fila.setSpacing(2)
    fila.addStretch()
    tamano = QLabel()
    tamano.setObjectName("monoGrande")
    insignia = QLabel()
    insignia.setObjectName("insignia")
    fila.addWidget(tamano)
    fila.addWidget(insignia)
    return fila, tamano, insignia
