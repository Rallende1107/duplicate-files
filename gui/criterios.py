"""Pagina Criterios de analisis (REQ-004): Modo Regular por contenido exacto y metodo.

Lo que llega con REQ posteriores se muestra deshabilitado (plan DC-10). Las zonas "Mas
opciones de busqueda" y "Filtros de busqueda" todavia no se muestran.
"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QButtonGroup, QComboBox, QFrame, QHBoxLayout, QLabel,
                               QPushButton, QRadioButton, QSizePolicy, QVBoxLayout,
                               QWidget)

from core import ajustes, hashes
from gui import tema
from gui.componentes import Cabecera, Subpestana, icono

MODOS = (("Modo Regular", "fingerprint"), ("Modo de imagen", "camera"),
         ("Modo de audio", "music"), ("Modo de vídeo", "film"))


class Opcion(QFrame):
    """Opcion excluyente con titulo y descripcion; la elegida va resaltada."""

    def __init__(self, titulo, descripcion):
        super().__init__()
        # mide lo que su contenido: no se estira a lo ancho ni a lo alto
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.radio = QRadioButton()
        textos = QVBoxLayout()
        textos.setSpacing(0)
        textos.addStretch()
        textos.addWidget(QLabel(titulo))
        textos.addWidget(QLabel(descripcion))
        textos.addStretch()
        self.fila = QHBoxLayout(self)
        self.fila.setContentsMargins(8, 6, 6, 6)
        self.fila.setSpacing(6)
        self.fila.addWidget(self.radio)
        self.fila.addLayout(textos)
        self.radio.toggled.connect(self._resaltar)

    def _resaltar(self, elegida):
        self.setProperty("elegida", elegida)
        self.style().unpolish(self)         # para que la hoja de estilos vea el cambio
        self.style().polish(self)


class Expansor(QPushButton):
    """Texto con flecha en circulo: abajo plegado, arriba desplegado."""

    def __init__(self, texto):
        super().__init__(texto)
        self.setCheckable(True)
        self.toggled.connect(self._flecha)
        self._flecha(False)

    def _flecha(self, desplegado):
        self.setIcon(icono("circle-chevron-up" if desplegado else "circle-chevron-down",
                           tema.TEXT_PRIMARY, 18))


class Criterios(QWidget):
    def __init__(self, carpeta_ajustes=None):
        super().__init__()
        self._carpeta = carpeta_ajustes

        self.modos = []
        lado = QVBoxLayout()
        lado.setSpacing(tema.SIDE_TAB_GAP)
        for i, (texto, nombre_icono) in enumerate(MODOS):
            modo = Subpestana(texto, nombre_icono)
            modo.setChecked(i == 0)
            modo.setEnabled(i == 0)
            self.modos.append(modo)
            lado.addWidget(modo)
        lado.addStretch()

        self.exacto = Opcion("Contenido exacto",
                             "Archivos coincidentes por su exacto contenido.")
        self.similar = Opcion("Contenido Similar", "Coincidencia por contenido similar.")
        self.ignorar = Opcion(
            "Ignorar contenido",
            "Ignorar el contenido de los archivos y usar otro criterio indicado abajo, "
            "como el nombre o el tamaño.")
        self._grupo = QButtonGroup(self)
        for opcion in (self.exacto, self.similar, self.ignorar):
            self._grupo.addButton(opcion.radio)
        self.exacto.radio.setChecked(True)
        self.similar.setEnabled(False)
        self.ignorar.setEnabled(False)

        self.avanzada = Expansor("Configuración avanzada")
        self.metodo = QComboBox()
        self.metodo.addItems(hashes.METODOS)
        self.metodo.setCurrentText(hashes.normalizar(ajustes.leer(self._carpeta).get("metodo")))
        self.metodo.currentTextChanged.connect(self._guardar_metodo)
        self.fila_metodo = QWidget()
        fila = QHBoxLayout(self.fila_metodo)
        fila.setContentsMargins(12, 0, 14, 0)
        fila.addWidget(QLabel("Método de análisis"))
        fila.addWidget(self.metodo)
        self.fila_metodo.hide()
        self.avanzada.toggled.connect(self.fila_metodo.setVisible)
        extra = QVBoxLayout()
        extra.setSpacing(2)
        extra.addStretch()
        extra.addWidget(self.avanzada)
        extra.addWidget(self.fila_metodo)
        extra.addStretch()
        self.exacto.fila.addSpacing(12)
        self.exacto.fila.addLayout(extra)

        opciones = QVBoxLayout()
        opciones.setContentsMargins(16, 8, 0, 8)
        opciones.setSpacing(2)
        for opcion in (self.exacto, self.similar, self.ignorar):
            opciones.addWidget(opcion, 0, Qt.AlignmentFlag.AlignLeft)

        panel = QFrame()
        panel.setObjectName("panel")
        caja = QVBoxLayout(panel)
        caja.setContentsMargins(8, 9, 8, 0)
        caja.setSpacing(0)
        caja.addWidget(Cabecera("Modo Regular", "fingerprint", ayuda=True))
        caja.addLayout(opciones)
        derecha = QVBoxLayout()
        derecha.addWidget(panel)
        derecha.addStretch()

        pagina = QHBoxLayout(self)
        pagina.setContentsMargins(14, 11, 10, 10)
        pagina.setSpacing(0)
        pagina.addLayout(lado)
        pagina.addLayout(derecha, 1)

    def _guardar_metodo(self, metodo):
        datos = ajustes.leer(self._carpeta)
        datos["metodo"] = metodo
        ajustes.guardar(datos, self._carpeta)
