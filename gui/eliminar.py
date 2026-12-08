"""Pagina Eliminar archivo (REQ-014): subpestana "Eliminar archivos" y registro.

Que se elimina y como lo decide core.acciones; aqui se recogen las casillas, se pide
confirmacion, se lanza el hilo y se pinta el registro. Las otras cuatro subpestanas van
visibles y deshabilitadas hasta su REQ (plan DC-10), igual que la ayuda y el archivo de
eventos (REQ-030).
"""

import subprocess
from collections import defaultdict

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (QApplication, QCheckBox, QFrame, QHBoxLayout, QLabel,
                               QMessageBox, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget)

from core import acciones, ajustes, analisis, formato, rutas
from gui import tema
from gui.componentes import Cabecera, icono, imagen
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


def textos_de_confirmacion(n, bytes_, papelera):
    """Pregunta y aclaracion del dialogo (D-01)."""
    return ("¿Eliminar %d archivo(s) (%s)?" % (n, formato.tamano(bytes_)),
            "Se enviarán a la Papelera de reciclaje." if papelera
            else "Se eliminarán de forma permanente.")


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


class _Trabajo(QThread):
    linea = Signal(str)
    terminado = Signal(object)

    def __init__(self, archivos, conservados, opciones, raices, control):
        super().__init__()
        self._datos = archivos, conservados, opciones, raices, control

    def run(self):
        archivos, conservados, opciones, raices, control = self._datos
        informe = None
        try:
            informe = acciones.eliminar(archivos, opciones, raices, self.linea.emit, control,
                                        conservados)
        finally:        # pase lo que pase, la pagina sale del estado "eliminando"
            self.terminado.emit(informe)


class Eliminar(QWidget):
    eliminados = Signal(list)       # archivos que ya no estan: la lista los quita

    def __init__(self, carpeta_ajustes=None):
        super().__init__()
        self._carpeta = carpeta_ajustes
        self.resultado = None
        self._hilo = None
        self._control = None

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

        columna = QVBoxLayout()
        columna.setSpacing(tema.SIDE_TAB_GAP)
        self.subpestanas = []
        for i, (texto, nombre_icono) in enumerate(SUBPESTANAS):
            boton = SubpestanaAccion(texto, nombre_icono)
            boton.setChecked(i == 0)
            boton.setEnabled(i == 0)            # las demas, con su REQ (REQ-015 a REQ-018)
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
        separador = QFrame()
        separador.setObjectName("separador")
        separador.setFixedHeight(1)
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
        caja.addWidget(separador)
        caja.addLayout(papelera)
        caja.addStretch()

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
        cuerpo.addWidget(centro, 1)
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
        self._pintar_aviso(r if hay else None)
        trabajando = self._hilo is not None
        self.boton.setEnabled(hay and not trabajando)
        for casilla in self.casillas.values():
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
        raices = [r.ruta for r in rutas.de_ajustes(ajustes.leer(self._carpeta).get("rutas"))]
        self.registro.clear()
        self._control = analisis.Control()
        self._hilo = _Trabajo(archivos, conservados, opciones, raices, self._control)
        self._hilo.linea.connect(self.registro.appendPlainText)
        self._hilo.terminado.connect(self._al_terminar)
        self.actualizar()
        self._hilo.start()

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
        if informe is not None and informe.eliminados:
            self.eliminados.emit(informe.eliminados)
        self.actualizar()
        if informe is not None and informe.detenido:
            self.avisar("La operación se detuvo: %s\n\nLo eliminado hasta ese momento ya no "
                        "está en la lista." % informe.detenido)


def ver_papelera():
    subprocess.Popen("explorer shell:RecycleBinFolder")
