"""Demo 11: un ejemplar de cada control y componente del tema (REQ-002)."""

from PySide6.QtWidgets import (QCheckBox, QComboBox, QGridLayout, QHBoxLayout, QLineEdit,
                               QMenu, QPushButton, QRadioButton, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from gui import tema
from gui.componentes import (BotonPrincipal, Cabecera, LineaInformativa, Subpestana,
                             icono)


def _fila(*widgets):
    fila = QHBoxLayout()
    for w in widgets:
        fila.addWidget(w)
    fila.addStretch()
    return fila


def _boton(texto, nombre_icono, habilitado=True, clase=QPushButton):
    b = clase(texto)
    b.setIcon(icono(nombre_icono))
    b.setEnabled(habilitado)
    return b


def _casilla(clase, texto, marcada, habilitada=True):
    c = clase(texto)
    c.setChecked(marcada)
    c.setEnabled(habilitada)
    return c


def galeria(ventana):
    centro = QWidget()
    rejilla = QGridLayout(centro)
    rejilla.setContentsMargins(14, 10, 10, 10)
    rejilla.setHorizontalSpacing(8)

    lado = QVBoxLayout()
    lado.setSpacing(tema.SIDE_TAB_GAP)
    for i, texto in enumerate(("Modo Regular", "Inactiva", "Otra inactiva")):
        sub = Subpestana(texto, "fingerprint")
        sub.setChecked(i == 0)
        lado.addWidget(sub)
    lado.addStretch()
    rejilla.addLayout(lado, 0, 0)

    col = QVBoxLayout()
    col.setSpacing(10)
    col.addWidget(Cabecera("Cabecera de sección", "fingerprint", ayuda=True))
    col.addWidget(Cabecera("Cabecera de página", "play", tema.BRAND_SECONDARY,
                           tema.PAGE_HEADER_HEIGHT))
    col.addWidget(Cabecera("Cabecera de página (aviso)", "info", tema.BRAND_DANGER,
                           tema.PAGE_HEADER_HEIGHT))

    col.addLayout(_fila(_boton("Botón", "check"), _boton("Deshabilitado", "check", False),
                        _boton("Analizar ahora", "play", clase=BotonPrincipal),
                        _boton("Cancelar", "check", False, BotonPrincipal)))

    radios = QWidget()                  # los radios se excluyen entre si dentro de su padre
    fila = QHBoxLayout(radios)
    fila.setContentsMargins(0, 0, 0, 0)
    fila.addWidget(_casilla(QRadioButton, "Radio elegido", True))
    fila.addWidget(_casilla(QRadioButton, "Radio", False))
    col.addLayout(_fila(_casilla(QCheckBox, "Casilla marcada", True),
                        _casilla(QCheckBox, "Casilla", False),
                        _casilla(QCheckBox, "Marcada deshabilitada", True, False),
                        _casilla(QCheckBox, "Deshabilitada", False, False), radios))

    desplegable = QComboBox()
    desplegable.addItems(["MD5", "SHA-1", "SHA-256"])
    apagado = QComboBox()
    apagado.addItem("Deshabilitado")
    apagado.setEnabled(False)
    campo = QLineEdit("Campo de texto")
    campo.setFixedWidth(260)
    con_menu = QPushButton("Botón con menú")
    menu = QMenu(con_menu)
    menu.addAction("Abrir archivo")
    menu.addAction("Deshabilitado").setEnabled(False)
    menu.addSeparator()
    menu.addAction("Propiedades")
    con_menu.setMenu(menu)
    col.addLayout(_fila(desplegable, apagado, campo, con_menu))

    col.addWidget(LineaInformativa("Línea informativa: icono azul y texto de 12 px."))

    tabla = QTableWidget(12, 3)
    tabla.setHorizontalHeaderLabels(["Nombre", "Tamaño", "Carpeta"])
    tabla.verticalHeader().hide()
    tabla.verticalHeader().setDefaultSectionSize(tema.GRID_ROW_HEIGHT)
    tabla.setShowGrid(False)
    tabla.setAlternatingRowColors(True)
    tabla.setFixedHeight(180)
    for f in range(12):
        for c, texto in enumerate(("archivo-%02d.txt" % f, "%d KB" % (f + 1), "carpeta")):
            tabla.setItem(f, c, QTableWidgetItem(texto))
    tabla.selectRow(1)
    col.addWidget(tabla)
    col.addStretch()
    rejilla.addLayout(col, 0, 1)
    rejilla.setColumnStretch(1, 1)
    ventana.setCentralWidget(centro)
