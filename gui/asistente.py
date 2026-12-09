"""Panel Asistente de Seleccion (REQ-008 y REQ-013): recoge opciones y llama a core.seleccion.

Que archivo se marca lo decide core/; aqui solo se arma el panel. Con un filtro activo
(REQ-010) opera sobre lo que le da `ambito`: las filas a la vista. Las reglas, su orden y
"Dejar marcas existentes sin cambios" se recuerdan en ajustes.json, clave "asistente".
"""

import ntpath

from PySide6.QtCore import QDir, QSize, Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QFrame, QGridLayout,
                               QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea,
                               QVBoxLayout, QWidget)

from core import ajustes, seleccion
from gui import tema
from gui.componentes import BotonAyuda, icono, imagen

# (texto, estrategia de core.seleccion)
ESTRATEGIAS = (
    ("Todos menos un archivo en cada grupo", seleccion.TODOS_MENOS_UNO),
    ("Sólo un archivo en cada grupo", seleccion.SOLO_UNO),
    ("Seleccionar todos menos uno en el mismo grupo y carpeta", seleccion.POR_CARPETA),
    ("Todos los conjuntos coincidentes menos uno en cada grupo", seleccion.POR_CONJUNTOS),
)
# reglas 1 a 5: (texto, clave de core.seleccion)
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
     ("Mayor profundidad de carpeta en cada grupo", "profundidad_mayor"),
     ("Menor profundidad de carpeta en cada grupo", "profundidad_menor")),
)
# columnas de las reglas 6 y 7 y del patron; "Enlaces", habilitada solo si el analisis
# conto los enlaces (REQ-020 D-03)
COLUMNAS = (("Nombre de archivo", seleccion.NOMBRE), ("Ruta", seleccion.RUTA),
            ("Unidad", seleccion.UNIDAD), ("Tamaño", seleccion.TAMANO),
            ("Creado", seleccion.CREADO), ("Modificado", seleccion.MODIFICADO),
            ("Tipo de Archivo", seleccion.TIPO_DE_ARCHIVO), ("Hash", seleccion.HASH),
            ("Enlaces", seleccion.ENLACES))
VACIO = (("Menor/vacío", "menor"), ("Mayor/no vacío", "mayor"))               # regla 6
TEXTO = (("Contiene", "contiene"), ("No contiene", "no_contiene"), ("Empieza por", "empieza"))
POR_COLUMNA, POR_TEXTO = 5, 6           # tipos de las reglas 6 y 7


def _desplegable(opciones):
    """Con la clave como dato de cada entrada; las que no tienen clave, deshabilitadas."""
    combo = QComboBox()
    for i, (texto, clave) in enumerate(opciones):
        combo.addItem(texto, clave)
        combo.model().item(i).setEnabled(clave is not None)
    return combo


def habilitar_enlaces(combo, con):
    """La entrada "Enlaces" de un desplegable de columnas; si se deshabilita estando
    elegida, vuelve a la primera."""
    i = combo.findData(seleccion.ENLACES)
    if i >= 0:
        combo.model().item(i).setEnabled(con)
        if not con and combo.currentIndex() == i:
            combo.setCurrentIndex(0)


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
            self.columna = _desplegable(COLUMNAS)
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

    def _negrita(self, marcada):
        for combo in (self.columna, self.opcion):
            if combo:
                fuente = combo.font()
                fuente.setBold(marcada)
                combo.setFont(fuente)

    def par(self):
        """(clave, texto, columna) para core.seleccion."""
        return (self.opcion.currentData(), self.texto.text() if self.texto else "",
                self.columna.currentData() if self.columna else seleccion.NOMBRE)

    def estado(self):
        """Lo que se recuerda en ajustes.json (CAMBIO-04)."""
        clave, texto, columna = self.par()
        return {"tipo": self.tipo, "marcada": self.casilla.isChecked(), "opcion": clave,
                "columna": columna if self.columna else None, "texto": texto}

    def fijar(self, estado):
        """Lo contrario de estado(); lo que no se entiende se deja como esta."""
        for combo, clave in ((self.opcion, estado.get("opcion")),
                             (self.columna, estado.get("columna"))):
            i = combo.findData(clave) if combo and isinstance(clave, str) else -1
            if i >= 0:
                combo.setCurrentIndex(i)
        if self.texto and isinstance(estado.get("texto"), str):
            self.texto.setText(estado["texto"])
        self.casilla.setChecked(estado.get("marcada") is True)


class Asistente(QFrame):
    cambio = Signal()           # las marcas cambiaron: la lista se repinta
    cerrado = Signal()          # se pulso la "✕"

    def __init__(self, carpeta_ajustes=None):
        super().__init__()
        self._carpeta = carpeta_ajustes
        self.resultado = None
        self.ambito = None      # funcion: el resultado sobre el que operar, o None si es entero
        self.texto_de = seleccion.texto_de      # (archivo, columna) -> lo que dice la lista
        self.fila = None        # funcion: el archivo de la fila pulsada, o None
        self._foto = None       # marcas de antes de la ultima operacion
        self.avisos = []        # "Dentro de los archivos filtrados" (19a)
        self.setFixedWidth(tema.ASSISTANT_PANEL_WIDTH)

        interior = QWidget()
        self._cuerpo = QVBoxLayout(interior)
        self._cuerpo.setContentsMargins(8, 4, 8, 8)
        self._cuerpo.setSpacing(6)
        self._por_grupo()
        self._cuerpo.addWidget(self._separador())
        self._por_texto()
        self._cuerpo.addWidget(self._separador())
        self._por_ubicacion()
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
        self._cargar()

    def fijar(self, resultado):
        """Un analisis nuevo: no hay marcas anteriores que devolver (D-06)."""
        self.resultado = resultado
        self._recordar(None)
        self._enlaces()

    def _enlaces(self):
        con = bool(self.resultado and self.resultado.con_enlaces)
        for combo in [r.columna for r in self.reglas if r.columna] + [self.columna_patron]:
            habilitar_enlaces(combo, con)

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

    def _aviso(self, capa):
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
        capa.addWidget(caja)

    def mostrar_filtrado(self, activo):
        for aviso in self.avisos:
            aviso.setVisible(activo)

    def _separador(self):
        linea = QFrame()
        linea.setObjectName("separador")
        linea.setFixedHeight(1)
        return linea

    def _seccion(self, texto, abierta):
        """Titulo con flecha en circulo que pliega y despliega lo de debajo (15a). Devuelve
        el boton y la capa donde va el contenido."""
        boton = QPushButton(texto)
        boton.setObjectName("seccion")
        boton.setIconSize(QSize(20, 20))
        contenido = QWidget()
        capa = QVBoxLayout(contenido)
        capa.setContentsMargins(0, 0, 0, 0)
        capa.setSpacing(6)
        boton.contenido = contenido

        def mostrar(visible):
            contenido.setVisible(visible)
            boton.setIcon(icono("circle-chevron-up" if visible else "circle-chevron-down",
                                tema.TEXT_PRIMARY, 20))

        boton.clicked.connect(lambda: mostrar(contenido.isHidden()))
        mostrar(abierta)
        self._cuerpo.addWidget(boton)
        self._cuerpo.addWidget(contenido)
        return boton, capa

    def _llave(self, capa):
        """La raya azul a la izquierda que agrupa controles (15a)."""
        llave = QFrame()
        llave.setObjectName("reglas")
        dentro = QVBoxLayout(llave)
        dentro.setContentsMargins(8, 2, 0, 2)
        dentro.setSpacing(4)
        capa.addWidget(llave)
        return dentro

    def _por_grupo(self):
        self.por_grupo, capa = self._seccion("Seleccionar por grupo", abierta=True)
        self.estrategia = _desplegable(ESTRATEGIAS)
        capa.addWidget(self.estrategia, 0, Qt.AlignmentFlag.AlignLeft)
        self._aviso(capa)
        rotulo = QLabel("Marcar preferentemente, cuando sea posible (por orden de preferencia):")
        rotulo.setObjectName("negrita")
        capa.addWidget(rotulo)

        llave = QFrame()
        llave.setObjectName("reglas")
        self._filas = QVBoxLayout(llave)
        self._filas.setContentsMargins(0, 2, 0, 2)
        self._filas.setSpacing(4)
        self.reglas = []
        capa.addWidget(llave)
        self.boton_restablecer = QPushButton("Restablecer")
        self.boton_restablecer.clicked.connect(lambda: (self.restablecer(), self._guardar()))
        capa.addWidget(self.boton_restablecer, 0, Qt.AlignmentFlag.AlignRight)
        self.dejar_marcas = QCheckBox("Dejar marcas existentes sin cambios")
        self.dejar_marcas.toggled.connect(self._guardar)
        capa.addWidget(self.dejar_marcas)
        self.seleccionar = QPushButton("Seleccionar por grupo")
        self.seleccionar.setIcon(icono("files", tema.TEXT_SECONDARY, 18))
        self.seleccionar.setMinimumWidth(188)
        self.seleccionar.clicked.connect(self._seleccionar)
        capa.addWidget(self.seleccionar, 0, Qt.AlignmentFlag.AlignLeft)

    def _por_texto(self):
        """"Seleccionar por patron de texto" (CAMBIO-02)."""
        self.por_texto, capa = self._seccion("Seleccionar por patrón de texto", abierta=False)
        dentro = self._llave(capa)
        rejilla = QGridLayout()
        rejilla.setSpacing(6)
        self.columna_patron = _desplegable(COLUMNAS)
        habilitar_enlaces(self.columna_patron, False)       # hasta un analisis que los cuente
        self.patron = QLineEdit()
        derecha = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        rejilla.addWidget(QLabel("Nombre de columna"), 0, 0, derecha)
        rejilla.addWidget(self.columna_patron, 0, 1, Qt.AlignmentFlag.AlignLeft)
        rejilla.addWidget(QLabel("Texto"), 1, 0, derecha)
        rejilla.addWidget(self.patron, 1, 1)
        dentro.addLayout(rejilla)
        self.completa = QCheckBox("Comparar columna completa")
        self.mayusculas = QCheckBox("Distinguir mayúsculas y minúsculas")
        self.regular = QCheckBox("Usar expresiones regulares")
        self.regular.toggled.connect(lambda si: self.completa.setEnabled(not si))
        for casilla in (self.completa, self.mayusculas, self.regular):
            dentro.addWidget(casilla)
        self.dejar_patron = QCheckBox("Dejar marcas existentes sin cambios")
        capa.addWidget(self.dejar_patron)
        self.marcar_patron = QPushButton("Marcar")
        self.marcar_patron.setIcon(icono("file-check", tema.TEXT_SECONDARY, 18))
        self.marcar_patron.clicked.connect(lambda: self._por_patron(True))
        self.desmarcar_patron = QPushButton("Desmarcar")
        self.desmarcar_patron.setIcon(icono("file-minus", tema.TEXT_SECONDARY, 18))
        self.desmarcar_patron.clicked.connect(lambda: self._por_patron(False))
        fila = QHBoxLayout()
        fila.setSpacing(8)
        fila.addWidget(self.marcar_patron)
        fila.addWidget(self.desmarcar_patron)
        fila.addStretch()
        capa.addLayout(fila)

    def _por_ubicacion(self):
        """"Seleccionar por ubicacion" (CAMBIO-03)."""
        self.por_ubicacion, capa = self._seccion("Seleccionar por ubicación", abierta=False)
        capa.addWidget(QLabel("Rutas de búsqueda"))
        self.carpeta = QLineEdit()
        self.elegir_carpeta = QPushButton()
        self.elegir_carpeta.setIcon(icono("folder", tema.TEXT_SECONDARY, 18))
        self.elegir_carpeta.setToolTip("Elegir carpeta")
        self.elegir_carpeta.clicked.connect(self._elegir_carpeta)
        self.carpeta_de_fila = QPushButton()
        self.carpeta_de_fila.setIcon(icono("clipboard-copy", tema.TEXT_SECONDARY, 18))
        self.carpeta_de_fila.setToolTip("Carpeta de la fila seleccionada")
        self.carpeta_de_fila.clicked.connect(self._copiar_carpeta)
        fila = QHBoxLayout()
        fila.setSpacing(6)
        fila.addWidget(self.carpeta, 1)
        fila.addWidget(self.elegir_carpeta)
        fila.addWidget(self.carpeta_de_fila)
        capa.addLayout(fila)
        self.subcarpetas = QCheckBox("Incluir subcarpetas de esta ruta")
        self.subcarpetas.setChecked(True)
        capa.addWidget(self.subcarpetas)
        self.conservar_dentro, self.marca_afuera = self._bloque(
            capa, "Marcar todos los archivos fuera de esta carpeta que tienen un duplicado "
                  "dentro de esta carpeta",
            "Conservar además (desmarcar) los archivos de esta carpeta", "Marca afuera", True)
        self.conservar_fuera, self.marcar_dentro = self._bloque(
            capa, "Marcar los archivos de esta carpeta que tiene duplicados en otro lugar.",
            "Conservar además (desmarcar) los archivos en otro lugar", "Marcar", False)

    def _bloque(self, capa, titulo, conservar, texto, afuera):
        dentro = self._llave(capa)
        rotulo = QLabel(titulo)
        rotulo.setObjectName("negrita")
        rotulo.setWordWrap(True)
        dentro.addWidget(rotulo)
        casilla = QCheckBox(conservar)
        casilla.setChecked(True)
        dentro.addWidget(casilla)
        boton = QPushButton(texto)
        boton.setMinimumWidth(120)
        boton.clicked.connect(lambda: self._por_ubicacion_con(afuera, casilla.isChecked()))
        dentro.addWidget(boton, 0, Qt.AlignmentFlag.AlignLeft)
        return casilla, boton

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
        self._aviso(self._cuerpo)
        fila = QHBoxLayout()
        fila.setSpacing(8)
        fila.addWidget(self.desmarcar)
        fila.addWidget(self.invertir)
        fila.addStretch()
        self._cuerpo.addLayout(fila)

    # ---- reglas ----

    def _anadir(self, tipo, posicion=None):
        regla = Regla(tipo)
        if regla.columna:
            habilitar_enlaces(regla.columna, bool(self.resultado and self.resultado.con_enlaces))
        posicion = len(self.reglas) if posicion is None else posicion
        self.reglas.insert(posicion, regla)
        self._filas.insertWidget(posicion, regla)
        regla.subir.clicked.connect(lambda: self._mover(regla, -1))
        regla.bajar.clicked.connect(lambda: self._mover(regla, 1))
        if regla.mas:
            regla.mas.clicked.connect(lambda: self._copiar(regla))
        return regla

    def _mover(self, regla, paso):
        desde = self.reglas.index(regla)
        hasta = desde + paso
        if 0 <= hasta < len(self.reglas):
            self.reglas.insert(hasta, self.reglas.pop(desde))
            self._filas.insertWidget(hasta, regla)

    def _copiar(self, regla):
        """El "+": debajo, misma columna y comparacion, casilla marcada y texto vacio (15y)."""
        copia = self._anadir(regla.tipo, self.reglas.index(regla) + 1)
        copia.columna.setCurrentIndex(regla.columna.currentIndex())
        copia.opcion.setCurrentIndex(regla.opcion.currentIndex())
        copia.casilla.setChecked(True)

    def _quitar_reglas(self):
        for regla in self.reglas:
            self._filas.removeWidget(regla)
            regla.deleteLater()
        self.reglas = []

    def restablecer(self):
        """Las siete reglas de DCP; "Dejar marcas existentes sin cambios" no se toca."""
        self._quitar_reglas()
        for tipo in range(7):
            self._anadir(tipo)

    def _guardar(self):
        datos = ajustes.leer(self._carpeta)
        datos["asistente"] = {"reglas": [r.estado() for r in self.reglas],
                              "dejar_marcas": self.dejar_marcas.isChecked()}
        ajustes.guardar(datos, self._carpeta)

    def _cargar(self):
        """Las reglas recordadas; sin la clave, o mal formada, las de DCP."""
        guardado = ajustes.leer(self._carpeta).get("asistente")
        if not isinstance(guardado, dict):
            return
        reglas = guardado.get("reglas")
        reglas = [e for e in reglas if isinstance(e, dict) and type(e.get("tipo")) is int
                  and 0 <= e["tipo"] < 7] if isinstance(reglas, list) else []
        if reglas:
            self._quitar_reglas()
            for estado in reglas:
                self._anadir(estado["tipo"]).fijar(estado)
        self.dejar_marcas.blockSignals(True)
        self.dejar_marcas.setChecked(guardado.get("dejar_marcas") is True)
        self.dejar_marcas.blockSignals(False)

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
        self._guardar()
        self.operar(lambda r: seleccion.por_grupo(r, estrategia, reglas, dejar, self.texto_de))

    def _por_patron(self, valor):
        columna, patron = self.columna_patron.currentData(), self.patron.text()
        opciones = dict(mayusculas=self.mayusculas.isChecked(),
                        completa=self.completa.isChecked() and not self.regular.isChecked(),
                        regular=self.regular.isChecked(), valor=valor,
                        dejar_marcas=self.dejar_patron.isChecked())
        self.operar(lambda r: seleccion.por_patron(r, lambda a: self.texto_de(a, columna),
                                                   patron, **opciones))

    def _por_ubicacion_con(self, afuera, conservar):
        carpeta, subcarpetas = self.carpeta.text().strip(), self.subcarpetas.isChecked()
        self.operar(lambda r: seleccion.por_ubicacion(r, carpeta, subcarpetas, afuera,
                                                      conservar))

    def _elegir_carpeta(self):
        """El dialogo de Windows; la carpeta elegida va al campo (D-04)."""
        carpeta = QFileDialog.getExistingDirectory(self, "Rutas de búsqueda", self.carpeta.text())
        if carpeta:
            self.carpeta.setText(QDir.toNativeSeparators(carpeta))

    def _copiar_carpeta(self):
        archivo = self.fila() if self.fila else None
        if archivo is not None:
            self.carpeta.setText(ntpath.dirname(archivo.ruta))

    def _deshacer(self):
        seleccion.restaurar(self.resultado, self._foto)
        self._recordar(None)
        self.cambio.emit()

    def _recordar(self, foto):
        self._foto = foto
        self.deshacer.setVisible(foto is not None)
