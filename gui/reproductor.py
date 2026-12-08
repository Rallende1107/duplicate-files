"""Franja del reproductor bajo la lista (REQ-011): SPEC 12.13 y 12.16, capturas 17k, 17l, 20j.

En Modo Regular los controles van deshabilitados (17l); reproducir llega con REQ-022 y REQ-023.
"Ampliar" la saca a una ventana flotante y "contraer" la devuelve.
"""

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout

from gui import tema
from gui.componentes import icono, imagen

TITULO = "Reproductor multimedia"
ALTO = 185                              # 17k
FLOTANTE = (685, 340)                   # 20j


class Reproductor(QFrame):
    cerrado = Signal()
    ampliado = Signal(bool)             # True: ventana flotante; False: de vuelta bajo la lista

    def __init__(self):
        super().__init__()
        self.setWindowTitle(TITULO)
        self.setWindowIcon(icono("circle-play", tema.TEXT_SECONDARY, 32))
        self.controles = []
        fila = QHBoxLayout()
        fila.setSpacing(6)
        for nombre in ("play", "pause", "square", "skip-back"):
            boton = QPushButton(icono(nombre, tema.TEXT_SECONDARY, 18), "")
            boton.setObjectName("control")
            boton.setIconSize(QSize(18, 18))
            boton.setEnabled(False)                 # Modo Regular (17l, D-04)
            self.controles.append(boton)
            fila.addWidget(boton)
        fila.addSpacing(30)
        self.posicion = QSlider(Qt.Orientation.Horizontal)
        self.posicion.setFixedWidth(150)
        self.posicion.setEnabled(False)
        fila.addWidget(self.posicion)
        fila.addSpacing(60)
        altavoz = QLabel()
        altavoz.setPixmap(imagen("volume-2", tema.TEXT_SECONDARY, 20))
        self.volumen = QSlider(Qt.Orientation.Horizontal)
        self.volumen.setFixedWidth(90)
        self.volumen.setRange(0, 100)
        self.volumen.setValue(80)
        fila.addWidget(altavoz)
        fila.addWidget(self.volumen)
        fila.addStretch()
        self.ampliar = QPushButton(icono("maximize-2", tema.TEXT_SECONDARY, 18), "")
        self.ampliar.setObjectName("control")
        self.ampliar.setToolTip("Ampliar")
        self.ampliar.clicked.connect(lambda: self.ampliado.emit(not self.flotante()))
        self.cerrar = QPushButton(icono("x", tema.BRAND_DANGER, 18), "")
        self.cerrar.setObjectName("control")
        self.cerrar.clicked.connect(self.cerrado)
        fila.addWidget(self.ampliar)
        fila.addWidget(self.cerrar)
        self.pantalla = QFrame()
        self.pantalla.setObjectName("pantalla")
        caja = QVBoxLayout(self)
        caja.setContentsMargins(0, 4, 0, 0)
        caja.setSpacing(6)
        caja.addLayout(fila)
        caja.addWidget(self.pantalla, 1)
        self.setFixedHeight(ALTO)

    def flotante(self):
        return self.isWindow()

    def como_ventana(self, flotante):
        """Cambia el boton y el alto; la pagina mueve la franja de sitio."""
        self.ampliar.setIcon(icono("minimize-2" if flotante else "maximize-2",
                                   tema.TEXT_SECONDARY, 18))
        self.ampliar.setToolTip("Contraer" if flotante else "Ampliar")
        if flotante:
            self.setMinimumHeight(0)
            self.setMaximumHeight(16777215)
            self.resize(*FLOTANTE)
        else:
            self.setFixedHeight(ALTO)

    def closeEvent(self, evento):
        """La "✕" de la ventana flotante cierra el reproductor."""
        super().closeEvent(evento)
        self.cerrado.emit()
