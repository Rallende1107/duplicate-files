"""Panel de busqueda sobre la lista de duplicados (REQ-011): SPEC 12.11 y 12.16, capturas 08m,
08n, 17m, 17n, 20b a 20d.

Si un texto coincide lo decide core.filtros.coincide; la pagina (gui.duplicados) da el texto de
cada columna, selecciona la fila y guarda el filtro.
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFrame, QHBoxLayout, QLabel, QPushButton,
                               QVBoxLayout)

from core.filtros import coincide
from gui import tema
from gui.componentes import icono, imagen

FINALIZADO = "Finalizado, no se han encontrado más."


class Busqueda(QFrame):
    cerrado = Signal()

    def __init__(self, pagina, columnas):
        """`columnas`: (texto del desplegable, columna de la lista), como en 17m."""
        super().__init__()
        self.pagina = pagina
        self.columnas = columnas
        lupa = QLabel()
        lupa.setPixmap(imagen("search", tema.TEXT_SECONDARY, 22))
        self.campo = QComboBox()
        self.campo.setEditable(True)
        self.campo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)    # el historial, a mano
        self.columna = QComboBox()
        self.columna.addItems([texto for texto, _ in columnas])
        self.cerrar = QPushButton()
        self.cerrar.setObjectName("cerrarPanel")
        self.cerrar.setIcon(icono("x", tema.TEXT_SECONDARY, 18))
        self.cerrar.clicked.connect(self.cerrado)
        self.buscar = QPushButton("Buscar")
        self.siguiente = QPushButton("Buscar siguiente")
        self.filtrar = QPushButton(icono("funnel"), "Usar como filtro")
        self.quitar = QPushButton(icono("funnel-x"), "Eliminar filtro")
        self.mayusculas = QCheckBox("Distinguir mayúsculas y minúsculas")
        self.completa = QCheckBox("Comparar columna completa")
        self.aviso = QLabel(FINALIZADO)
        self.aviso.setObjectName("finalizado")
        self.aviso.hide()
        self.buscar.clicked.connect(lambda: self.hacer(0))
        self.siguiente.clicked.connect(lambda: self.hacer(None))
        self.filtrar.clicked.connect(self.usar_como_filtro)
        self.quitar.clicked.connect(lambda: self.pagina.poner_filtro("texto", None))
        self.campo.editTextChanged.connect(self._habilitar)
        self.campo.lineEdit().returnPressed.connect(lambda: self.hacer(0))

        arriba = QHBoxLayout()
        arriba.setSpacing(8)
        arriba.addWidget(lupa)
        arriba.addWidget(self.campo, 1)
        arriba.addWidget(self.columna)
        arriba.addSpacing(10)
        arriba.addWidget(self.cerrar)
        abajo = QHBoxLayout()
        abajo.setSpacing(6)
        abajo.addSpacing(30)
        for w in (self.buscar, self.siguiente, self.filtrar, self.quitar):
            abajo.addWidget(w)
        abajo.addSpacing(8)
        abajo.addWidget(self.mayusculas)
        abajo.addSpacing(8)
        abajo.addWidget(self.completa)
        abajo.addStretch()
        aviso = QHBoxLayout()
        aviso.addSpacing(30)
        aviso.addWidget(self.aviso)
        aviso.addStretch()
        caja = QVBoxLayout(self)
        caja.setContentsMargins(8, 4, 8, 4)
        caja.setSpacing(6)
        caja.addLayout(arriba)
        caja.addLayout(abajo)
        caja.addLayout(aviso)
        self._habilitar()
        self.actualizar()

    def texto(self):
        return self.campo.currentText()

    def _habilitar(self, *_):
        hay = bool(self.texto())
        self.buscar.setEnabled(hay)
        self.siguiente.setEnabled(hay)

    def actualizar(self):
        """"Eliminar filtro" solo con el filtro de texto puesto."""
        self.quitar.setEnabled(self.pagina.filtrado.texto is not None)

    def _al_historial(self, texto):
        """Cada texto una vez, en el orden de su primer uso (20c)."""
        if self.campo.findText(texto, Qt.MatchFlag.MatchExactly
                               | Qt.MatchFlag.MatchCaseSensitive) < 0:
            self.campo.addItem(texto)
        self.campo.setEditText(texto)

    def coincide(self, archivo):
        columna = self.columnas[self.columna.currentIndex()][1]
        return coincide(self.pagina.texto_de(archivo, columna), self.texto(),
                        self.mayusculas.isChecked(), self.completa.isChecked())

    def hacer(self, desde):
        """"Buscar" (desde la fila 0) o "Buscar siguiente" (desde la siguiente a la actual).
        Sin mas coincidencias no vuelve al principio: avisa y deja la seleccion."""
        texto = self.texto()
        if not texto:
            return
        self._al_historial(texto)
        if desde is None:
            actual = self.pagina.lista.currentIndex()
            desde = actual.row() + 1 if actual.isValid() else 0
        modelo = self.pagina.modelo
        for fila in range(desde, modelo.rowCount()):
            if self.coincide(modelo.archivo(fila)):
                self.aviso.hide()
                self.pagina.seleccionar_fila(fila)
                return
        self.aviso.show()

    def usar_como_filtro(self):
        texto = self.texto()
        resultado = self.pagina.modelo.resultado
        if resultado is None:
            return
        if texto:
            self._al_historial(texto)
        ids = frozenset(id(a) for g in resultado.grupos for a in g if self.coincide(a))
        self.pagina.filtrar_texto(texto, ids)
