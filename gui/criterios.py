"""Pagina Criterios de analisis (REQ-004, REQ-020): Modo Regular, metodo, Mas opciones de
busqueda y Filtros de busqueda.

Lo que llega con REQ posteriores se muestra deshabilitado (plan DC-10): Contenido Similar,
los otros modos y "Cualquier dimension". Que significa cada casilla lo decide
core.criterios; aqui solo se recoge, se guarda (clave "criterios") y se habilita lo que
depende de otra casilla.
"""

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QDateEdit, QFrame,
                               QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QRadioButton, QSizePolicy, QSpinBox, QVBoxLayout, QWidget)

from core import ajustes, criterios, hashes
from gui import tema
from gui.componentes import Cabecera, Subpestana, icono, imagen

MODOS = (("Modo Regular", "fingerprint"), ("Modo de imagen", "camera"),
         ("Modo de audio", "music"), ("Modo de vídeo", "film"))
SOLO_FECHA = "Coincidir sólo fecha (día, mes, año)"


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


def _fila(nombre_icono, contenido):
    """Icono a la izquierda y su contenido; la linea gris la pone el panel (02)."""
    fila = QWidget()
    caja = QHBoxLayout(fila)
    caja.setContentsMargins(4, 6, 4, 6)
    caja.setSpacing(8)
    dibujo = QLabel()
    dibujo.setPixmap(imagen(nombre_icono, tema.TEXT_SECONDARY, 26))
    dibujo.setAlignment(Qt.AlignmentFlag.AlignTop)
    caja.addWidget(dibujo, 0, Qt.AlignmentFlag.AlignVCenter)
    caja.addLayout(contenido, 1)
    return fila


def _horizontal(*widgets):
    caja = QHBoxLayout()
    caja.setSpacing(12)
    for w in widgets:
        caja.addWidget(w)
    caja.addStretch()
    return caja


def _vertical(*partes):
    caja = QVBoxLayout()
    caja.setSpacing(4)
    for p in partes:
        if isinstance(p, QWidget):
            caja.addWidget(p)
        else:
            caja.addLayout(p)
    return caja


def _detalle(*widgets):
    """Los campos que aparecen al desmarcar "Todas/cualquier" (D-01)."""
    caja = QWidget()
    fila = QHBoxLayout(caja)
    fila.setContentsMargins(22, 0, 0, 0)
    fila.setSpacing(6)
    for w in widgets:
        fila.addWidget(QLabel(w) if isinstance(w, str) else w)
    fila.addStretch()
    return caja


def _numero(minimo, maximo):
    caja = QSpinBox()
    caja.setRange(minimo, maximo)
    return caja


def _fecha():
    caja = QDateEdit()
    caja.setCalendarPopup(True)
    caja.setDisplayFormat("yyyy-MM-dd")
    return caja


class Criterios(QWidget):
    def __init__(self, carpeta_ajustes=None):
        super().__init__()
        self._carpeta = carpeta_ajustes
        self._cargando = True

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

        arriba = QHBoxLayout()
        arriba.setSpacing(0)
        arriba.addLayout(lado)
        arriba.addWidget(self._modo_regular(), 1)
        abajo = QHBoxLayout()
        abajo.setSpacing(10)
        abajo.addWidget(self._mas_opciones(), 1)
        abajo.addWidget(self._filtros(), 1)
        pagina = QVBoxLayout(self)
        pagina.setContentsMargins(14, 11, 10, 10)
        pagina.setSpacing(10)
        pagina.addLayout(arriba)
        pagina.addLayout(abajo)
        pagina.addStretch()

        self._casillas = {nombre: w for nombre, w in vars(self).items()
                          if nombre in {f for f in criterios.Criterios.__dataclass_fields__}}
        self._fijar(criterios.desde_ajustes(ajustes.leer(self._carpeta).get("criterios")))
        for w in self._casillas.values():
            for senal in ("toggled", "valueChanged", "textChanged", "currentTextChanged",
                          "dateChanged"):
                if hasattr(w, senal):
                    getattr(w, senal).connect(self._al_cambiar)
                    break
        self._grupo_carpetas.buttonToggled.connect(self._al_cambiar)
        self.ignorar.radio.toggled.connect(self._al_cambiar)
        self._cargando = False
        self._habilitar()

    # ---- armado ----

    def _modo_regular(self):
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
        self.similar.setEnabled(False)          # REQ-024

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
        return panel

    def _panel(self, titulo, nombre_icono, filas):
        panel = QWidget()
        caja = QVBoxLayout(panel)
        caja.setContentsMargins(0, 0, 0, 0)
        caja.setSpacing(4)
        caja.addWidget(Cabecera(titulo, nombre_icono, ayuda=True))
        cuerpo = QVBoxLayout()
        cuerpo.setContentsMargins(12, 4, 12, 0)
        cuerpo.setSpacing(0)
        for f in filas:
            cuerpo.addWidget(f)
            linea = QFrame()
            linea.setObjectName("lineaCriterio")
            linea.setFixedHeight(1)
            cuerpo.addWidget(linea)
        caja.addLayout(cuerpo)
        caja.addStretch()
        return panel

    def _mas_opciones(self):
        """CAMBIO-01: todas desmarcadas salvo "Ignorar la parte - Copy" (02)."""
        self.mismo_nombre = QCheckBox("Mismo nombre de archivo")
        self.misma_extension = QCheckBox("Misma extensión")
        self.nombre_similar = QCheckBox("Similar nombre de archivo")
        self.ignorar_copia = QCheckBox('Ignorar la parte "- Copy" del nombre de archivo')
        self.misma_creacion = QCheckBox("Misma Fecha de Creación")
        self.solo_dia_creacion = QCheckBox(SOLO_FECHA)
        self.misma_modificacion = QCheckBox("Misma fecha de modificación")
        self.solo_dia_modificacion = QCheckBox(SOLO_FECHA)
        self.misma_unidad = QCheckBox("misma unidad")
        self.mismas_carpetas = QCheckBox(
            "Mismo nombre de carpeta/s, consecutivas con profundidad de")
        self.modo_todas = QRadioButton("Mismo nombre de todas las carpetas")
        self.modo_arriba = QRadioButton("Coincidir profundidad desde arriba")
        self.modo_raiz = QRadioButton("Coincidir desde la raíz de búsqueda")
        self._grupo_carpetas = QButtonGroup(self)
        for boton in (self.modo_todas, self.modo_arriba, self.modo_raiz):
            self._grupo_carpetas.addButton(boton)
        self.profundidad = _numero(1, 99)
        self.ignorar_misma_carpeta = QCheckBox("Ignorar grupos duplicados dentro de la misma "
                                               "carpeta")
        self.mayusculas = QCheckBox("Distinguir mayúsculas y minúsculas")
        self.tolerancia = _numero(0, 99)

        fechas = QGridLayout()
        fechas.setHorizontalSpacing(12)
        fechas.setVerticalSpacing(4)
        fechas.addWidget(self.misma_creacion, 0, 0)
        fechas.addWidget(self.solo_dia_creacion, 0, 1)
        fechas.addWidget(self.misma_modificacion, 1, 0)
        fechas.addWidget(self.solo_dia_modificacion, 1, 1)
        fechas.setColumnStretch(2, 1)
        modos = _vertical(self.modo_todas, _horizontal(self.modo_arriba, self.profundidad),
                          self.modo_raiz)
        carpetas = QHBoxLayout()
        carpetas.setSpacing(12)
        carpetas.addWidget(self.mismas_carpetas, 0, Qt.AlignmentFlag.AlignVCenter)
        carpetas.addLayout(modos)
        carpetas.addStretch()
        texto = QHBoxLayout()
        texto.setSpacing(12)
        texto.addWidget(QLabel("Opciones de coincidencia de texto"))
        texto.addLayout(_vertical(self.mayusculas,
                                  _horizontal(self.tolerancia,
                                              QLabel("Texto similar - Tolerancia"))))
        texto.addStretch()
        return self._panel("Más opciones de búsqueda", "files", (
            _fila("file-pen", _horizontal(self.mismo_nombre, self.misma_extension,
                                          self.nombre_similar, self.ignorar_copia)),
            _fila("calendar", fechas),
            _fila("hard-drive", _horizontal(self.misma_unidad)),
            _fila("folder-search", _vertical(carpetas, self.ignorar_misma_carpeta)),
            _fila("settings", texto)))

    def _filtros(self):
        """CAMBIO-02: deciden que archivos entran al analisis (D-01, D-03)."""
        self.todas_las_extensiones = QCheckBox("Todas las extensiones de archivo")
        self.incluir, self.excluir = QLineEdit(), QLineEdit()
        for campo in (self.incluir, self.excluir):
            campo.setPlaceholderText("jpg;png")
        self.detalle_extensiones = _detalle("Incluir", self.incluir, "Excluir", self.excluir)
        self.cualquier_tamano = QCheckBox("cualquier tamaño")
        self.minimo, self.maximo = QLineEdit(), QLineEdit()
        self.unidad_minimo, self.unidad_maximo = QComboBox(), QComboBox()
        for campo, unidad in ((self.minimo, self.unidad_minimo),
                              (self.maximo, self.unidad_maximo)):
            campo.setFixedWidth(70)
            unidad.addItems(criterios.UNIDADES)
        self.detalle_tamano = _detalle("Mínimo", self.minimo, self.unidad_minimo,
                                       "Máximo", self.maximo, self.unidad_maximo)
        self.excluir_cero = QCheckBox("Excluir Archivos de Tamaño Cero, de la Lista de "
                                      "Duplicados")
        self.cualquier_fecha = QCheckBox("Cualquier fecha")
        self.desde, self.hasta = _fecha(), _fecha()
        self.detalle_fecha = _detalle("Desde", self.desde, "Hasta", self.hasta,
                                      "(fecha de modificación)")
        self.cualquier_dimension = QCheckBox("Cualquier dimensión")
        self.cualquier_dimension.setChecked(True)
        self.cualquier_dimension.setEnabled(False)      # solo imagen y video (REQ-021, 023)
        self.contar_enlaces = QCheckBox("Contar Enlaces por archivos")
        self.excluir_enlazados = QCheckBox("Excluir Archivos enlazados de la lista de "
                                           "Duplicados")
        return self._panel("Filtros de búsqueda", "funnel", (
            _fila("file-search", _vertical(self.todas_las_extensiones,
                                           self.detalle_extensiones)),
            _fila("file-x", _vertical(self.cualquier_tamano, self.detalle_tamano,
                                      self.excluir_cero)),
            _fila("calendar", _vertical(self.cualquier_fecha, self.detalle_fecha)),
            _fila("image", _vertical(self.cualquier_dimension)),
            _fila("link", _vertical(self.contar_enlaces, self.excluir_enlazados))))

    # ---- criterios ----

    def criterios(self):
        """Lo elegido, como core.criterios.Criterios."""
        valores = {}
        for nombre, w in self._casillas.items():
            if isinstance(w, QCheckBox):
                valores[nombre] = w.isChecked()
            elif isinstance(w, QSpinBox):
                valores[nombre] = w.value()
            elif isinstance(w, QLineEdit):
                valores[nombre] = w.text().strip()
            elif isinstance(w, QComboBox):
                valores[nombre] = w.currentText()
            elif isinstance(w, QDateEdit):      # con "Cualquier fecha", sin limite
                valores[nombre] = ("" if self.cualquier_fecha.isChecked()
                                   else w.date().toString("yyyy-MM-dd"))
        modo = self._grupo_carpetas.checkedButton()
        valores["modo_carpetas"] = (criterios.DESDE_ARRIBA if modo is self.modo_arriba
                                    else criterios.DESDE_RAIZ if modo is self.modo_raiz
                                    else criterios.TODAS)
        valores["ignorar_contenido"] = self.ignorar.radio.isChecked()
        return criterios.Criterios(**valores)

    def _fijar(self, c):
        for nombre, w in self._casillas.items():
            valor = getattr(c, nombre)
            if isinstance(w, QCheckBox):
                w.setChecked(valor)
            elif isinstance(w, QSpinBox):
                w.setValue(valor)
            elif isinstance(w, QLineEdit):
                w.setText(valor)
            elif isinstance(w, QComboBox):
                w.setCurrentText(valor)
            elif isinstance(w, QDateEdit):
                hoy = QDate.currentDate()
                defecto = hoy if nombre == "hasta" else QDate(hoy.year(), 1, 1)
                fecha = QDate.fromString(valor, "yyyy-MM-dd")
                w.setDate(fecha if fecha.isValid() else defecto)
        {criterios.DESDE_ARRIBA: self.modo_arriba,
         criterios.DESDE_RAIZ: self.modo_raiz}.get(c.modo_carpetas, self.modo_todas)\
            .setChecked(True)
        (self.ignorar if c.ignorar_contenido else self.exacto).radio.setChecked(True)

    def _habilitar(self):
        """Lo que depende de otra casilla (02) y los campos de detalle (D-01)."""
        nombre = self.mismo_nombre.isChecked() or self.nombre_similar.isChecked()
        self.ignorar_copia.setEnabled(nombre)
        self.solo_dia_creacion.setEnabled(self.misma_creacion.isChecked())
        self.solo_dia_modificacion.setEnabled(self.misma_modificacion.isChecked())
        carpetas = self.mismas_carpetas.isChecked()
        for boton in (self.modo_todas, self.modo_arriba, self.modo_raiz):
            boton.setEnabled(carpetas)
        self.profundidad.setEnabled(carpetas and self.modo_arriba.isChecked())
        self.excluir_enlazados.setEnabled(self.contar_enlaces.isChecked())
        self.detalle_extensiones.setVisible(not self.todas_las_extensiones.isChecked())
        self.detalle_tamano.setVisible(not self.cualquier_tamano.isChecked())
        self.detalle_fecha.setVisible(not self.cualquier_fecha.isChecked())

    def _al_cambiar(self, *_):
        if self._cargando:
            return
        self._habilitar()
        datos = ajustes.leer(self._carpeta)
        datos["criterios"] = self.criterios().guardable()
        ajustes.guardar(datos, self._carpeta)

    def _guardar_metodo(self, metodo):
        datos = ajustes.leer(self._carpeta)
        datos["metodo"] = metodo
        ajustes.guardar(datos, self._carpeta)
