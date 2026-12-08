"""Menu Filtros y dialogo de rango (REQ-010): SPEC 5.2 y 12.15, capturas 08c, 17p a 17r, 19a, 19e.

Aqui solo se arma el menu y se recogen los rangos; que filas pasan lo decide core.filtros y el
estado de los filtros lo guarda la pagina (gui.duplicados).
"""

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QHBoxLayout, QLabel, QMenu,
                               QPushButton, QSpinBox, QToolButton, QVBoxLayout, QWidget,
                               QWidgetAction)

from core import filtros as f
from gui import tema
from gui.componentes import icono

MARCAS = (
    ("Marcado", f.MARCADO),
    ("No Marcado", f.NO_MARCADO),
    ("El Grupo tiene marcas", f.GRUPO_CON_MARCAS),
    ("El Grupo no tiene marcas", f.GRUPO_SIN_MARCAS),
    ("El grupo tiene algunos pero no todos marcados", f.GRUPO_ALGUNOS),
    ("El Grupo tiene todo Marcado", f.GRUPO_TODOS),
    ("Protegido", f.PROTEGIDO),
)
UNIDADES = ("B", "KB", "MB", "GB", "TB")
# campo de core.filtros.Filtros -> rango por defecto de DCP; en ajustes.json, "filtro_<campo>"
RANGOS = {
    "grupos_archivos": [3, 100],
    "grupos_tamano": [10, "MB", 100, "GB"],
    "tamano_archivo": [100, "MB", 100, "GB"],
}
LIMPIAR = "Limpiar otros filtros"


def _valido(campo, valor):
    defecto = RANGOS[campo]
    if not isinstance(valor, list) or len(valor) != len(defecto):
        return False
    for v, d in zip(valor, defecto):
        if isinstance(d, str):
            if v not in UNIDADES:
                return False
        elif not isinstance(v, int) or isinstance(v, bool) or v < 0:
            return False
    return True


def rango_guardado(datos, campo):
    """El rango de ajustes.json; ausente o mal formado, el de DCP."""
    valor = datos.get("filtro_" + campo)
    return list(valor) if _valido(campo, valor) else list(RANGOS[campo])


def limites(campo, rango):
    """(minimo, maximo) en archivos o en bytes, como los usa core.filtros."""
    if campo == "grupos_archivos":
        return rango[0], rango[1]
    return (rango[0] * 1024 ** UNIDADES.index(rango[1]),
            rango[2] * 1024 ** UNIDADES.index(rango[3]))


def ordenado(campo, rango):
    """Si el minimo supera al maximo, se intercambian (D-07)."""
    minimo, maximo = limites(campo, rango)
    mitad = len(rango) // 2
    return list(rango) if minimo <= maximo else list(rango[mitad:]) + list(rango[:mitad])


def texto(campo, rango):
    if campo == "grupos_archivos":
        return "Grupos - Entre %d Y %d archivos" % tuple(rango)
    rotulo = "Grupos" if campo == "grupos_tamano" else "Tamaños del archivo"
    return "%s - Entre %d%s Y %d%s" % (rotulo, *rango)


def de_contexto(filtrado):
    """Los filtros del menu contextual que estan activos, como entradas: (texto, campo)."""
    lista = []
    if filtrado.ruta is not None:
        lista.append(("Ruta - " + filtrado.ruta[0].rstrip("\\") + "\\", "ruta"))
    if filtrado.grupo is not None:
        lista.append(("Grupo - %d" % filtrado.grupo, "grupo"))
    if filtrado.tipo is not None:
        lista.append(("Tipo de Archivo - " + filtrado.tipo, "tipo"))
    if filtrado.texto is not None:                  # 17o
        lista.append(('Filtrarlo: "%s"' % filtrado.texto[0], "texto"))
    return [(t.replace("&", "&&"), campo) for t, campo in lista]


def subindice(n):
    """El numero junto al embudo del boton ("₂ Filtros")."""
    return str(n).translate(str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉"))


class DialogoRango(QDialog):
    """"Filtros - Grupos" o "Filtros - Tamaños del archivo" (17p, 17q, 17r)."""

    def __init__(self, campo, rango, padre=None):
        super().__init__(padre)
        self.setWindowTitle("Filtros")
        self.setWindowIcon(icono("funnel"))
        titulo = QLabel("Filtros - " + ("Grupos" if campo.startswith("grupos")
                                        else "Tamaños del archivo"))
        titulo.setObjectName("titulo")
        titulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        fila = QHBoxLayout()
        fila.addStretch()
        fila.addWidget(QLabel("Entre"))
        self.campos = []
        con_unidad = campo != "grupos_archivos"
        partes = (rango[:2], rango[2:]) if con_unidad else ((rango[0],), (rango[1],))
        for i, parte in enumerate(partes):
            if i:
                fila.addWidget(QLabel("Y"))
            numero = QSpinBox()
            numero.setRange(0, 999999)
            numero.setValue(parte[0])
            fila.addWidget(numero)
            self.campos.append(numero)
            if con_unidad:
                unidad = QComboBox()
                unidad.addItems(UNIDADES)
                unidad.setCurrentText(parte[1])
                fila.addWidget(unidad)
                self.campos.append(unidad)
        if not con_unidad:
            fila.addWidget(QLabel("archivos"))
        fila.addStretch()
        self.ok = QPushButton("OK")
        self.ok.setDefault(True)
        self.ok.clicked.connect(self.accept)
        cancelar = QPushButton("Cancelar")
        cancelar.clicked.connect(self.reject)
        botones = QHBoxLayout()
        botones.addStretch()
        botones.addWidget(self.ok)
        botones.addWidget(cancelar)
        botones.addStretch()
        caja = QVBoxLayout(self)
        caja.setContentsMargins(24, 16, 24, 16)
        caja.setSpacing(14)
        caja.addWidget(titulo)
        caja.addLayout(fila)
        caja.addLayout(botones)

    def rango(self):
        return [c.value() if isinstance(c, QSpinBox) else c.currentText() for c in self.campos]


class MenuFiltros(QMenu):
    """El menu del boton Filtros (08c). Se arma cada vez que se abre, desde la pagina."""

    def __init__(self, pagina):
        super().__init__(pagina)
        self.setObjectName("menuFiltros")
        self.pagina = pagina
        self.rangos = {}                # campo -> casilla, para las pruebas
        self.aboutToShow.connect(self.armar)

    def mouseReleaseEvent(self, evento):
        """Al pulsar una casilla el menu sigue abierto (SPEC 12.15)."""
        accion = self.actionAt(evento.position().toPoint())
        if accion and accion.isEnabled() and accion.isCheckable() and accion.menu() is None:
            accion.trigger()
            return
        super().mouseReleaseEvent(evento)

    def _y_rearmar(self, hacer):
        """Hace el cambio y vuelve a armar el menu cuando termina la senal que lo pidio."""
        def h(*_):
            hacer()
            QTimer.singleShot(0, self.armar)
        return h

    def _casilla(self, menu, texto, marcada, hacer):
        accion = menu.addAction(texto)
        accion.setCheckable(True)
        accion.setChecked(marcada)
        accion.triggered.connect(self._y_rearmar(hacer))
        return accion

    def _rango(self, campo):
        p = self.pagina
        caja = QWidget()
        caja.setObjectName("rangoDeFiltro")
        fila = QHBoxLayout(caja)
        fila.setContentsMargins(7, 1, 8, 1)
        fila.setSpacing(6)
        casilla = QCheckBox(texto(campo, p.rangos[campo]))
        casilla.setChecked(getattr(p.filtrado, campo) is not None)
        casilla.toggled.connect(self._y_rearmar(lambda: p.alternar_rango(campo)))
        ajuste = QToolButton()
        ajuste.setIcon(icono("settings", tema.TEXT_SECONDARY, 20))
        ajuste.setAutoRaise(True)
        ajuste.clicked.connect(lambda: (self.close(), p.editar_rango(campo)))
        fila.addWidget(casilla)
        fila.addWidget(ajuste)
        fila.addStretch()
        accion = QWidgetAction(self)
        accion.setDefaultWidget(caja)
        self.addAction(accion)
        self.rangos[campo] = casilla

    def armar(self):
        p, filtrado = self.pagina, self.pagina.filtrado
        self.clear()
        self.rangos = {}
        for etiqueta, clave in MARCAS:
            self._casilla(self, etiqueta, filtrado.marcas == clave,
                          lambda c=clave: p.poner_filtro("marcas", c))
        self.addSeparator()
        self._rango("grupos_archivos")
        self._rango("grupos_tamano")
        self.addSeparator()
        self._rango("tamano_archivo")
        sub = QMenu("Ajustes predefinidos : " + (filtrado.predefinido or "Ninguna"), self)
        for nombre in f.PREDEFINIDOS:
            self._casilla(sub, nombre, filtrado.predefinido == nombre,
                          lambda n=nombre: p.poner_filtro("predefinido", n))
        predefinidos = self.addMenu(sub)
        predefinidos.setCheckable(True)
        predefinidos.setChecked(filtrado.predefinido is not None)
        n = len(p.seleccionados())
        por_seleccion = self._casilla(self, "Filtrar por la selección - %d Seleccionado" % n,
                                      filtrado.seleccion is not None, p.filtrar_seleccion)
        por_seleccion.setEnabled(n > 0 or filtrado.seleccion is not None)
        for etiqueta, campo in de_contexto(filtrado):
            self._casilla(self, etiqueta, True, lambda c=campo: p.poner_filtro(c, None))
        self.addSeparator()
        self._casilla(self, "Mostrar todos los archivos de los grupos filtrados",
                      filtrado.grupos_enteros, lambda: p.poner_filtro(
                          "grupos_enteros", not p.filtrado.grupos_enteros))
        limpiar = self.addAction(icono("funnel-x"), LIMPIAR)
        limpiar.triggered.connect(p.limpiar_filtros)
        limpiar.setEnabled(filtrado.activos() > 0)
