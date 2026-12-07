"""Componentes comunes de DCP (REQ-002). Los colores vienen de gui.tema."""

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLabel, QPushButton,
                               QWidget)

from gui import tema


def imagen(nombre, color, lado, trazo=2):
    """Icono de assets/iconos pintado de un color, como imagen de `lado` px.

    `trazo` es el grosor de linea en la rejilla de 24 del SVG (2 = el original).
    """
    archivo = tema.ICONOS / (nombre + ".svg")
    if not archivo.is_file():
        raise FileNotFoundError("No existe el icono '%s' (%s)" % (nombre, archivo))
    svg = archivo.read_text(encoding="utf-8").replace("currentColor", color)
    svg = svg.replace('stroke-width="2"', 'stroke-width="%s"' % trazo)
    escala = QApplication.instance().devicePixelRatio()
    pm = QPixmap(round(lado * escala), round(lado * escala))
    pm.fill(Qt.GlobalColor.transparent)
    pintor = QPainter(pm)
    QSvgRenderer(QByteArray(svg.encode("utf-8"))).render(pintor)
    pintor.end()
    pm.setDevicePixelRatio(escala)
    return pm


def icono(nombre, color=tema.TEXT_SECONDARY, lado=tema.LIST_ICON):
    """Icono para botones: del color dado y atenuado cuando el boton se deshabilita."""
    ic = QIcon(imagen(nombre, color, lado))
    ic.addPixmap(imagen(nombre, tema.BORDER_BUTTON, lado), QIcon.Mode.Disabled)
    return ic


def _etiqueta_icono(nombre, color, lado):
    et = QLabel()
    et.setPixmap(imagen(nombre, color, lado))
    et.setFixedSize(lado, lado)
    return et


class BotonPrincipal(QPushButton):
    """Como el boton, de 40 px y texto mayor ("Analizar ahora")."""


class BotonAyuda(QPushButton):
    def __init__(self):
        super().__init__("?")
        self.setFixedSize(tema.HELP_BUTTON, tema.HELP_BUTTON)


class Cabecera(QFrame):
    """Cabecera de seccion (por defecto) o de pagina (otro alto y color)."""

    def __init__(self, titulo, nombre_icono, color=tema.BRAND_PRIMARY,
                 alto=tema.SECTION_HEADER_HEIGHT, ayuda=False):
        super().__init__()
        self.setFixedHeight(alto)
        self.setStyleSheet("Cabecera { background: %s; }" % color)
        fila = QHBoxLayout(self)
        fila.setContentsMargins(10, 0, 10, 0)
        fila.setSpacing(16)
        self._icono = _etiqueta_icono(nombre_icono, tema.TEXT_ON_BRAND, 24)
        self._titulo = QLabel(titulo)
        fila.addWidget(self._icono)
        fila.addWidget(self._titulo)
        self.ayuda = BotonAyuda() if ayuda else None
        if ayuda:
            fila.addWidget(self.ayuda)
        fila.addStretch()

    def titulo(self):
        return self._titulo.text()

    def fijar(self, titulo, nombre_icono, color):
        """Cambia titulo, icono y color: la cabecera de estado de Buscando."""
        self._titulo.setText(titulo)
        self._icono.setPixmap(imagen(nombre_icono, tema.TEXT_ON_BRAND, 24))
        self.setStyleSheet("Cabecera { background: %s; }" % color)


class Subpestana(QPushButton):
    """Subpestana vertical: icono + texto; la activa, amarilla y con marca verde."""

    def __init__(self, texto, nombre_icono):
        super().__init__()
        self.setCheckable(True)
        self.setAutoExclusive(True)
        self.setFixedSize(tema.SIDE_TAB_WIDTH, tema.SIDE_TAB_HEIGHT)
        fila = QHBoxLayout(self)
        fila.setContentsMargins(4, 0, 4, 0)
        fila.setSpacing(6)
        self._marca = _etiqueta_icono("check", tema.ICON_GREEN_DARK, 24)
        hueco = self._marca.sizePolicy()
        hueco.setRetainSizeWhenHidden(True)        # la marca ocupa su sitio aunque no se vea
        self._marca.setSizePolicy(hueco)
        self._marca.hide()
        fila.addWidget(self._marca)
        fila.addWidget(_etiqueta_icono(nombre_icono, tema.TEXT_SECONDARY, 28))
        fila.addWidget(QLabel(texto))
        fila.addStretch()
        self.toggled.connect(self._marca.setVisible)


class LineaInformativa(QWidget):
    def __init__(self, texto):
        super().__init__()
        fila = QHBoxLayout(self)
        fila.setContentsMargins(0, 0, 0, 0)
        fila.setSpacing(6)
        fila.addWidget(_etiqueta_icono("info", tema.ICON_BLUE, 18), 0,
                       Qt.AlignmentFlag.AlignTop)
        et = QLabel(texto)
        et.setWordWrap(True)
        fila.addWidget(et, 1)
