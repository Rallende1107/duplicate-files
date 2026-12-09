"""Pagina Buscando (REQ-006): resumen, analisis en un hilo, fases, resultado y graficos.

El analisis vive en core.analisis; aqui se lanza en un hilo de trabajo y se pinta con
senales, siempre desde el hilo principal. "Buscar carpetas duplicadas" (REQ-019) agrupa
tambien las carpetas; se deshabilita durante el analisis. "?" no hace nada todavia.
"""

import ctypes
import dataclasses
import os

from PySide6.QtCore import QRectF, QSize, QStorageInfo, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QFrame, QHBoxLayout,
                               QLabel, QProgressBar, QPushButton, QVBoxLayout, QWidget)

from core import ajustes, analisis, carpetas, criterios, formato, rutas
from gui import tema
from gui.componentes import BotonPrincipal, Cabecera, icono, imagen

SIN_RUTAS = ("Antes de analizar debe especificar la(s) carpeta(s) en que realizará la "
             "búsqueda de archivos duplicados.")
RUTA_NO_VALIDA = "%s - Esta ruta de búsqueda no es válida"
SIGUIENTE_PASO = ("A continuación, seleccione los archivos que desea eliminar. Haga clic en "
                  "las casillas de verificación o utilice el Asistente de Selección.")
SIN_DUPLICADOS = "No se encontraron archivos duplicados con los criterios de análisis actuales."
OMITIDOS = "Se omitieron archivos o carpetas (consulte el registro)"
MAX_TIPOS = len(tema.CHART_SERIES)      # los demas tipos se suman en "Otros"


def _plural(n, uno, varios):
    return "%d %s" % (n, uno if n == 1 else varios)


def resumen_de_filtros(c):
    """La linea del embudo (REQ-020 CAMBIO-04): extensiones y, si los hay, tamano y fecha."""
    partes = []
    if c.todas_las_extensiones or not (c.incluir or c.excluir):
        partes.append("Todas las extensiones de archivo")
    else:
        partes += (["Incluir: %s" % c.incluir] * bool(c.incluir)
                   + ["Excluir: %s" % c.excluir] * bool(c.excluir))
    if not c.cualquier_tamano and (c.minimo or c.maximo):
        partes.append("Tamaño: %s - %s" % (
            "%s %s" % (c.minimo, c.unidad_minimo) if c.minimo else "0",
            "%s %s" % (c.maximo, c.unidad_maximo) if c.maximo else "sin límite"))
    if not c.cualquier_fecha:
        partes.append("Modificado: %s - %s" % (c.desde, c.hasta))
    return " · ".join(partes)


def reloj(segundos):
    """"Ninguna" si no llega a un segundo; si no, hh:mm:ss."""
    if segundos < 1:
        return "Ninguna"
    s = int(segundos)
    return "%02d:%02d:%02d" % (s // 3600, s // 60 % 60, s % 60)


def sectores_de_tipos(resultado):
    """(nombre, valor en texto, valor, color) por tipo de archivo, de mayor a menor."""
    tipos = resultado.tipos()
    sectores = [(extension or ".", formato.tamano(n), n, tema.CHART_SERIES[i])
                for i, (extension, n) in enumerate(tipos[:MAX_TIPOS])]
    resto = sum(n for _, n in tipos[MAX_TIPOS:])
    if resto:
        sectores.append(("Otros", formato.tamano(resto), resto, tema.CHART_OTHER))
    return sectores


def sectores_de_duplicados(resultado):
    datos = (("Archivos duplicados (copias)", resultado.copias, tema.CHART_COPIES),
             ("Archivos duplicados (originales)", resultado.originales, tema.CHART_ORIGINALS),
             ("Archivos restantes", resultado.restantes, tema.CHART_REMAINING))
    return [(nombre, str(n), n, color) for nombre, n, color in datos if n]


def csv_de_tipos(resultado):
    """Lo que copia "Copiar datos": una linea por tipo, con el tamano en bytes."""
    lineas = ["Tipo de archivo,Tamaño"] + ["%s,%d" % tipo for tipo in resultado.tipos()]
    return "\r\n".join(lineas) + "\r\n"


def _impedir_suspension(activo):
    if hasattr(ctypes, "windll"):
        continuo, sistema = 0x80000000, 0x00000001
        ctypes.windll.kernel32.SetThreadExecutionState(continuo | (sistema if activo else 0))


def _dibujo(nombre, color, lado=tema.LIST_ICON):
    et = QLabel()
    et.setPixmap(imagen(nombre, color, lado))
    et.setFixedSize(lado, lado)
    return et


class Linea(QWidget):
    """Icono y texto de una linea de resumen."""

    def __init__(self, nombre_icono, color, texto="", lado=22):
        super().__init__()
        self._color, self._lado = color, lado
        self._icono = _dibujo(nombre_icono, color, lado)
        self._texto = QLabel(texto)
        self._texto.setWordWrap(True)
        fila = QHBoxLayout(self)
        fila.setContentsMargins(0, 0, 0, 0)
        fila.setSpacing(8)
        fila.addWidget(self._icono)
        fila.addWidget(self._texto, 1)

    def texto(self):
        return self._texto.text()

    def fijar(self, texto, nombre_icono=None, color=None):
        self._texto.setText(texto)
        if nombre_icono:
            self._icono.setPixmap(imagen(nombre_icono, color or self._color, self._lado))


class BarraFase(QProgressBar):
    """Barra fina de una fase."""


class Fase(QWidget):
    """Una fase del analisis: icono, nombre, barra y contador "hecho / total"."""

    def __init__(self, nombre):
        super().__init__()
        self.setFixedHeight(tema.PHASE_ROW_HEIGHT)
        dibujo = ("folder" if nombre == analisis.CONSTRUYENDO
                  else "fingerprint" if nombre.startswith("Calculando") else "files")
        self.nombre = QLabel(nombre)
        self.barra = BarraFase()
        self.barra.setTextVisible(False)
        self.barra.setRange(0, 1)
        self.contador = QLabel()
        self.contador.setObjectName("mono")
        self.contador.setMinimumWidth(56)
        self.contador.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        fila = QHBoxLayout(self)
        fila.setContentsMargins(0, 0, 0, 0)
        fila.setSpacing(6)
        fila.addWidget(_dibujo(dibujo, tema.TEXT_SECONDARY))
        fila.addWidget(self.nombre)
        fila.addWidget(self.barra, 1)
        fila.addWidget(self.contador)

    def avance(self, hecho, total):
        if total is not None:
            self.barra.setRange(0, max(total, 1))
            self.barra.setValue(hecho if total else 1)
            self.contador.setText("%d / %d" % (hecho, total))

    def terminar(self, atenuada=True):
        """Barra llena; atenuada salvo la fase que lleva la nota de omitidos."""
        if self.contador.text() == "":
            self.barra.setValue(self.barra.maximum())
        self.setStyleSheet("QLabel { color: %s; } BarraFase::chunk { background: %s; }"
                           % (tema.TEXT_SECONDARY, tema.STATE_PROGRESS_DONE)
                           if atenuada else "")


class PestanaGrafico(QPushButton):
    def __init__(self, texto):
        super().__init__(texto)
        self.setCheckable(True)
        self.setIcon(icono("chart-pie", tema.ICON_RED, 20))
        self.setIconSize(QSize(20, 20))
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)


class Grafico(QWidget):
    """Circular a la izquierda y leyenda arriba a la derecha; se dibuja a mano."""

    def __init__(self):
        super().__init__()
        self.sectores = []
        self.setMinimumHeight(120)

    def fijar(self, sectores):
        self.sectores = sectores
        self.update()

    def paintEvent(self, evento):
        if not self.sectores:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        fuente = QFont(tema.FONT_MONOSPACE)
        fuente.setPixelSize(tema.FONT_TAB_SUBTITLE)
        p.setFont(fuente)
        largo = max(len(nombre) for nombre, *_ in self.sectores)
        textos = ["%s %s" % (nombre.ljust(largo), valor) for nombre, valor, *_ in self.sectores]
        ancho = max(QFontMetrics(fuente).horizontalAdvance(t) for t in textos)
        x, y = self.width() - 20 - ancho - 20, 32
        for texto, (_, _, _, color) in zip(textos, self.sectores):
            p.fillRect(x, y, 16, 16, QColor(color))
            p.setPen(QColor(tema.TEXT_PRIMARY))
            p.drawText(x + 20, y, ancho, 16, Qt.AlignmentFlag.AlignVCenter, texto)
            y += 20

        lado = min(tema.CHART_DIAMETER, self.height() - 40, x - 30)
        if lado < 40:
            return
        circulo = QRectF(10, 30, lado, lado)
        total = sum(valor for _, _, valor, _ in self.sectores)
        p.setPen(Qt.PenStyle.NoPen)
        acumulado = 0
        for _, _, valor, color in self.sectores:
            p.setBrush(QColor(color))
            if valor == total:
                p.drawEllipse(circulo)
                break
            # desde las tres en punto y en el sentido del reloj; Qt mide en 1/16 de grado
            desde = round(acumulado / total * 5760)
            hasta = round((acumulado + valor) / total * 5760)
            p.drawPie(circulo, -desde, desde - hasta)
            acumulado += valor


class _Trabajo(QThread):
    avance = Signal(int, str, object, object)
    listado = Signal(object)
    terminado = Signal(object)

    def __init__(self, lista, metodo, control, ordenes=(), carpetas=False, criterios=None):
        super().__init__()
        self._lista, self._metodo, self._control = lista, metodo, control
        self._ordenes, self._carpetas, self._criterios = ordenes, carpetas, criterios

    def run(self):
        resultado = None
        try:
            resultado = analisis.analizar(self._lista, self._metodo, self.avance.emit,
                                          self._control, self.listado.emit, self._ordenes,
                                          self._carpetas, self._criterios)
        finally:        # pase lo que pase, la pagina sale del estado "buscando"
            self.terminado.emit(resultado)


class Buscando(QWidget):
    """`estado` es None, "buscando" o "pausa"; `resultado`, el del ultimo analisis."""

    cambio = Signal()       # cambio el estado o hay resultado nuevo

    def __init__(self, criterios, ubicacion, carpeta_ajustes=None):
        super().__init__()
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._criterios, self._ubicacion, self._carpeta = criterios, ubicacion, carpeta_ajustes
        self.estado = None
        self.resultado = None
        self._listado = None
        self._hilo = None
        self._control = None
        self._segundos = 0
        self._fases = []
        self.avisos = []
        self.sin_condicion = False      # "Ignorar contenido" sin criterios (REQ-020 D-04)
        self._reloj = QTimer(self)
        self._reloj.timeout.connect(self._tic)

        izquierda = QVBoxLayout()
        izquierda.setSpacing(6)
        izquierda.addWidget(self._recuadro())
        self._caja_avisos = QVBoxLayout()
        self._caja_avisos.setSpacing(4)
        izquierda.addLayout(self._caja_avisos)
        izquierda.addSpacing(20)
        izquierda.addLayout(self._zona_grafico(), 1)
        derecha = QVBoxLayout()
        derecha.setSpacing(10)
        for caja, estira in self._cajas_de_resultado():
            derecha.addWidget(caja, estira)
        pagina = QHBoxLayout(self)
        pagina.setContentsMargins(tema.SEARCH_PAGE_MARGIN, 18, tema.SEARCH_PAGE_MARGIN, 16)
        pagina.setSpacing(14)
        pagina.addLayout(izquierda, 1)
        pagina.addLayout(derecha, 1)

        self.actualizar()
        self._pintar_grafico()

    # ---- columna izquierda ----

    def _recuadro(self):
        cabecera = Cabecera("Modo Regular", "play", tema.BRAND_SECONDARY,
                            tema.PAGE_HEADER_HEIGHT)
        cabecera.layout().insertWidget(1, _dibujo("fingerprint", tema.TEXT_ON_BRAND, 24))
        self.linea_rutas = Linea("folder", tema.ICON_BLUE)
        self._unidades = QVBoxLayout()
        self._unidades.setContentsMargins(46, 0, 0, 0)
        self._unidades.setSpacing(4)
        self.linea_metodo = Linea("fingerprint", tema.TEXT_SECONDARY)
        self.linea_filtro = linea_filtro = Linea("funnel", tema.ICON_BLUE,
                                                 "Todas las extensiones de archivo")
        separador = QFrame()
        separador.setObjectName("separador")
        separador.setFixedHeight(1)

        self.carpetas = QCheckBox("Buscar carpetas duplicadas")
        self.carpetas.setChecked(True)          # REQ-019; no se recuerda
        self.impedir = QCheckBox("Impedir que Windows entre en suspensión durante el análisis")
        self.ir_a_resultados = QCheckBox("Ir a la pestaña de resultados al finalizar")
        datos = ajustes.leer(self._carpeta)
        self.impedir.setChecked(datos.get("impedir_suspension") is True)
        self.ir_a_resultados.setChecked(datos.get("ir_a_resultados") is True)
        self.impedir.toggled.connect(self._guardar)
        self.ir_a_resultados.toggled.connect(self._guardar)

        self.boton_analizar = BotonPrincipal("Analizar ahora")
        self.boton_analizar.setIcon(icono("play", tema.ICON_GREEN_DARK, 24))
        self.boton_analizar.clicked.connect(self.analizar)
        self.boton_pausa = BotonPrincipal()
        self.boton_pausa.setFixedWidth(44)
        self.boton_pausa.clicked.connect(self.pausar)
        self.boton_cancelar = BotonPrincipal("Cancelar")
        self.boton_cancelar.setIcon(icono("x", tema.ICON_RED, 24))
        self.boton_cancelar.clicked.connect(self.cancelar)
        ayuda = BotonPrincipal("?")
        ayuda.setFixedWidth(36)
        botones = QHBoxLayout()
        botones.setSpacing(12)
        botones.addStretch()
        for boton in (self.boton_analizar, self.boton_pausa, self.boton_cancelar, ayuda):
            boton.setIconSize(QSize(24, 24))
            botones.addWidget(boton)
        botones.addStretch()

        recuadro = QFrame()
        recuadro.setObjectName("caja")
        caja = QVBoxLayout(recuadro)
        caja.setContentsMargins(9, 9, 9, 24)
        caja.setSpacing(8)
        caja.addWidget(cabecera)
        for w in (self.linea_rutas, self.linea_metodo, linea_filtro):
            caja.addWidget(w)
            if w is self.linea_rutas:
                caja.addLayout(self._unidades)
        caja.addWidget(separador)
        for casilla in (self.carpetas, self.impedir, self.ir_a_resultados):
            caja.addWidget(casilla)
        caja.addSpacing(8)
        caja.addLayout(botones)
        return recuadro

    def _zona_grafico(self):
        self.pestana_tipo = PestanaGrafico("Tipo de archivo")
        self.pestana_duplicados = PestanaGrafico("Archivos duplicados")
        self.pestana_tipo.setChecked(True)
        grupo = QButtonGroup(self)
        pestanas = QHBoxLayout()
        pestanas.setSpacing(4)
        for pestana in (self.pestana_tipo, self.pestana_duplicados):
            grupo.addButton(pestana)
            pestanas.addWidget(pestana)
        pestanas.addStretch()
        grupo.buttonToggled.connect(lambda boton, activa: activa and self._pintar_grafico())

        self.grafico = Grafico()
        self.copiar = QPushButton("Copiar datos")
        self.copiar.setObjectName("enlace")
        self.copiar.setCursor(Qt.CursorShape.PointingHandCursor)
        self.copiar.clicked.connect(self.copiar_datos)
        self._lienzo = QFrame()
        self._lienzo.setObjectName("lienzo")
        caja = QVBoxLayout(self._lienzo)
        caja.setContentsMargins(1, 1, 6, 2)
        caja.setSpacing(0)
        caja.addWidget(self.grafico, 1)
        caja.addWidget(self.copiar, 0, Qt.AlignmentFlag.AlignRight)
        zona = QVBoxLayout()
        zona.setSpacing(0)
        zona.addLayout(pestanas)
        zona.addWidget(self._lienzo, 1)
        return zona

    # ---- columna derecha ----

    def _cajas_de_resultado(self):
        self.cabecera = Cabecera("", "settings", tema.BRAND_SECONDARY, tema.PAGE_HEADER_HEIGHT)
        self.lineas = [Linea("search", tema.TEXT_SECONDARY), Linea("layout-grid", tema.ICON_BLUE),
                       Linea("files", tema.ICON_GREEN), Linea("folders", tema.ICON_GREEN),
                       Linea("info", tema.ICON_BLUE)]
        resumen = QFrame()
        caja = QVBoxLayout(resumen)
        caja.setContentsMargins(9, 9, 9, 9)
        caja.setSpacing(6)
        caja.addWidget(self.cabecera)
        for linea in self.lineas:
            caja.addWidget(linea)
        caja.addStretch()
        resumen.setMinimumHeight(96)

        rotulo = QLabel("Tiempo total empleado:")
        rotulo.setObjectName("tiempo")
        self.tiempo = QLabel()
        self.tiempo.setObjectName("valorTiempo")
        tiempo = QFrame()
        tiempo.setFixedHeight(38)
        fila = QHBoxLayout(tiempo)
        fila.setContentsMargins(12, 0, 12, 0)
        fila.setSpacing(8)
        fila.addWidget(_dibujo("clock", tema.TEXT_SECONDARY, 22))
        fila.addWidget(rotulo)
        fila.addSpacing(8)
        fila.addWidget(self.tiempo)
        fila.addStretch()

        self.nota_omitidos = Linea("info", tema.ICON_BLUE, OMITIDOS, 18)
        self.nota_omitidos.setContentsMargins(22, 0, 0, 0)
        fases = QFrame()
        self._lista_fases = QVBoxLayout(fases)
        self._lista_fases.setContentsMargins(12, 8, 12, 8)
        self._lista_fases.setSpacing(0)
        self._lista_fases.addWidget(self.nota_omitidos)
        self._lista_fases.addStretch()

        self._cajas = (resumen, tiempo, fases)
        self._contenido = (self.cabecera, *self.lineas, *tiempo.findChildren(QLabel),
                           self.nota_omitidos)
        for caja in self._cajas:        # vacias y grises hasta el primer analisis
            caja.setObjectName("caja")
            caja.setStyleSheet("#caja { background: %s; }" % tema.BACKGROUND_PANEL_MUTED)
        for w in self._contenido:
            w.hide()
        return (resumen, 0), (tiempo, 0), (fases, 1)

    # ---- resumen y avisos ----

    def showEvent(self, evento):
        super().showEvent(evento)
        self.actualizar()

    def actualizar(self):
        """Resumen y avisos segun el metodo y las rutas de este momento."""
        incluidas = [r for r in self._ubicacion.rutas if r.incluida]
        c = self._criterios.criterios()
        self.linea_metodo.fijar("Modo Regular (Ignorar contenido)" if c.ignorar_contenido
                                else "Modo Regular: Contenido exacto <i>(%s)</i>"
                                % self._criterios.metodo.currentText())
        self.linea_filtro.fijar(resumen_de_filtros(c))
        if incluidas:
            self.linea_rutas.fijar(
                "1 carpeta de inicio en la siguiente unidad:" if len(incluidas) == 1
                else "%d carpetas de inicio en las siguientes unidades:" % len(incluidas),
                "folder")
            self.avisos = [RUTA_NO_VALIDA % (r.ruta.rstrip("\\") + "\\")
                           for r in incluidas if not os.path.isdir(r.ruta)]
        else:
            self.linea_rutas.fijar("Por favor, seleccione una carpeta", "info")
            self.avisos = [SIN_RUTAS]
        self.sin_condicion = c.ignorar_contenido and not c.condiciones()       # D-04
        self.unidades = sorted({rutas.unidad(r.ruta) for r in incluidas})
        self._rehacer(self._unidades, [self._fila_unidad(u) for u in self.unidades])
        self._rehacer(self._caja_avisos,
                      [self._aviso(texto, bool(incluidas)) for texto in self.avisos]
                      + [self._aviso(criterios.SIN_CONDICION, True)] * self.sin_condicion)
        self._botones()

    @staticmethod
    def _rehacer(caja, hijos):
        while caja.count():
            viejo = caja.takeAt(0).widget()
            viejo.hide()
            viejo.deleteLater()
        for hijo in hijos:
            caja.addWidget(hijo)

    @staticmethod
    def _fila_unidad(unidad):
        info = QStorageInfo(unidad)
        con_nombre = info.isValid() and info.isReady() and info.name()
        nombre = QLabel("%s (%s)" % (info.name(), unidad[:-1]) if con_nombre else unidad)
        nombre.setObjectName("unidadResumen")
        fila = QWidget()
        caja = QHBoxLayout(fila)
        caja.setContentsMargins(0, 0, 0, 0)
        caja.setSpacing(6)
        caja.addWidget(_dibujo("monitor", tema.ICON_BLUE))
        caja.addWidget(nombre, 1)
        return fila

    @staticmethod
    def _aviso(texto, de_ruta):
        aviso = QFrame()
        aviso.setObjectName("aviso")
        caja = QHBoxLayout(aviso)
        caja.setContentsMargins(12, 8, 12, 8)
        caja.addWidget(Linea("triangle-alert", tema.ICON_ORANGE, texto, 18) if de_ruta
                       else Linea("info", tema.ICON_BLUE, texto, 18))
        return aviso

    def _botones(self):
        hay_rutas = any(r.incluida for r in self._ubicacion.rutas)
        self.boton_analizar.setEnabled(hay_rutas and self.estado is None
                                       and not self.sin_condicion)
        self.carpetas.setEnabled(self.estado is None)
        self.boton_pausa.setEnabled(self.estado is not None)
        self.boton_cancelar.setEnabled(self.estado is not None)
        if self.estado == "pausa":      # el boton de pausa pasa a reanudar
            self.boton_pausa.setIcon(icono("play", tema.ICON_GREEN_DARK, 24))
        else:
            self.boton_pausa.setIcon(icono("pause", tema.TEXT_SECONDARY, 24))

    def _guardar(self):
        datos = ajustes.leer(self._carpeta)
        datos["impedir_suspension"] = self.impedir.isChecked()
        datos["ir_a_resultados"] = self.ir_a_resultados.isChecked()
        ajustes.guardar(datos, self._carpeta)

    # ---- analisis ----

    def analizar(self):
        """Lanza el analisis en su hilo; el resultado anterior se descarta."""
        self.actualizar()
        if not self.boton_analizar.isEnabled():
            return
        self.resultado = self._listado = None
        self._segundos = 0
        self._vuelve_a_duplicados = self.pestana_duplicados.isChecked()
        for fase in self._fases:
            fase.hide()
            fase.deleteLater()
        self._fases = []
        for caja in self._cajas:
            caja.setStyleSheet("")
        for w in self._contenido:
            w.setVisible(w not in self.lineas and w is not self.nota_omitidos)
        self.cabecera.fijar("Buscando", "settings", tema.BRAND_SECONDARY)
        self.tiempo.setText(reloj(0))
        self._pintar_grafico()
        if self.impedir.isChecked():
            _impedir_suspension(True)
        self._control = analisis.Control()
        ordenes = rutas.ordenes_de_ajustes(
            ajustes.leer(self._carpeta).get("carpetas_protegidas"))
        self._hilo = _Trabajo([dataclasses.replace(r) for r in self._ubicacion.rutas],
                              self._criterios.metodo.currentText(), self._control, ordenes,
                              self.carpetas.isChecked(), self._criterios.criterios())
        self._hilo.avance.connect(self._al_avanzar)
        self._hilo.listado.connect(self._al_listar)
        self._hilo.terminado.connect(self._al_terminar)
        self._reloj.start(1000)
        self._fijar_estado("buscando")
        self._hilo.start()

    def pausar(self):
        """Pausa o, si ya estaba en pausa, reanuda."""
        if self.estado == "buscando":
            self._control.pausar()
            self._reloj.stop()
            self.cabecera.fijar("Buscando - En pausa", "settings", tema.BRAND_SECONDARY)
            self._fijar_estado("pausa")
        elif self.estado == "pausa":
            self._control.reanudar()
            self._reloj.start(1000)
            self.cabecera.fijar("Buscando", "settings", tema.BRAND_SECONDARY)
            self._fijar_estado("buscando")

    def cancelar(self):
        """Pide parar; el estado cambia cuando el hilo se detiene de verdad."""
        if self.estado:
            self._control.cancelar()
            self.cabecera.fijar(self.cabecera.titulo(), "x", tema.STATE_CANCELLED)
            self.boton_pausa.setEnabled(False)
            self.boton_cancelar.setEnabled(False)

    def detener(self):
        """Al cerrar la ventana: cancela y espera al hilo."""
        if self._hilo is not None:
            self._control.cancelar()
            self._hilo.wait()

    def _fijar_estado(self, estado):
        self.estado = estado
        self._botones()
        self.cambio.emit()

    def _tic(self):
        self._segundos += 1
        self.tiempo.setText(reloj(self._segundos))

    def _al_avanzar(self, indice, nombre, hecho, total):
        if indice == len(self._fases):      # fase nueva: se apila arriba
            if self._fases:
                self._fases[-1].terminar()
            self._fases.append(Fase(nombre))
            self._lista_fases.insertWidget(0, self._fases[-1])
        self._fases[indice].avance(hecho, total)

    def _al_listar(self, recuento):
        self._listado = recuento
        self.lineas[0].fijar("%d archivo(s) analizados en %d carpeta(s) (%s)" % (
            recuento.archivos, recuento.carpetas, formato.tamano(recuento.bytes)))
        self.lineas[0].show()
        self._pintar_grafico()

    def _al_terminar(self, resultado):
        self._reloj.stop()
        self._hilo.wait()
        self._hilo = None
        _impedir_suspension(False)
        omitidos = resultado is not None and bool(resultado.omitidos)
        for i, fase in enumerate(self._fases):
            fase.terminar(atenuada=not (omitidos and i == 0))
        if resultado is None:
            self.cabecera.fijar("Búsqueda cancelada", "x", tema.STATE_CANCELLED)
        else:
            self.resultado = resultado
            self._segundos = int(resultado.segundos)
            self.tiempo.setText(reloj(self._segundos))
            self.cabecera.fijar("Análisis terminado", "check", tema.BRAND_SECONDARY)
            textos = (
                _plural(len(resultado.grupos), "grupo de duplicados", "grupos de duplicados"),
                "%s (%s)" % (_plural(resultado.en_grupos, "archivo tiene duplicados",
                                     "archivos tienen duplicados"),
                             formato.tamano(resultado.bytes_en_grupos)),
                "%s (%s)" % (_plural(len(resultado.grupos_carpetas), "grupo de carpetas",
                                     "grupos de carpetas"),
                             formato.tamano(sum(carpetas.tamano(g)
                                                for g in resultado.grupos_carpetas))),
                SIGUIENTE_PASO if resultado.grupos else SIN_DUPLICADOS)
            for linea, texto in zip(self.lineas[1:], textos):
                linea.fijar(texto)
                linea.show()
            self.nota_omitidos.setVisible(omitidos)
        self._pintar_grafico()
        if resultado is not None and self._vuelve_a_duplicados:
            self.pestana_duplicados.setChecked(True)
        self._fijar_estado(None)

    # ---- graficos ----

    def _pintar_grafico(self):
        datos = self.resultado or self._listado
        self.pestana_tipo.setEnabled(datos is not None)
        self.pestana_duplicados.setEnabled(self.resultado is not None)
        if self.resultado is None:
            self.pestana_tipo.setChecked(True)
        de_tipos = self.pestana_tipo.isChecked()
        self.copiar.setVisible(de_tipos)
        self.copiar.setEnabled(datos is not None)
        self._lienzo.setStyleSheet("" if datos is not None else
                                   "#lienzo { background: %s; }" % tema.BACKGROUND_SURFACE)
        self.grafico.fijar([] if datos is None else sectores_de_tipos(datos) if de_tipos
                           else sectores_de_duplicados(datos))

    def copiar_datos(self):
        datos = self.resultado or self._listado
        if datos is not None:
            QApplication.clipboard().setText(csv_de_tipos(datos))
