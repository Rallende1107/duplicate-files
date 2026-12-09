"""Ventana principal: banda de pestanas y paginas apiladas (REQ-003, REQ-005 a REQ-007, REQ-014,
REQ-019).

Cada pagina llega con su REQ; las que faltan estan vacias.
"""

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QFontMetrics, QIcon
from PySide6.QtWidgets import (QButtonGroup, QFrame, QHBoxLayout, QLabel, QMainWindow,
                               QPushButton, QStackedWidget, QVBoxLayout, QWidget)

from gui import tema
from gui.buscando import Buscando
from gui.carpetas import Carpetas, grupos_de_carpetas
from gui.componentes import imagen
from gui.criterios import Criterios
from gui.duplicados import Duplicados
from gui.eliminar import Eliminar
from gui.ubicacion import Ubicacion
from main import __app_name__

ICONO = Path(__file__).resolve().parent.parent / "assets" / "app.ico"
MINIMO = (1100, 700)

# clave, titulo, subtitulo, icono, color
PESTANAS = (
    ("inicio", "Inicio", "", "house", tema.ICON_ORANGE),
    ("criterios", "Criterios de análisis", "Qué encontrar", "search", tema.ICON_BLUE),
    ("ubicacion", "Ubicación de búsqueda", "Dónde mirar", "folder", tema.ICON_BLUE),
    ("analizar", "Analizar ahora", "Modo Regular", "play", tema.ICON_GREEN_DARK),
    ("archivos", "Archivos duplicados", "", "files", tema.ICON_GREEN),
    ("carpetas", "Carpetas duplicadas", "", "folders", tema.ICON_GREEN),
    ("eliminar", "Eliminar archivo", "", "trash", tema.ICON_RED),
    ("herramientas", "Herramientas", "", "briefcase-business", tema.ICON_BLUE),
    ("opciones", "Opciones", "", "settings", tema.ICON_ORANGE),
)
SOLO_CON_RESULTADOS = {"archivos", "carpetas", "eliminar"}
# sin resultados solo Inicio va sin texto; con resultados, tambien estas
SOLO_ICONO_CON_RESULTADOS = {"inicio", "analizar", "eliminar", "herramientas", "opciones"}
SOLO_ICONO_ANALIZANDO = {"inicio", "herramientas", "opciones"}
# icono y titulo de la pestana de analisis segun el estado de Buscando
CARA_DE_ANALIZAR = {None: ("play", "Analizar ahora"), "buscando": ("settings", "Buscando"),
                    "pausa": ("pause", "En pausa")}
RECUENTOS = {"archivos", "carpetas"}        # su subtitulo va centrado

_MARGEN = 10        # a cada lado del contenido de una pestana con texto
_HUECO = 7          # entre el icono y el texto


def _fuente(px):
    f = QFont(tema.FONT_BASE)
    f.setPixelSize(px)
    return f


class Pestana(QPushButton):
    """Pestana principal: icono y, si no esta compacta, titulo y subtitulo."""

    def __init__(self, titulo, subtitulo, nombre_icono, color):
        super().__init__()
        self.titulo = titulo
        self.setCheckable(True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._color = color
        self._icono = QLabel()
        self._icono.setPixmap(imagen(nombre_icono, color, tema.MAIN_TAB_ICON, 1.2))
        self._icono.setFixedSize(tema.MAIN_TAB_ICON, tema.MAIN_TAB_ICON)
        self._titulo = QLabel(titulo)
        self._titulo.setFont(_fuente(tema.FONT_TAB_TITLE))
        self._subtitulo = QLabel()
        self._subtitulo.setFont(_fuente(tema.FONT_TAB_SUBTITLE))
        self._texto = QWidget()
        columna = QVBoxLayout(self._texto)
        columna.setContentsMargins(0, 0, 0, 0)
        columna.setSpacing(0)
        columna.addStretch()
        columna.addWidget(self._titulo)
        columna.addWidget(self._subtitulo)
        columna.addStretch()
        fila = QHBoxLayout(self)
        fila.setContentsMargins(0, 0, 0, 0)
        fila.setSpacing(_HUECO)
        fila.addStretch()
        fila.addWidget(self._icono)
        fila.addWidget(self._texto)
        fila.addStretch()
        self._compacta = False
        self.toggled.connect(self._ajustar)
        self.fijar_subtitulo(subtitulo)

    def subtitulo(self):
        return self._subtitulo.text()

    def fijar_subtitulo(self, texto, centrado=False):
        self._subtitulo.setText(texto)
        self._subtitulo.setVisible(bool(texto))
        self._subtitulo.setAlignment(Qt.AlignmentFlag.AlignHCenter if centrado
                                     else Qt.AlignmentFlag.AlignLeft)
        self._ajustar()

    def fijar_cara(self, nombre_icono, titulo, cursiva=False):
        """Otro icono y otro titulo: la pestana de analisis mientras se busca (REQ-006)."""
        self.titulo = titulo
        self._icono.setPixmap(imagen(nombre_icono, self._color, tema.MAIN_TAB_ICON, 1.2))
        fuente = self._titulo.font()
        fuente.setItalic(cursiva)
        self._titulo.setFont(fuente)
        self._titulo.setText(titulo)
        self.compactar(self._compacta)

    def compacta(self):
        return self._compacta

    def compactar(self, compacta):
        self._compacta = compacta
        self._texto.setVisible(not compacta)
        self.setToolTip(self.titulo if compacta else "")
        self._ajustar()

    def ancho_con_texto(self):
        texto = max(QFontMetrics(e.font()).horizontalAdvance(e.text())
                    for e in (self._titulo, self._subtitulo))
        return _MARGEN + tema.MAIN_TAB_ICON + _HUECO + texto + _MARGEN

    def _ajustar(self):
        extra = tema.MAIN_TAB_ACTIVE_EXTRA if self.isChecked() else 0
        self.setFixedSize(tema.MAIN_TAB_ICON_ONLY_WIDTH if self._compacta
                          else self.ancho_con_texto(), tema.MAIN_TAB_HEIGHT + extra)


class Ventana(QMainWindow):
    def __init__(self, carpeta_ajustes=None):
        super().__init__()
        self.setWindowTitle(__app_name__)
        self.setWindowIcon(QIcon(str(ICONO)))
        # el minimo no puede pasar de la pantalla (escalado de Windows alto)
        pantalla = self.screen().availableGeometry()
        self.setMinimumSize(min(MINIMO[0], pantalla.width()),
                            min(MINIMO[1], pantalla.height()))

        marco = QFrame()
        marco.setObjectName("marco")
        marco.setStyleSheet("#marco { background: %s; }" % tema.CHROME_FRAME)
        caja = QVBoxLayout(marco)
        caja.setContentsMargins(tema.FRAME, 0, tema.FRAME, tema.FRAME)
        caja.setSpacing(0)
        banda = QHBoxLayout()
        banda.setContentsMargins(0, 0, 0, 0)
        banda.setSpacing(tema.TAB_GAP)
        self._pila = QStackedWidget()
        self._pila.setAutoFillBackground(True)
        self._grupo = QButtonGroup(self)
        self.pestanas = {}
        self.criterios = Criterios(carpeta_ajustes)
        self.ubicacion = Ubicacion(carpeta_ajustes)
        self.buscando = Buscando(self.criterios, self.ubicacion, carpeta_ajustes)
        self.buscando.cambio.connect(self._al_cambiar_el_analisis)
        self.duplicados = Duplicados(carpeta_ajustes)
        self.duplicados.lista_cambiada.connect(self._al_cambiar_la_lista)
        self.eliminar = Eliminar(carpeta_ajustes)
        self.eliminar.eliminados.connect(self.duplicados.quitar)
        self.eliminar.renombrados.connect(self.duplicados.renombrados)
        self.duplicados.modelo.marcas.connect(self.eliminar.actualizar)
        self.carpetas = Carpetas(carpeta_ajustes)       # marcas compartidas (REQ-019 D-04)
        self.carpetas.cambio.connect(self.duplicados.modelo.marcas_cambiadas)
        self.duplicados.modelo.marcas.connect(self.carpetas.refrescar)
        self.eliminar.renombrados.connect(lambda _: self._al_cambiar_la_lista())
        paginas = {"criterios": self.criterios, "ubicacion": self.ubicacion,
                   "analizar": self.buscando, "archivos": self.duplicados,
                   "carpetas": self.carpetas, "eliminar": self.eliminar}
        for i, (clave, titulo, subtitulo, nombre_icono, color) in enumerate(PESTANAS):
            p = Pestana(titulo, subtitulo, nombre_icono, color)
            self.pestanas[clave] = p
            self._grupo.addButton(p, i)
            banda.addWidget(p, 0, Qt.AlignmentFlag.AlignBottom)
            self._pila.addWidget(paginas.get(clave) or QWidget())
        banda.addStretch()
        self._grupo.idToggled.connect(
            lambda i, activa: activa and self._pila.setCurrentIndex(i))
        fila = QWidget()
        fila.setFixedHeight(tema.TAB_STRIP_HEIGHT)
        fila.setLayout(banda)
        caja.addWidget(fila)
        caja.addWidget(self._pila, 1)
        self.setCentralWidget(marco)

        self._archivos = 0
        self._analisis = None
        self.pestanas["inicio"].setChecked(True)
        self.fijar_recuentos(0, 0)

    def fijar_recuentos(self, archivos, grupos_carpetas):
        """Con 0 archivos duplicados, banda sin resultados; con mas, las de resultados.

        "Carpetas duplicadas" solo se muestra si hay algun grupo de carpetas (REQ-006).
        """
        self._archivos = archivos
        self.pestanas["archivos"].fijar_subtitulo("%d archivos" % archivos, True)
        self.pestanas["carpetas"].fijar_subtitulo(grupos_de_carpetas(grupos_carpetas), True)
        for clave in SOLO_CON_RESULTADOS:
            self.pestanas[clave].setVisible(archivos > 0)
        self.pestanas["carpetas"].setVisible(archivos > 0 and grupos_carpetas > 0)
        if self._grupo.checkedButton().isHidden():
            self.pestanas["analizar"].setChecked(True)
        self._acomodar()

    def fijar_analisis(self, estado):
        """Banda durante un analisis ("buscando" o "pausa"); None al terminar (REQ-006)."""
        self._analisis = estado
        nombre_icono, titulo = CARA_DE_ANALIZAR[estado]
        self.pestanas["analizar"].fijar_cara(nombre_icono, titulo, estado == "pausa")
        self.pestanas["herramientas"].setEnabled(estado is None)
        if estado:                  # al empezar se descarta el resultado anterior
            self.fijar_recuentos(0, 0)
        else:
            self._acomodar()

    def _al_cambiar_el_analisis(self):
        pagina = self.buscando
        self.fijar_analisis(pagina.estado)
        if pagina.estado is None:
            archivos = pagina.resultado.en_grupos if pagina.resultado else 0
            self.duplicados.fijar(pagina.resultado)
            self.carpetas.fijar(pagina.resultado)
            self.eliminar.fijar(pagina.resultado)
            self.fijar_recuentos(archivos, len(self.carpetas.grupos()))
            if archivos and pagina.ir_a_resultados.isChecked():
                self.pestanas["archivos"].setChecked(True)

    def _al_cambiar_la_lista(self):
        """Se quitaron (REQ-009) o renombraron filas: cambian los recuentos y los grupos de
        carpetas (REQ-019)."""
        resultado = self.duplicados.modelo.resultado
        self.carpetas.recalcular()
        self.eliminar.actualizar()
        self.fijar_recuentos(resultado.en_grupos if resultado else 0,
                             len(self.carpetas.grupos()))

    def closeEvent(self, evento):
        self.buscando.detener()         # un analisis en marcha se cancela antes de cerrar
        self.eliminar.detener()
        super().closeEvent(evento)

    def _acomodar(self, ancho=None):
        """Las pestanas de texto pasan a solo icono si la banda no cabe en `ancho`."""
        if ancho is None:
            ancho = self.width() - 2 * tema.FRAME
        solo_icono = (SOLO_ICONO_ANALIZANDO if self._analisis
                      else SOLO_ICONO_CON_RESULTADOS if self._archivos else {"inicio"})
        visibles = [p for p in self.pestanas.values() if not p.isHidden()]
        for todas in (False, True):
            for clave, p in self.pestanas.items():
                p.compactar(todas or clave in solo_icono)
            if (sum(p.width() for p in visibles)
                    + tema.TAB_GAP * (len(visibles) - 1)) <= ancho:
                break

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        self._acomodar()
