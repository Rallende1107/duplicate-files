"""Pagina Eliminar archivo: subpestanas "Eliminar archivos" (REQ-014), "Mover/Copiar
archivos" (REQ-015), "Renombrar archivos" (REQ-016) y "Vincular archivos" (REQ-017), y el
registro.

Que se elimina, mueve, copia, renombra o vincula y como lo decide core.acciones; aqui se
recogen las casillas, se pide confirmacion, se lanza el hilo y se pinta el registro.
"Exportar" (REQ-018) escribe la lista a CSV y un archivo por lotes. La ayuda y el archivo de
eventos van deshabilitados hasta REQ-030. El CSV de carpetas, REQ-019.
"""

import ntpath
import subprocess
from collections import defaultdict

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFileDialog, QFrame,
                               QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPlainTextEdit,
                               QPushButton, QStackedWidget, QVBoxLayout, QWidget)

from core import acciones, ajustes, analisis, exportar, formato, rutas
from gui import tema
from gui.componentes import Cabecera, icono, imagen
from gui.carpetas import grupos_de_carpetas
from gui.duplicados import SIN_MARCAS, _propiedades, mensaje_de_marcas

# texto de cada casilla, en el orden de 10
CASILLAS = (("papelera", "Enviar a la papelera de reciclaje cuando sea posible"),
            ("shell", "A través del shell de Windows"),
            ("saltar", "Saltar archivos problemáticos"),
            ("carpetas_vacias", "Eliminar carpetas vacías"),
            ("proteccion", "Protección"))
SUBPESTANAS = (("Eliminar archivos", "trash"), ("Mover/Copiar archivos", "files"),
               ("Renombrar archivos", "file-pen"), ("Vincular archivos", "link"),
               ("Exportar", "file-check"))
PAPELERA = "::{645FF040-5081-101B-9F08-00AA002F954E}"      # la Papelera de reciclaje
# "Mover/Copiar archivos" (10b)
CASILLAS_TRASLADO = (("sobrescribir", "Sobrescribir archivos existentes"),
                     ("shell", "A través del shell de Windows"),
                     ("saltar", "Saltar archivos problemáticos"),
                     ("carpetas_vacias", "Eliminar carpetas vacías"),
                     ("proteccion", "Protección"))
SUBCARPETAS = ((acciones.PLANO,
                "No crear subcarpetas: mover o copiar todos los archivos a la misma carpeta"),
               (acciones.ESTRUCTURA,       # supuesto (REQ-015 D-01)
                "Recrear la estructura de carpetas desde la ruta de búsqueda"))
# "Vincular archivos" (10d)
TEXTO_VINCULAR = ("Este proceso eliminará los archivos marcados y los sustituirá por un archivo "
                  "vinculado o un acceso directo. Este archivo se vinculará al primer archivo "
                  "adecuado no marcado de cada grupo.")
BLOQUES_VINCULAR = (
    (acciones.ATAJO, "Crear atajos de Windows", "file-plus", ""),
    (acciones.SIMBOLICO, "Crear enlaces simbólicos", "link",
     "Solo unidades NTFS (Windows). Puede vincular entre volúmenes (solo enlaces no "
     "relativos). Requiere derechos de administrador."),
    (acciones.DURO, "Crear Enlace(s)", "link",
     "Sistemas de archivos NTFS solamente. Los Enlace(s) no pueden abarcar volúmenes."))


def textos_de_confirmacion(n, bytes_, papelera):
    """Pregunta y aclaracion del dialogo (D-01)."""
    return ("¿Eliminar %d archivo(s) (%s)?" % (n, formato.tamano(bytes_)),
            "Se enviarán a la Papelera de reciclaje." if papelera
            else "Se eliminarán de forma permanente.")


def pregunta_de_traslado(mover, n, bytes_, destino):
    """Pregunta del dialogo de mover o copiar (REQ-015 CAMBIO-04)."""
    return "¿%s %d archivo(s) (%s) a %s?" % ("Mover" if mover else "Copiar", n,
                                             formato.tamano(bytes_), destino)


def por_unidad(resultado):
    """[(unidad, archivos, bytes)] de los marcados, por unidad (13f)."""
    cuenta = defaultdict(lambda: [0, 0])
    for grupo in resultado.grupos if resultado else ():
        for a in grupo:
            if a.marcado:
                c = cuenta[rutas.unidad(a.ruta)]
                c[0] += 1
                c[1] += a.tamano
    return [(u, n, b) for u, (n, b) in sorted(cuenta.items())]


class SubpestanaAccion(QPushButton):
    """Subpestana de la columna de Eliminar archivo: la activa lleva una barra a la izquierda."""

    def __init__(self, texto, nombre_icono):
        super().__init__(texto)
        self.setCheckable(True)
        self.setAutoExclusive(True)
        self.setIcon(icono(nombre_icono, tema.TEXT_SECONDARY, 28))
        self.setIconSize(imagen(nombre_icono, tema.TEXT_SECONDARY, 28).size())
        self.setFixedSize(tema.SIDE_TAB_WIDTH + 8, tema.SIDE_TAB_HEIGHT + 4)


def _separador():
    linea = QFrame()
    linea.setObjectName("separador")
    linea.setFixedHeight(1)
    return linea


class _Trabajo(QThread):
    """Corre `accion(registro)` de core.acciones y entrega su Informe."""
    linea = Signal(str)
    terminado = Signal(object)

    def __init__(self, accion):
        super().__init__()
        self._accion = accion

    def run(self):
        informe = None
        try:
            informe = self._accion(self.linea.emit)
        finally:        # pase lo que pase, la pagina sale del estado "trabajando"
            self.terminado.emit(informe)


class Eliminar(QWidget):
    eliminados = Signal(list)       # archivos que ya no estan: la lista los quita
    renombrados = Signal(list)      # (archivo, ruta nueva): la lista los cambia (REQ-016)

    def __init__(self, carpeta_ajustes=None):
        super().__init__()
        self._carpeta = carpeta_ajustes
        self.resultado = None
        self._hilo = None
        self._control = None
        self._al_acabar = None          # recibe el Informe; devuelve el aviso de fallo duro

        cabecera = Cabecera("Eliminar archivo", "trash", tema.BRAND_DANGER,
                            tema.PAGE_HEADER_HEIGHT, ayuda=True)
        cabecera.ayuda.setEnabled(False)

        self.contexto = QFrame()
        self.contexto.setObjectName("contexto")
        fila = QHBoxLayout(self.contexto)
        fila.setContentsMargins(6, 4, 10, 4)
        fila.setSpacing(6)
        dibujo = QLabel()
        dibujo.setPixmap(imagen("files", tema.ICON_GREEN, 22))
        titulo = QLabel("Archivos duplicados")
        titulo.setObjectName("tituloContexto")
        self.estado = QLabel()
        for w in (dibujo, titulo, self.estado):
            fila.addWidget(w)

        self.aviso = QFrame()
        self.aviso.setObjectName("aviso")
        self._fila_aviso = QHBoxLayout(self.aviso)
        self._fila_aviso.setContentsMargins(12, 4, 12, 4)
        self._fila_aviso.setSpacing(8)

        self.subpaginas = QStackedWidget()
        columna = QVBoxLayout()
        columna.setSpacing(tema.SIDE_TAB_GAP)
        self.subpestanas = []
        for i, (texto, nombre_icono) in enumerate(SUBPESTANAS):
            boton = SubpestanaAccion(texto, nombre_icono)
            boton.setChecked(i == 0)
            boton.clicked.connect(lambda _=False, i=i: self.subpaginas.setCurrentIndex(i))
            self.subpestanas.append(boton)
            columna.addWidget(boton)
        columna.addStretch()

        guardadas = acciones.opciones_de_ajustes(ajustes.leer(self._carpeta).get("eliminar"))
        self.casillas = {}
        opciones = QVBoxLayout()
        opciones.setContentsMargins(8, 8, 0, 8)
        opciones.setSpacing(6)
        for clave, texto in CASILLAS:
            casilla = QCheckBox(texto)
            casilla.setChecked(guardadas[clave])
            casilla.toggled.connect(self._guardar_casillas)
            self.casillas[clave] = casilla
            opciones.addWidget(casilla)
        self.boton = QPushButton(icono("trash", tema.ICON_RED), "Eliminar archivos")
        self.boton.setFixedHeight(tema.PRIMARY_BUTTON_HEIGHT - 2)
        self.boton.clicked.connect(self.eliminar)
        self.insignia = QLabel()
        self.insignia.setObjectName("insigniaRoja")
        accion = QHBoxLayout()
        accion.setContentsMargins(8, 8, 0, 8)
        accion.setSpacing(8)
        accion.addWidget(self.boton)
        accion.addWidget(self.insignia)
        accion.addStretch()
        ver = QPushButton(icono("trash", tema.ICON_GREEN), "Ver Papelera de Reciclaje")
        ver.clicked.connect(ver_papelera)
        ver_opciones = QPushButton(icono("settings"), "Ver Papelera de Reciclaje : Opciones")
        ver_opciones.clicked.connect(lambda: _propiedades(PAPELERA))
        papelera = QHBoxLayout()
        papelera.setContentsMargins(8, 8, 0, 8)
        papelera.setSpacing(16)
        papelera.addWidget(ver)
        papelera.addWidget(ver_opciones)
        papelera.addStretch()
        centro = QFrame()
        centro.setObjectName("subpagina")
        caja = QVBoxLayout(centro)
        caja.setContentsMargins(4, 4, 8, 4)
        caja.setSpacing(0)
        caja.addWidget(Cabecera("Eliminar archivos", "trash"))
        caja.addLayout(opciones)
        caja.addLayout(accion)
        caja.addWidget(_separador())
        caja.addLayout(papelera)
        caja.addStretch()
        self.subpaginas.addWidget(centro)
        self.subpaginas.addWidget(self._subpagina_traslado())
        self.subpaginas.addWidget(self._subpagina_renombrar())
        self.subpaginas.addWidget(self._subpagina_vincular())
        self.subpaginas.addWidget(self._subpagina_exportar())

        self.cancelar = QPushButton(icono("x"), "Cancelar")
        self.cancelar.clicked.connect(self._cancelar)
        ver2 = QPushButton(icono("trash", tema.ICON_GREEN), "Ver Papelera de Reciclaje")
        ver2.clicked.connect(ver_papelera)
        self.ver_log = QPushButton(icono("file-pen"), "Ver archivo de eventos (log)")
        self.ver_log.setEnabled(False)          # el archivo de eventos llega con REQ-030
        botones = QFrame()
        botones.setObjectName("botonesRegistro")
        fila_botones = QHBoxLayout(botones)
        fila_botones.setContentsMargins(6, 4, 6, 4)
        fila_botones.setSpacing(8)
        for w in (self.cancelar, ver2, self.ver_log):
            fila_botones.addWidget(w)
        fila_botones.addStretch()
        self.registro = QPlainTextEdit()
        self.registro.setReadOnly(True)
        self.registro.setObjectName("registro")
        derecha = QFrame()
        derecha.setObjectName("panelRegistro")
        caja_derecha = QVBoxLayout(derecha)
        caja_derecha.setContentsMargins(6, 6, 6, 6)
        caja_derecha.setSpacing(4)
        caja_derecha.addWidget(botones)
        caja_derecha.addWidget(self.registro, 1)

        cuerpo = QHBoxLayout()
        cuerpo.setSpacing(8)
        cuerpo.addLayout(columna)
        cuerpo.addWidget(self.subpaginas, 1)
        cuerpo.addWidget(derecha, 1)
        marco = QFrame()
        marco.setObjectName("marcoEliminar")
        interior = QVBoxLayout(marco)
        interior.setContentsMargins(8, 8, 8, 8)
        interior.setSpacing(8)
        interior.addWidget(self.aviso, 0, Qt.AlignmentFlag.AlignLeft)
        interior.addLayout(cuerpo, 1)

        pagina = QVBoxLayout(self)
        pagina.setContentsMargins(8, 8, 8, 0)
        pagina.setSpacing(14)
        pagina.addWidget(cabecera)
        abajo = QVBoxLayout()
        abajo.setSpacing(0)
        abajo.addWidget(self.contexto, 0, Qt.AlignmentFlag.AlignLeft)
        abajo.addWidget(marco, 1)
        pagina.addLayout(abajo, 1)
        self.fijar(None)

    def _subpagina_traslado(self):
        """"Mover/Copiar archivos" como en 10b (REQ-015 CAMBIO-01)."""
        guardado = acciones.traslado_de_ajustes(ajustes.leer(self._carpeta).get("mover_copiar"))
        self.destino = QLineEdit(guardado["destino"])
        self.destino.textChanged.connect(self._guardar_traslado)
        elegir = QPushButton("Seleccionar carpeta...")
        elegir.clicked.connect(self.elegir_destino)
        fila_destino = QHBoxLayout()
        fila_destino.setSpacing(8)
        fila_destino.addWidget(self.destino, 1)
        fila_destino.addWidget(elegir)
        self.subcarpetas = QComboBox()
        for clave, texto in SUBCARPETAS:
            self.subcarpetas.addItem(texto, clave)
        self.subcarpetas.setCurrentIndex(self.subcarpetas.findData(guardado["subcarpetas"]))
        self.subcarpetas.currentIndexChanged.connect(self._guardar_traslado)
        arriba = QVBoxLayout()
        arriba.setContentsMargins(8, 8, 0, 8)
        arriba.setSpacing(6)
        arriba.addWidget(QLabel("Mover / Copiar a la carpeta"))
        arriba.addLayout(fila_destino)
        arriba.addWidget(self.subcarpetas, 0, Qt.AlignmentFlag.AlignLeft)

        self.casillas_traslado = {}
        opciones = QVBoxLayout()
        opciones.setContentsMargins(8, 8, 0, 8)
        opciones.setSpacing(6)
        for clave, texto in CASILLAS_TRASLADO:
            casilla = QCheckBox(texto)
            casilla.setChecked(guardado[clave])
            casilla.toggled.connect(self._guardar_traslado)
            self.casillas_traslado[clave] = casilla
            opciones.addWidget(casilla)

        self.comprobar = QPushButton(icono("file-search"), "Comprobar primero si hay problemas")
        self.comprobar.clicked.connect(self.comprobar_primero)
        self.mover = QPushButton(icono("circle-arrow-right"), "Mover archivos")
        self.mover.clicked.connect(lambda: self.trasladar(True))
        self.copiar = QPushButton(icono("files"), "Copiar archivos")
        self.copiar.clicked.connect(lambda: self.trasladar(False))
        for boton in (self.comprobar, self.mover, self.copiar):
            boton.setFixedHeight(tema.PRIMARY_BUTTON_HEIGHT - 2)
        self.insignia_traslado = QLabel()
        self.insignia_traslado.setObjectName("insigniaRoja")
        fila_comprobar = QHBoxLayout()
        fila_comprobar.addWidget(self.comprobar)
        fila_comprobar.addStretch()
        fila_botones = QHBoxLayout()
        fila_botones.setSpacing(16)
        for w in (self.mover, self.copiar):
            fila_botones.addWidget(w)
        fila_botones.addWidget(self.insignia_traslado)
        fila_botones.addStretch()
        botones = QVBoxLayout()
        botones.setContentsMargins(8, 16, 0, 8)
        botones.setSpacing(16)
        botones.addLayout(fila_comprobar)
        botones.addLayout(fila_botones)

        pagina = QFrame()
        pagina.setObjectName("subpagina")
        caja = QVBoxLayout(pagina)
        caja.setContentsMargins(4, 4, 8, 4)
        caja.setSpacing(0)
        caja.addWidget(Cabecera("Mover/Copiar archivos", "files"))
        caja.addLayout(arriba)
        caja.addWidget(_separador())
        caja.addLayout(opciones)
        caja.addWidget(_separador())
        caja.addLayout(botones)
        caja.addStretch()
        return pagina

    def _subpagina_renombrar(self):
        """"Renombrar archivos" como en 10c (REQ-016 CAMBIO-01)."""
        guardado = acciones.renombrado_de_ajustes(ajustes.leer(self._carpeta).get("renombrar"))
        self.prefijo = QLineEdit(guardado["prefijo"])
        self.sufijo = QLineEdit(guardado["sufijo"])
        campos = QGridLayout()
        campos.setContentsMargins(8, 8, 0, 0)
        campos.setHorizontalSpacing(12)
        campos.setVerticalSpacing(6)
        for fila, (texto, campo) in enumerate((("Prefijo", self.prefijo),
                                               ("Sufijo", self.sufijo))):
            campo.setObjectName("mono")
            campo.textChanged.connect(self._guardar_renombrado)
            campos.addWidget(QLabel(texto), fila, 0)
            campos.addWidget(campo, fila, 1)
        leyenda = QLabel("/g = Grupo\n/h = Hash")
        leyenda.setObjectName("mono")
        campos.addWidget(leyenda, 2, 1)
        self.proteccion_renombrar = QCheckBox("Protección")
        self.proteccion_renombrar.setChecked(True)
        opciones = QVBoxLayout()
        opciones.setContentsMargins(8, 6, 0, 8)
        opciones.addWidget(self.proteccion_renombrar)
        self.renombrar_boton = QPushButton(icono("file-pen"), "Renombrar archivos")
        self.renombrar_boton.setFixedHeight(tema.PRIMARY_BUTTON_HEIGHT - 2)
        self.renombrar_boton.clicked.connect(self.renombrar)
        self.insignia_renombrar = QLabel()
        self.insignia_renombrar.setObjectName("insigniaRoja")
        accion = QHBoxLayout()
        accion.setContentsMargins(8, 8, 0, 8)
        accion.setSpacing(8)
        accion.addWidget(self.renombrar_boton)
        accion.addWidget(self.insignia_renombrar)
        accion.addStretch()

        pagina = QFrame()
        pagina.setObjectName("subpagina")
        caja = QVBoxLayout(pagina)
        caja.setContentsMargins(4, 4, 8, 4)
        caja.setSpacing(0)
        caja.addWidget(Cabecera("Renombrar archivos", "file-pen"))
        caja.addLayout(campos)
        caja.addLayout(opciones)
        caja.addLayout(accion)
        caja.addStretch()
        return pagina

    def _subpagina_vincular(self):
        """"Vincular archivos" como en 10d (REQ-017 CAMBIO-01)."""
        ayuda = QLabel()
        ayuda.setPixmap(imagen("info", tema.TEXT_SECONDARY, 18))
        texto = QLabel(TEXTO_VINCULAR)
        texto.setWordWrap(True)
        fila_texto = QHBoxLayout()
        fila_texto.setContentsMargins(8, 8, 0, 4)
        fila_texto.setSpacing(8)
        fila_texto.addWidget(ayuda, 0, Qt.AlignmentFlag.AlignTop)
        fila_texto.addWidget(texto, 1)
        self.proteccion_vincular = QCheckBox("Protección")
        self.proteccion_vincular.setChecked(True)
        opciones = QVBoxLayout()
        opciones.setContentsMargins(8, 6, 0, 4)
        opciones.addWidget(self.proteccion_vincular)

        pagina = QFrame()
        pagina.setObjectName("subpagina")
        caja = QVBoxLayout(pagina)
        caja.setContentsMargins(4, 4, 8, 4)
        caja.setSpacing(0)
        caja.addWidget(Cabecera("Vincular archivos", "link"))
        caja.addLayout(fila_texto)
        caja.addLayout(opciones)
        self.botones_vincular = {}
        for tipo, titulo, nombre_icono, nota in BLOQUES_VINCULAR:
            dibujo = QLabel()
            dibujo.setPixmap(imagen(nombre_icono, tema.TEXT_SECONDARY, 22))
            rotulo = QLabel(titulo)
            rotulo.setObjectName("tituloBloque")
            fila = QHBoxLayout()
            fila.setContentsMargins(4, 10, 0, 4)
            fila.setSpacing(8)
            fila.addWidget(dibujo)
            fila.addWidget(rotulo)
            fila.addStretch()
            caja.addLayout(fila)
            if nota:
                etiqueta = QLabel(nota)
                etiqueta.setObjectName("nota")
                etiqueta.setWordWrap(True)
                caja.addWidget(etiqueta)
            boton = QPushButton(icono(nombre_icono), titulo)
            boton.setFixedHeight(tema.PRIMARY_BUTTON_HEIGHT - 2)
            boton.clicked.connect(lambda _=False, t=tipo: self.vincular(t))
            self.botones_vincular[tipo] = boton
            fila_boton = QHBoxLayout()
            fila_boton.setContentsMargins(8, 4, 0, 4)
            fila_boton.addWidget(boton)
            fila_boton.addStretch()
            caja.addLayout(fila_boton)
        caja.addStretch()
        return pagina

    def _subpagina_exportar(self):
        """"Exportar" como en 10e (REQ-018 CAMBIO-01): cuatro bloques con insignia verde."""
        pagina = QFrame()
        pagina.setObjectName("subpagina")
        caja = QVBoxLayout(pagina)
        caja.setContentsMargins(4, 4, 8, 4)
        caja.setSpacing(0)
        caja.addWidget(Cabecera("Exportar", "settings"))

        def bloque(titulo, boton, insignia, *medio):
            rotulo = QLabel(titulo)
            rotulo.setObjectName("negrita")
            insignia.setObjectName("insigniaVerde")
            boton.setFixedHeight(tema.PRIMARY_BUTTON_HEIGHT - 2)
            fila = QHBoxLayout()
            fila.setSpacing(8)
            fila.addWidget(boton)
            fila.addWidget(insignia)
            fila.addStretch()
            columna = QVBoxLayout()
            columna.setContentsMargins(8, 12, 0, 12)
            columna.setSpacing(8)
            columna.addWidget(rotulo)
            for w in medio:
                columna.addWidget(w)
            columna.addLayout(fila)
            return columna

        self.exportar_marcados = QPushButton(icono("file-plus"), "Exportar")
        self.exportar_marcados.clicked.connect(lambda: self.exportar_csv(True))
        self.insignia_exportar_marcados = QLabel()
        self.exportar_todos = QPushButton(icono("file-plus"), "Exportar")
        self.exportar_todos.clicked.connect(lambda: self.exportar_csv(False))
        self.insignia_exportar_todos = QLabel()
        self.exportar_carpetas = QPushButton(icono("folder-plus"), "Exportar")
        self.exportar_carpetas.clicked.connect(self.exportar_csv_carpetas)
        self.insignia_exportar_carpetas = QLabel()
        self.plantilla = QLineEdit(exportar.plantilla_de_ajustes(
            ajustes.leer(self._carpeta).get("exportar")))
        self.plantilla.textChanged.connect(self._guardar_plantilla)
        leyenda = QLabel("/file = Nombre de archivo\n/folder = Rutas de búsqueda")
        leyenda.setObjectName("mono")
        self.crear_lotes = QPushButton(icono("file-plus"),
                                       "Crear un archivo por lotes con los archivos marcados")
        self.crear_lotes.clicked.connect(self.exportar_lotes)
        self.insignia_lotes = QLabel()
        bloques = (
            bloque("Exportar lista de archivos duplicados Marcados, al archivo CSV",
                   self.exportar_marcados, self.insignia_exportar_marcados),
            bloque("Exportar lista de archivos duplicados al archivo CSV",
                   self.exportar_todos, self.insignia_exportar_todos),
            bloque("Exportación de las carpetas duplicadas en un archivo CSV",
                   self.exportar_carpetas, self.insignia_exportar_carpetas),
            bloque("Crear un archivo por lotes con los archivos marcados",
                   self.crear_lotes, self.insignia_lotes, self.plantilla, leyenda))
        for i, b in enumerate(bloques):
            if i:
                caja.addWidget(_separador())
            caja.addLayout(b)
        caja.addStretch()
        return pagina

    # ---- estado ----

    def fijar(self, resultado):
        self.resultado = resultado
        self.actualizar()

    def actualizar(self):
        """Textos y botones segun las marcas (10 sin marcas, 13f con marcas)."""
        r = self.resultado
        hay = r is not None and r.marcados > 0
        self.estado.setText("%d Archivo(s) Marcado(s)" % r.marcados if hay else SIN_MARCAS)
        self.insignia.setText(mensaje_de_marcas(r))
        self.insignia_traslado.setText(mensaje_de_marcas(r))
        self._pintar_aviso(r if hay else None)
        trabajando = self._hilo is not None
        self.boton.setEnabled(hay and not trabajando)
        con_destino = hay and not trabajando and bool(self.carpeta_destino())
        for boton in (self.comprobar, self.mover, self.copiar):
            boton.setEnabled(con_destino)
        self.insignia_renombrar.setText(mensaje_de_marcas(r))
        self.renombrar_boton.setEnabled(hay and not trabajando and bool(
            self.prefijo.text() or self.sufijo.text()))
        for boton in self.botones_vincular.values():
            boton.setEnabled(hay and not trabajando)
        for insignia in (self.insignia_exportar_marcados, self.insignia_lotes):
            insignia.setText(mensaje_de_marcas(r))
        en_lista = len(exportar.archivos(r))
        self.insignia_exportar_todos.setText("%d archivos" % en_lista)
        self.exportar_marcados.setEnabled(hay)
        self.exportar_todos.setEnabled(en_lista > 0)
        n_carpetas = len(r.grupos_carpetas) if r is not None else 0
        self.insignia_exportar_carpetas.setText(grupos_de_carpetas(n_carpetas))
        self.exportar_carpetas.setEnabled(n_carpetas > 0)
        self.crear_lotes.setEnabled(hay and bool(self.plantilla.text().strip()))
        for casilla in (*self.casillas.values(), *self.casillas_traslado.values(),
                        self.destino, self.subcarpetas, self.prefijo, self.sufijo,
                        self.proteccion_renombrar, self.proteccion_vincular):
            casilla.setEnabled(not trabajando)
        self.cancelar.setEnabled(trabajando)

    def _pintar_aviso(self, r):
        """Mensaje en negrita y, por unidad, icono, unidad y "N archivos (tamano)" (13f)."""
        while self._fila_aviso.count():
            w = self._fila_aviso.takeAt(0).widget()
            if w is not None:
                w.deleteLater()
        principal = QLabel(mensaje_de_marcas(r))
        principal.setObjectName("negrita")
        self.textos_del_aviso = [principal.text()]
        self._fila_aviso.addWidget(principal)
        for unidad, n, b in por_unidad(r):
            dibujo = QLabel()
            dibujo.setPixmap(imagen("monitor", tema.ICON_BLUE, 18))
            nombre = QLabel(unidad)
            nombre.setObjectName("mono")
            cuenta = QLabel("%d archivos (%s)" % (n, formato.tamano(b)))
            cuenta.setObjectName("cursiva")
            self.textos_del_aviso += [nombre.text(), cuenta.text()]
            self._fila_aviso.addSpacing(12)
            for w in (dibujo, nombre, cuenta):
                self._fila_aviso.addWidget(w)

    def opciones(self):
        return {clave: c.isChecked() for clave, c in self.casillas.items()}

    def _guardar_casillas(self):
        datos = ajustes.leer(self._carpeta)
        datos["eliminar"] = self.opciones()
        ajustes.guardar(datos, self._carpeta)

    def carpeta_destino(self):
        texto = self.destino.text().strip()
        return ntpath.normpath(texto) if texto else ""

    def opciones_traslado(self):
        opciones = {clave: c.isChecked() for clave, c in self.casillas_traslado.items()}
        opciones["destino"] = self.carpeta_destino()
        opciones["subcarpetas"] = self.subcarpetas.currentData()
        return opciones

    def _guardar_traslado(self):
        datos = ajustes.leer(self._carpeta)
        datos["mover_copiar"] = self.opciones_traslado()
        ajustes.guardar(datos, self._carpeta)
        self.actualizar()

    def elegir_destino(self):
        """Dialogo de carpeta de Windows."""
        carpeta = QFileDialog.getExistingDirectory(self, "Mover / Copiar a la carpeta",
                                                   self.carpeta_destino())
        if carpeta:
            self.destino.setText(ntpath.normpath(carpeta))

    def _raices(self):
        return [r.ruta for r in rutas.de_ajustes(ajustes.leer(self._carpeta).get("rutas"))]

    def _lanzar(self, accion, al_acabar):
        """Corre `accion(registro)` en un hilo; `al_acabar(informe)` lo recibe al final."""
        self.registro.clear()
        self._control = analisis.Control()
        self._al_acabar = al_acabar
        self._hilo = _Trabajo(accion)
        self._hilo.linea.connect(self.registro.appendPlainText)
        self._hilo.terminado.connect(self._al_terminar)
        self.actualizar()
        self._hilo.start()

    # ---- eliminar ----

    def confirmar(self, n, bytes_, papelera):
        """Si/No, con No por defecto (D-01). Los tests la sustituyen."""
        pregunta, aclaracion = textos_de_confirmacion(n, bytes_, papelera)
        caja = QMessageBox(QMessageBox.Icon.Question, "Eliminar archivos", pregunta,
                           QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, self)
        caja.setInformativeText(aclaracion)
        caja.setDefaultButton(QMessageBox.StandardButton.No)
        caja.button(QMessageBox.StandardButton.Yes).setText("Sí")
        return caja.exec() == QMessageBox.StandardButton.Yes

    def eliminar(self):
        opciones = self.opciones()
        archivos, conservados = acciones.preparar(self.resultado, opciones["proteccion"])
        if not archivos and not conservados:
            return
        if not self.confirmar(len(archivos), sum(a.tamano for a in archivos),
                              opciones["papelera"]):
            return
        raices = self._raices()

        def accion(registro):
            return acciones.eliminar(archivos, opciones, raices, registro, self._control,
                                     conservados)

        def al_acabar(informe):
            if informe.eliminados:
                self.eliminados.emit(informe.eliminados)
            return informe.detenido and (
                "La operación se detuvo: %s\n\nLo eliminado hasta ese momento ya no está en "
                "la lista." % informe.detenido)

        self._lanzar(accion, al_acabar)

    # ---- mover y copiar (REQ-015) ----

    def comprobar_primero(self):
        """No toca nada: escribe en el registro lo que fallaria (CAMBIO-03)."""
        self.registro.clear()
        acciones.comprobar(self.resultado, self.carpeta_destino(), self.opciones_traslado(),
                           self._raices(), self.registro.appendPlainText)

    def confirmar_traslado(self, pregunta, titulo):
        """Si/No, con No por defecto (REQ-014 D-01). Los tests la sustituyen."""
        caja = QMessageBox(QMessageBox.Icon.Question, titulo, pregunta,
                           QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, self)
        caja.setDefaultButton(QMessageBox.StandardButton.No)
        caja.button(QMessageBox.StandardButton.Yes).setText("Sí")
        return caja.exec() == QMessageBox.StandardButton.Yes

    def trasladar(self, mover):
        """"Mover archivos" o "Copiar archivos" (CAMBIO-04)."""
        opciones = self.opciones_traslado()
        destino = opciones["destino"]
        # al copiar, "Proteccion" no cuenta (D-03); los protegidos nunca
        archivos, conservados = acciones.preparar(self.resultado,
                                                  mover and opciones["proteccion"])
        if not archivos and not conservados:
            return
        pregunta = pregunta_de_traslado(mover, len(archivos), sum(a.tamano for a in archivos),
                                        destino)
        if not self.confirmar_traslado(pregunta, "Mover archivos" if mover
                                       else "Copiar archivos"):
            return
        raices = self._raices()

        def accion(registro):
            return acciones.trasladar(archivos, destino, opciones, mover, raices, registro,
                                      self._control, conservados)

        def al_acabar(informe):
            if mover and informe.hechos:
                self.eliminados.emit(informe.hechos)
            return informe.detenido and "La operación se detuvo: %s%s" % (
                informe.detenido,
                "\n\nLo movido hasta ese momento ya no está en la lista." if mover else "")

        self._lanzar(accion, al_acabar)

    # ---- renombrar (REQ-016) ----

    def _guardar_renombrado(self):
        datos = ajustes.leer(self._carpeta)
        datos["renombrar"] = {"prefijo": self.prefijo.text(), "sufijo": self.sufijo.text()}
        ajustes.guardar(datos, self._carpeta)
        self.actualizar()

    def renombrar(self):
        """"Renombrar archivos" (CAMBIO-01): en su carpeta, con prefijo y sufijo."""
        prefijo, sufijo = self.prefijo.text(), self.sufijo.text()
        archivos, conservados = acciones.preparar(self.resultado,
                                                  self.proteccion_renombrar.isChecked())
        if not archivos and not conservados:
            return
        if not self.confirmar_traslado("¿Renombrar %d archivo(s)?" % len(archivos),
                                       "Renombrar archivos"):
            return
        saltar = self.opciones()["saltar"]

        def accion(registro):
            return acciones.renombrar(archivos, prefijo, sufijo, saltar, registro,
                                      self._control, conservados)

        def al_acabar(informe):
            if informe.renombrados:
                self.renombrados.emit(informe.renombrados)
            return informe.detenido and "La operación se detuvo: %s" % informe.detenido

        self._lanzar(accion, al_acabar)

    # ---- exportar (REQ-018) ----

    def _guardar_plantilla(self):
        datos = ajustes.leer(self._carpeta)
        datos["exportar"] = {"plantilla": self.plantilla.text()}
        ajustes.guardar(datos, self._carpeta)
        self.actualizar()

    def pedir_destino(self, titulo, filtro):
        """Dialogo de guardar de Windows; "" si se cancela. Los tests la sustituyen."""
        return QFileDialog.getSaveFileName(self, titulo, "", filtro)[0]

    def exportar_csv(self, solo_marcados):
        """Bloques 1 y 2 (CAMBIO-02): no toca los archivos, solo escribe el CSV."""
        destino = self.pedir_destino("Exportar a CSV", "Archivo CSV (*.csv)")
        if not destino:
            return
        filas = exportar.archivos(self.resultado, solo_marcados)
        try:
            exportar.a_csv(filas, destino)
        except OSError as e:
            self.avisar("No se pudo escribir %s: %s" % (destino, e.strerror or e))
            return
        self.registro.clear()
        self.registro.appendPlainText("%d archivo(s) exportado(s) a %s" % (len(filas), destino))

    def exportar_csv_carpetas(self):
        """Bloque 3 (REQ-019 CAMBIO-06): las carpetas de los grupos mostrados."""
        destino = self.pedir_destino("Exportar a CSV", "Archivo CSV (*.csv)")
        if not destino:
            return
        grupos = self.resultado.grupos_carpetas
        try:
            exportar.carpetas_a_csv(grupos, destino)
        except OSError as e:
            self.avisar("No se pudo escribir %s: %s" % (destino, e.strerror or e))
            return
        self.registro.clear()
        self.registro.appendPlainText("%s exportado(s) a %s" % (
            grupos_de_carpetas(len(grupos)), destino))

    def exportar_lotes(self):
        """Bloque 4 (CAMBIO-03): el archivo por lotes se escribe, nunca se ejecuta."""
        destino = self.pedir_destino("Crear un archivo por lotes", "Archivo por lotes (*.bat)")
        if not destino:
            return
        marcados = exportar.archivos(self.resultado, True)
        try:
            exportar.a_lotes(marcados, self.plantilla.text(), destino)
        except OSError as e:
            self.avisar("No se pudo escribir %s: %s" % (destino, e.strerror or e))
            return
        self.registro.clear()
        self.registro.appendPlainText("%d línea(s) escrita(s) en %s" % (len(marcados), destino))

    # ---- vincular (REQ-017) ----

    def vincular(self, tipo):
        """Sustituir los marcados por atajos o enlaces (CAMBIO-02)."""
        archivos, conservados = acciones.preparar(self.resultado,
                                                  self.proteccion_vincular.isChecked())
        if not archivos and not conservados:
            return
        if tipo == acciones.SIMBOLICO and not acciones.simbolicos_permitidos():
            self.avisar(acciones.SIN_SIMBOLICOS)        # D-02: no se toca nada
            return
        if not self.confirmar_traslado("¿Sustituir %d archivo(s) por %s?" % (
                len(archivos), acciones.NOMBRES_DE_VINCULO[tipo]), "Vincular archivos"):
            return
        opciones = self.opciones()
        resultado = self.resultado

        def accion(registro):
            return acciones.vincular(resultado, archivos, tipo, opciones, registro,
                                     self._control, conservados)

        def al_acabar(informe):
            if informe.hechos:
                self.eliminados.emit(informe.hechos)
            return informe.detenido and (
                "La operación se detuvo: %s\n\nLo sustituido hasta ese momento ya no está "
                "en la lista." % informe.detenido)

        self._lanzar(accion, al_acabar)

    def _cancelar(self):
        if self._control is not None:
            self._control.cancelar()
            self.cancelar.setEnabled(False)

    def detener(self):
        """Al cerrar la ventana: cancela y espera al hilo."""
        if self._hilo is not None:
            self._control.cancelar()
            self._hilo.wait()

    def esperar(self):
        """Hasta que termine la accion en marcha (tests y demo)."""
        while self._hilo is not None:
            self._hilo.wait(50)
            QApplication.processEvents()

    def avisar(self, texto):
        """Fallo duro (CAMBIO-04). Los tests la sustituyen."""
        QMessageBox.warning(self, "Eliminar archivos", texto)

    def _al_terminar(self, informe):
        self._hilo.wait()
        self._hilo = None
        self._control = None
        al_acabar, self._al_acabar = self._al_acabar, None
        aviso = al_acabar(informe) if informe is not None else ""
        self.actualizar()
        if aviso:
            self.avisar(aviso)


def ver_papelera():
    subprocess.Popen("explorer shell:RecycleBinFolder")
