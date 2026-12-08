"""Vista de miniaturas de la lista de duplicados (REQ-012): SPEC 12.13 y 12.16, capturas 17b,
20k a 20n.

Un bloque por grupo con una ficha por archivo. La seleccion y las marcas son las de la lista
(gui.duplicados): pulsar una ficha selecciona su fila y la casilla pide la marca a la pagina.
Las imagenes se leen al pintarse la ficha, no al armar el mosaico.
"""

import ntpath

from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtGui import QImageReader, QImageIOHandler, QPixmap
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QLayout, QPushButton, QScrollArea,
                               QSlider, QVBoxLayout, QWidget)

from core import formato
from gui import tema
from gui.componentes import imagen
from gui.previsualizar import Casilla, cargar, con_aspa, es_imagen, extension

LADO = 190                              # ancho por defecto de una miniatura (17b)
VACIO = 24                              # recuadro de un archivo que no es imagen (20k)


class Flujo(QLayout):
    """Las fichas una tras otra, saltando de linea cuando no caben."""

    def __init__(self, padre=None):
        super().__init__(padre)
        self._items = []
        self.setSpacing(4)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, ancho):
        return self._colocar(QRect(0, 0, ancho, 0), False)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._colocar(rect, True)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        tam = QSize()
        for item in self._items:
            tam = tam.expandedTo(item.minimumSize())
        m = self.contentsMargins()
        return tam + QSize(m.left() + m.right(), m.top() + m.bottom())

    def _colocar(self, rect, mover):
        m = self.contentsMargins()
        x, y, alto = rect.x() + m.left(), rect.y() + m.top(), 0
        derecha = rect.right() - m.right()
        for item in self._items:
            tam = item.sizeHint()
            if x + tam.width() > derecha and alto:
                x, y, alto = rect.x() + m.left(), y + alto + self.spacing(), 0
            if mover:
                item.setGeometry(QRect(QPoint(x, y), tam))
            x += tam.width() + self.spacing()
            alto = max(alto, tam.height())
        return y + alto + m.bottom() - rect.y()


def _proporcion(ruta):
    """Alto / ancho de la imagen como se vera (con la orientacion EXIF); 0.625 si no se sabe."""
    lector = QImageReader(ruta)
    tam = lector.size()
    if not tam.isValid() or not tam.width():
        return 0.625
    alto, ancho = tam.height(), tam.width()
    if lector.transformation() & QImageIOHandler.Transformation.TransformationRotate90:
        alto, ancho = ancho, alto
    return alto / ancho


class Dibujo(QLabel):
    """La miniatura: se lee la primera vez que se pinta."""

    def __init__(self, ficha, lado):
        super().__init__()
        self.ficha, self.lado = ficha, lado
        self.original = None
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ruta = ficha.archivo.ruta
        if es_imagen(ruta):
            self.setFixedSize(lado, round(lado * (_proporcion(ruta)
                                                 if extension(ruta) != "avif" else 0.625)))
        else:
            self.setObjectName("vacio")
            self.setFixedSize(VACIO, VACIO)

    def paintEvent(self, evento):
        if self.original is None and self.objectName() != "vacio":
            leida = cargar(self.ficha.archivo.ruta, True)[0]
            self.original = QPixmap() if leida is None else QPixmap.fromImage(
                leida.scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio,
                             Qt.TransformationMode.SmoothTransformation))
            self.pintar()
        super().paintEvent(evento)

    def pintar(self):
        if self.original is None or self.original.isNull():
            return
        self.setPixmap(con_aspa(self.original) if self.ficha.archivo.marcado else self.original)


class Ficha(QFrame):
    def __init__(self, mosaico, archivo, lado):
        super().__init__()
        self.mosaico, self.archivo = mosaico, archivo
        self.setObjectName("ficha")
        self.tamano = QLabel(formato.tamano(archivo.tamano))
        self.tamano.setObjectName("tamanoFicha")
        self.tamano.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.dibujo = Dibujo(self, lado)
        self.casilla = Casilla(14)
        self.casilla.clicked.connect(
            lambda: mosaico.pagina.marcar_archivo(archivo, not archivo.marcado))
        # el nombre puede partirse tras el punto ("informe." / "txt", 17b)
        self.nombre = QLabel(ntpath.basename(archivo.ruta).replace(".", ".​"))
        self.nombre.setObjectName("nombreFicha")
        self.nombre.setWordWrap(True)
        self.ruta = QLabel(ntpath.dirname(archivo.ruta).rstrip("\\") + "\\")
        self.ruta.setWordWrap(True)
        ancho = max(lado if es_imagen(archivo.ruta) else 0, 80)
        for texto in (self.nombre, self.ruta):
            texto.setFixedWidth(ancho - 22)
        pie = QHBoxLayout()
        pie.setSpacing(4)
        pie.addWidget(self.casilla, 0, Qt.AlignmentFlag.AlignTop)
        textos = QVBoxLayout()
        textos.setSpacing(0)
        textos.addWidget(self.nombre)
        textos.addWidget(self.ruta)
        pie.addLayout(textos)
        caja = QVBoxLayout(self)
        caja.setContentsMargins(2, 0, 2, 2)
        caja.setSpacing(2)
        caja.addWidget(self.tamano)
        caja.addWidget(self.dibujo, 0, Qt.AlignmentFlag.AlignHCenter)
        caja.addLayout(pie)
        self.setFixedWidth(ancho + 6)
        self.casilla.fijar(archivo)

    def mostrar_textos(self, tamano, nombre, ruta):
        self.tamano.setVisible(tamano)
        self.nombre.setVisible(nombre)
        self.ruta.setVisible(ruta)

    def fijar_seleccion(self, elegida):
        if self.property("elegida") != elegida:
            self.setProperty("elegida", elegida)
            self.style().unpolish(self)
            self.style().polish(self)

    def refrescar_marca(self):
        self.casilla.fijar(self.archivo)
        self.dibujo.pintar()

    def mousePressEvent(self, evento):
        pagina = self.mosaico.pagina
        pagina.seleccionar_archivo(self.archivo)
        if evento.button() == Qt.MouseButton.RightButton:
            fila = pagina.lista.currentIndex().row()
            pagina.menu_de(fila).popup(evento.globalPosition().toPoint())


class Mosaico(QWidget):
    """El tercer modo de lista: bloques por grupo y, a la derecha, textos y tamano (17b)."""

    def __init__(self, pagina):
        super().__init__()
        self.pagina = pagina
        self.fichas = []
        self.bloques = []
        self._pendiente = True
        self.interior = QWidget()
        self.interior.setObjectName("interiorMosaico")
        self.pila = QVBoxLayout(self.interior)
        self.pila.setContentsMargins(0, 0, 0, 0)
        self.pila.setSpacing(0)
        self.pila.addStretch()
        self.scroll = QScrollArea()
        self.scroll.setObjectName("mosaico")
        self.scroll.setWidgetResizable(True)
        self.scroll.setWidget(self.interior)

        ojo = QLabel()
        ojo.setPixmap(imagen("eye", tema.TEXT_SECONDARY, 26))
        self.textos = {}
        derecha = QVBoxLayout()
        derecha.setSpacing(8)
        derecha.addWidget(ojo, 0, Qt.AlignmentFlag.AlignHCenter)
        for clave, texto, marcado in (("tamano", "Tamaño", True),
                                      ("nombre", "Nombre de archivo", True),
                                      ("ruta", "Ruta", False)):
            boton = QPushButton(texto)
            boton.setObjectName("textoFicha")
            boton.setCheckable(True)
            boton.setChecked(marcado)
            boton.toggled.connect(self._mostrar_textos)
            self.textos[clave] = boton
            derecha.addWidget(boton)
        derecha.addSpacing(24)
        flechas = QLabel()
        flechas.setPixmap(imagen("maximize-2", tema.TEXT_SECONDARY, 18))
        derecha.addWidget(flechas, 0, Qt.AlignmentFlag.AlignHCenter)
        self.deslizante = QSlider(Qt.Orientation.Vertical)
        self.deslizante.setRange(60, 320)
        self.deslizante.setValue(LADO)
        self.deslizante.setFixedHeight(90)
        self.deslizante.sliderReleased.connect(self.armar)
        self.deslizante.valueChanged.connect(
            lambda _: not self.deslizante.isSliderDown() and self.armar())
        derecha.addWidget(self.deslizante, 0, Qt.AlignmentFlag.AlignHCenter)
        derecha.addStretch()
        fila = QHBoxLayout(self)
        fila.setContentsMargins(0, 0, 0, 0)
        fila.setSpacing(4)
        fila.addWidget(self.scroll, 1)
        fila.addLayout(derecha)

        modelo = pagina.modelo
        modelo.modelReset.connect(self._cambio_la_lista)
        modelo.rowsRemoved.connect(self._cambio_la_lista)
        modelo.marcas.connect(self.refrescar_marcas)
        pagina.lista.selectionModel().selectionChanged.connect(self.refrescar_seleccion)

    def _cambio_la_lista(self, *_):
        self._pendiente = True
        if self.isVisible():
            self.armar()

    def showEvent(self, evento):
        super().showEvent(evento)
        if self._pendiente:
            self.armar()

    def armar(self):
        """Vuelve a poner los bloques con las filas que hay a la vista."""
        self._pendiente = False
        for bloque in self.bloques:
            self.pila.removeWidget(bloque)
            bloque.hide()
            bloque.deleteLater()
        self.bloques, self.fichas = [], []
        lado = self.deslizante.value()
        con_recuento = self.pagina.filtrado.activos() > 0          # 20m
        for grupo in self.pagina.grupos_a_la_vista():
            bloque = QFrame()
            bloque.setObjectName("bloque")
            caja = QVBoxLayout(bloque)
            caja.setContentsMargins(4, 4, 4, 6)
            titulo = "Grupo %d" % grupo[0].grupo
            if con_recuento:
                titulo += "   -   %d archivos" % len(grupo)
            rotulo = QLabel(titulo)
            rotulo.setObjectName("tituloBloque")
            caja.addWidget(rotulo)
            flujo = Flujo()
            for a in grupo:
                ficha = Ficha(self, a, lado)
                flujo.addWidget(ficha)
                self.fichas.append(ficha)
            caja.addLayout(flujo)
            self.pila.insertWidget(len(self.bloques), bloque)
            self.bloques.append(bloque)
        self._mostrar_textos()
        self.refrescar_seleccion()

    def _mostrar_textos(self, *_):
        valores = [self.textos[c].isChecked() for c in ("tamano", "nombre", "ruta")]
        for ficha in self.fichas:
            ficha.mostrar_textos(*valores)

    def refrescar_marcas(self):
        for ficha in self.fichas:
            ficha.refrescar_marca()

    def refrescar_seleccion(self, *_):
        elegidos = {id(a) for a in self.pagina.seleccionados()}
        for ficha in self.fichas:
            ficha.fijar_seleccion(id(ficha.archivo) in elegidos)
        actual = self.pagina.actual()
        ficha = next((f for f in self.fichas if f.archivo is actual), None)
        if ficha is not None and self.isVisible():
            self.scroll.ensureWidgetVisible(ficha)
