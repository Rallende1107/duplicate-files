"""Panel Asistente de Seleccion (REQ-008): recoge opciones y llama a core.seleccion.

Que archivo se marca lo decide core/; aqui solo se arma el panel. Lo que no se comprobo en
DCP (SPEC 12.12) va visible y deshabilitado. Con un filtro activo (REQ-010) opera sobre lo que
le da `ambito`: las filas a la vista.
"""

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFrame, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QScrollArea, QVBoxLayout, QWidget)

from core import seleccion
from gui import tema
from gui.componentes import BotonAyuda, icono, imagen

# (texto, estrategia de core.seleccion; None = sin comprobar en DCP, deshabilitada)
ESTRATEGIAS = (
    ("Todos menos un archivo en cada grupo", seleccion.TODOS_MENOS_UNO),
    ("Sólo un archivo en cada grupo", seleccion.SOLO_UNO),
    ("Seleccionar todos menos uno en el mismo grupo y carpeta", seleccion.POR_CARPETA),
    ("Todos los conjuntos coincidentes menos uno en cada grupo", None),
)
# reglas 1 a 5: (texto, clave de core.seleccion; None = deshabilitada)
OPCIONES = (
    (("Fechas de modificación más antiguas", "modificacion_antigua"),
     ("Fechas de modificación más recientes", "modificacion_reciente")),
    (("Fechas de creación más antiguas", "creacion_antigua"),
     ("Fechas de creación más recientes", "creacion_reciente")),
    (("Los archivos más pequeños de cada grupo", "pequenos"),
     ("Los archivos más grandes de cada grupo", "grandes")),
    (("Nombre de archivo más largo en cada grupo", "nombre_largo"),
     ("Nombre de archivo más corto en cada grupo", "nombre_corto")),
    (("Nombre de ruta más larga de cada grupo", "ruta_larga"),
     ("Nombre de ruta más corta de cada grupo", "ruta_corta"),
     ("Mayor profundidad de carpeta en cada grupo", None),
     ("Menor profundidad de carpeta en cada grupo", None)),
)
COLUMNAS = ("Nombre de archivo", "Ruta", "Unidad", "Tamaño", "Creado", "Modificado",
            "Tipo de Archivo", "Hash", "Enlaces")
VACIO = (("Menor/vacío", None), ("Mayor/no vacío", None))                    # regla 6
TEXTO = (("Contiene", "contiene"), ("No contiene", "no_contiene"), ("Empieza por", None))
POR_COLUMNA, POR_TEXTO = 5, 6           # tipos de las reglas 6 y 7


def _desplegable(opciones):
    """Con la clave como dato de cada entrada; las que no tienen clave, deshabilitadas."""
    combo = QComboBox()
    for i, (texto, clave) in enumerate(opciones):
        combo.addItem(texto, clave)
        combo.model().item(i).setEnabled(clave is not None)
    return combo


def _cuadrado(texto):
    boton = QPushButton(texto)
    boton.setObjectName("cuadrado")
    return boton


class Regla(QWidget):
    """Una fila de "Marcar preferentemente": casilla, desplegables y botones."""

    def __init__(self, tipo):
        super().__init__()
        self.tipo = tipo
        self.casilla = QCheckBox()
        self.columna = self.texto = self.mas = None
        fila = QHBoxLayout(self)
        fila.setContentsMargins(8, 0, 0, 0)
        fila.setSpacing(4)                  # la regla 7 tiene que caber en el ancho del panel
        fila.addWidget(self.casilla)
        if tipo < POR_COLUMNA:
            self.opcion = _desplegable(OPCIONES[tipo])
        else:
            self.columna = _desplegable([(c, c if i == 0 else None)
                                         for i, c in enumerate(COLUMNAS)])
            fila.addWidget(self.columna)
            self.opcion = _desplegable(VACIO if tipo == POR_COLUMNA else TEXTO)
        fila.addWidget(self.opcion)
        if tipo == POR_TEXTO:
            self.texto = QLineEdit()
            self.texto.setFixedWidth(64)
            fila.addWidget(self.texto)
        fila.addStretch()
        if tipo >= POR_COLUMNA:
            self.mas = _cuadrado("+")
            fila.addWidget(self.mas)
        self.subir, self.bajar = _cuadrado("▲"), _cuadrado("▼")
        fila.addWidget(self.subir)
        fila.addWidget(self.bajar)
        self.casilla.toggled.connect(self._negrita)
        if tipo == POR_COLUMNA:             # sin comprobar en DCP (D-02)
            for w in (self.casilla, self.columna, self.opcion, self.mas):
                w.setEnabled(False)

    def _negrita(self, marcada):
        for combo in (self.columna, self.opcion):
            if combo:
                fuente = combo.font()
                fuente.setBold(marcada)
                combo.setFont(fuente)

    def par(self):
        """(clave, texto) para core.seleccion."""
        return self.opcion.currentData(), self.texto.text() if self.texto else ""


class Asistente(QFrame):
    cambio = Signal()           # las marcas cambiaron: la lista se repinta
    cerrado = Signal()          # se pulso la "✕"

    def __init__(self):
        super().__init__()
        self.resultado = None
        self.ambito = None      # funcion: el resultado sobre el que operar, o None si es entero
        self._foto = None       # marcas de antes de la ultima operacion
        self.avisos = []        # "Dentro de los archivos filtrados" (19a)
        self.setFixedWidth(tema.ASSISTANT_PANEL_WIDTH)

        interior = QWidget()
        self._cuerpo = QVBoxLayout(interior)
        self._cuerpo.setContentsMargins(8, 4, 8, 8)
        self._cuerpo.setSpacing(6)
        self._por_grupo()
        self._cuerpo.addWidget(self._separador())
        self.por_texto = self._seccion("Seleccionar por patrón de texto", abierta=False)
        self._cuerpo.addWidget(self._separador())
        self.por_ubicacion = self._seccion("Seleccionar por ubicación", abierta=False)
        self._cuerpo.addWidget(self._separador())
        self._operaciones()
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
        self.restablecer()

    def fijar(self, resultado):
        """Un analisis nuevo: no hay marcas anteriores que devolver (D-06)."""
        self.resultado = resultado
        self._recordar(None)

    # ---- armado ----

    def _cabecera(self):
        dibujo = QLabel()
        dibujo.setPixmap(imagen("user-search", tema.ICON_BLUE, 28))
        titulo = QLabel("Asistente de Selección")
        titulo.setObjectName("titulo")
        self.ayuda = BotonAyuda()
        self.ayuda.setEnabled(False)            # no se exploro en DCP
        self.cerrar = QPushButton()
        self.cerrar.setObjectName("cuadrado")
        self.cerrar.setIcon(icono("x", tema.TEXT_SECONDARY, 16))
        self.cerrar.clicked.connect(self.cerrado)
        fila = QHBoxLayout()
        fila.setContentsMargins(6, 4, 6, 4)
        fila.setSpacing(6)
        fila.addWidget(dibujo)
        fila.addWidget(titulo)
        fila.addStretch()
        fila.addWidget(self.ayuda)
        fila.addWidget(self.cerrar)
        return fila

    def _aviso(self):
        caja = QWidget()
        fila = QHBoxLayout(caja)
        fila.setContentsMargins(4, 0, 0, 0)
        fila.setSpacing(4)
        dibujo = QLabel()
        dibujo.setPixmap(imagen("funnel", tema.TEXT_SECONDARY, 16))
        texto = QLabel("Dentro de los archivos filtrados")
        texto.setObjectName("filtrado")
        fila.addWidget(dibujo)
        fila.addWidget(texto)
        fila.addStretch()
        caja.hide()
        self.avisos.append(caja)
        self._cuerpo.addWidget(caja)

    def mostrar_filtrado(self, activo):
        for aviso in self.avisos:
            aviso.setVisible(activo)

    def _separador(self):
        linea = QFrame()
        linea.setObjectName("separador")
        linea.setFixedHeight(1)
        return linea

    def _seccion(self, texto, abierta):
        """Titulo con flecha en circulo. Las plegadas no se probaron en DCP (D-08)."""
        boton = QPushButton(texto)
        boton.setObjectName("seccion")
        boton.setIcon(icono("circle-chevron-up" if abierta else "circle-chevron-down",
                            tema.TEXT_PRIMARY, 20))
        boton.setIconSize(QSize(20, 20))
        boton.setEnabled(abierta)
        self._cuerpo.addWidget(boton)
        return boton

    def _por_grupo(self):
        self._seccion("Seleccionar por grupo", abierta=True)
        self.estrategia = _desplegable(ESTRATEGIAS)
        self._cuerpo.addWidget(self.estrategia, 0, Qt.AlignmentFlag.AlignLeft)
        self._aviso()
        rotulo = QLabel("Marcar preferentemente, cuando sea posible (por orden de preferencia):")
        rotulo.setObjectName("negrita")
        self._cuerpo.addWidget(rotulo)

        llave = QFrame()
        llave.setObjectName("reglas")
        self._filas = QVBoxLayout(llave)
        self._filas.setContentsMargins(0, 2, 0, 2)
        self._filas.setSpacing(4)
        self.reglas = []
        self._cuerpo.addWidget(llave)
        self.boton_restablecer = QPushButton("Restablecer")
        self.boton_restablecer.clicked.connect(self.restablecer)
        self._cuerpo.addWidget(self.boton_restablecer, 0, Qt.AlignmentFlag.AlignRight)
        self.dejar_marcas = QCheckBox("Dejar marcas existentes sin cambios")
        self._cuerpo.addWidget(self.dejar_marcas)
        self.seleccionar = QPushButton("Seleccionar por grupo")
        self.seleccionar.setIcon(icono("files", tema.TEXT_SECONDARY, 18))
        self.seleccionar.setMinimumWidth(188)
        self.seleccionar.clicked.connect(self._seleccionar)
        self._cuerpo.addWidget(self.seleccionar, 0, Qt.AlignmentFlag.AlignLeft)

    def _operaciones(self):
        self.deshacer = QPushButton("Deshacer la última operación de selección")
        self.deshacer.setIcon(icono("undo-2", tema.BRAND_DANGER, 18))
        self.deshacer.clicked.connect(self._deshacer)
        self.deshacer.hide()
        self._cuerpo.addWidget(self.deshacer, 0, Qt.AlignmentFlag.AlignHCenter)
        self.desmarcar = QPushButton("Desmarcar todo")
        self.desmarcar.setIcon(icono("eraser", tema.TEXT_SECONDARY, 18))
        self.desmarcar.clicked.connect(lambda: self.operar(seleccion.desmarcar_todo))
        self.invertir = QPushButton("Invertir marcas de selección")
        self.invertir.setIcon(icono("refresh-cw", tema.TEXT_SECONDARY, 18))
        self.invertir.clicked.connect(lambda: self.operar(seleccion.invertir))
        self._aviso()
        fila = QHBoxLayout()
        fila.setSpacing(8)
        fila.addWidget(self.desmarcar)
        fila.addWidget(self.invertir)
        fila.addStretch()
        self._cuerpo.addLayout(fila)

    # ---- reglas ----

    def _anadir(self, tipo, posicion=None):
        regla = Regla(tipo)
        posicion = len(self.reglas) if posicion is None else posicion
        self.reglas.insert(posicion, regla)
        self._filas.insertWidget(posicion, regla)
        regla.subir.clicked.connect(lambda: self._mover(regla, -1))
        regla.bajar.clicked.connect(lambda: self._mover(regla, 1))
        if tipo == POR_TEXTO:
            regla.mas.clicked.connect(lambda: self._copiar(regla))
        return regla

    def _mover(self, regla, paso):
        desde = self.reglas.index(regla)
        hasta = desde + paso
        if 0 <= hasta < len(self.reglas):
            self.reglas.insert(hasta, self.reglas.pop(desde))
            self._filas.insertWidget(hasta, regla)

    def _copiar(self, regla):
        """El "+": debajo, misma comparacion, casilla marcada y texto vacio (15y)."""
        copia = self._anadir(POR_TEXTO, self.reglas.index(regla) + 1)
        copia.opcion.setCurrentIndex(regla.opcion.currentIndex())
        copia.casilla.setChecked(True)

    def restablecer(self):
        for regla in self.reglas:
            self._filas.removeWidget(regla)
            regla.deleteLater()
        self.reglas = []
        for tipo in range(7):
            self._anadir(tipo)

    # ---- operaciones ----

    def operar(self, operacion):
        """Guarda las marcas de antes (todas), opera y avisa a la lista; tambien lo usa el
        menu de fila (REQ-009). Con filtro opera solo sobre lo que esta a la vista."""
        if self.resultado is None:
            return
        foto = seleccion.marcas(self.resultado)
        objetivo = self.ambito() if self.ambito else None
        operacion(self.resultado if objetivo is None else objetivo)
        self._recordar(foto)
        self.cambio.emit()

    def _seleccionar(self):
        reglas = [r.par() for r in self.reglas if r.casilla.isChecked()]
        estrategia, dejar = self.estrategia.currentData(), self.dejar_marcas.isChecked()
        self.operar(lambda r: seleccion.por_grupo(r, estrategia, reglas, dejar))

    def _deshacer(self):
        seleccion.restaurar(self.resultado, self._foto)
        self._recordar(None)
        self.cambio.emit()

    def _recordar(self, foto):
        self._foto = foto
        self.deshacer.setVisible(foto is not None)
