"""Menu Filtros, indicadores y filtros del menu de fila (REQ-010). Muestra de SPEC 12.15."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent                      # noqa: E402
from PySide6.QtWidgets import QApplication, QCheckBox  # noqa: E402

from core import ajustes                               # noqa: E402
from core import filtros as f                          # noqa: E402
from gui import filtros as menu_filtros                # noqa: E402
from gui import tema                                   # noqa: E402
from gui.duplicados import Duplicados                  # noqa: E402
from test_filtros import M, _marcada, _muestra         # noqa: E402

MARCAS = ["Marcado", "No Marcado", "El Grupo tiene marcas", "El Grupo no tiene marcas",
          "El grupo tiene algunos pero no todos marcados", "El Grupo tiene todo Marcado",
          "Protegido"]


@pytest.fixture(autouse=True)
def app():
    app = QApplication.instance() or QApplication([])
    tema.aplicar(app)
    return app


@pytest.fixture
def pagina(tmp_path):
    pagina = Duplicados(tmp_path)
    pagina.fijar(_marcada(_muestra()))
    yield pagina
    pagina.deleteLater()
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def _menu(pagina):
    menu = pagina.filtros.menu()
    menu.armar()
    return menu


def _texto(accion):
    if accion.isSeparator():
        return "—"
    caja = accion.defaultWidget() if hasattr(accion, "defaultWidget") else None
    return caja.findChild(QCheckBox).text() if caja else accion.text().split("\t")[0]


def _accion(menu, *camino):
    for paso in camino:
        accion = next(a for a in menu.actions() if _texto(a) == paso)
        menu = accion.menu()
    return accion


def _pulsar(pagina, *camino):
    """Pulsa la entrada del menu Filtros y lo vuelve a armar, como al abrirlo otra vez."""
    _accion(_menu(pagina), *camino).trigger()
    return _menu(pagina)


def _marcadas(menu):
    return [_texto(a) for a in menu.actions() if a.isCheckable() and a.isChecked()]


def _filas(pagina):
    return [pagina.modelo.archivo(n) for n in range(pagina.modelo.rowCount())]


def _seleccionar(pagina, *filas):
    pagina.lista.clearSelection()
    modo = pagina.lista.selectionMode()
    pagina.lista.setSelectionMode(pagina.lista.SelectionMode.MultiSelection)
    for fila in filas:
        pagina.lista.selectRow(fila)
    pagina.lista.setSelectionMode(modo)


def test_entradas_en_el_orden_de_dcp(pagina):
    menu = _menu(pagina)
    assert [_texto(a) for a in menu.actions()] == MARCAS + [
        "—", "Grupos - Entre 3 Y 100 archivos", "Grupos - Entre 10MB Y 100GB", "—",
        "Tamaños del archivo - Entre 100MB Y 100GB", "Ajustes predefinidos : Ninguna",
        "Filtrar por la selección - 0 Seleccionado", "—",
        "Mostrar todos los archivos de los grupos filtrados", "Limpiar otros filtros"]
    assert [_texto(a) for a in _accion(menu, "Ajustes predefinidos : Ninguna").menu().actions()] \
        == ["Documentos", "Imágenes", "Imágenes- (RAW)", "Audio / Música", "Vídeo", "Todo"]
    assert not _accion(menu, "Filtrar por la selección - 0 Seleccionado").isEnabled()
    assert not _accion(menu, "Limpiar otros filtros").isEnabled()
    assert pagina.filtros.isEnabled()


def test_marcas_son_excluyentes(pagina):
    menu = _pulsar(pagina, "Marcado")
    assert pagina.filtrado.marcas == f.MARCADO and len(_filas(pagina)) == 5
    menu = _pulsar(pagina, "El Grupo tiene marcas")
    assert _marcadas(menu) == ["El Grupo tiene marcas"] and len(_filas(pagina)) == 9
    menu = _pulsar(pagina, "El Grupo tiene marcas")                 # la misma: se quita
    assert _marcadas(menu) == [] and pagina.filtrado.marcas is None


def test_predefinidos_son_excluyentes(pagina):
    menu = _pulsar(pagina, "Ajustes predefinidos : Ninguna", "Imágenes")
    menu = _pulsar(pagina, "Ajustes predefinidos : Imágenes", "Audio / Música")
    entrada = _accion(menu, "Ajustes predefinidos : Audio / Música")
    assert entrada.isChecked() and _marcadas(entrada.menu()) == ["Audio / Música"]
    assert {a.ruta.rsplit(".", 1)[1] for a in _filas(pagina)} == {"mp3"}


def test_contador_del_embudo(pagina):
    assert pagina.filtros.text() == "₀ Filtros"
    _pulsar(pagina, "Marcado")
    _menu(pagina).rangos["grupos_archivos"].setChecked(True)
    assert pagina.filtros.text() == "₂ Filtros"
    assert len(_filas(pagina)) == 4                                 # 19a
    pagina.poner_filtro("grupos_enteros", True)
    assert pagina.filtros.text() == "₂ Filtros" and len(_filas(pagina)) == 7


def test_indicadores_con_filtro_activo(pagina):
    indicadores = (pagina.actualizar, pagina.limpiar, pagina.filtradas, pagina.barra.filtrados,
                   *pagina.panel.avisos)
    assert all(w.isHidden() for w in indicadores)
    _pulsar(pagina, "Marcado")
    assert not any(w.isHidden() for w in indicadores)
    assert pagina.filtradas.texto.text() == "5 filtrados"
    assert pagina.barra.filtrados.texto.text() == "5 filtrados"
    assert pagina.barra.recuento.text() == "15 archivos"           # el recuento no cambia
    pagina.limpiar.click()
    assert all(w.isHidden() for w in indicadores) and len(_filas(pagina)) == 15


def test_limpiar_no_quita_mostrar_todos(pagina):
    _pulsar(pagina, "Marcado")
    menu = _pulsar(pagina, "Mostrar todos los archivos de los grupos filtrados")
    assert len(_filas(pagina)) == 9
    _accion(menu, "Limpiar otros filtros").trigger()
    assert pagina.filtrado.activos() == 0 and pagina.filtrado.grupos_enteros
    assert _marcadas(_menu(pagina)) == ["Mostrar todos los archivos de los grupos filtrados"]


def test_marcar_no_vuelve_a_filtrar_hasta_actualizar(pagina):
    _pulsar(pagina, "No Marcado")
    assert len(_filas(pagina)) == 10
    pagina.modelo.conmutar(0)
    assert len(_filas(pagina)) == 10 and pagina.modelo.archivo(0).marcado
    pagina.actualizar.click()
    assert len(_filas(pagina)) == 9


def test_asistente_solo_marca_lo_visible(pagina):
    pagina.desmarcar_todo()
    _menu(pagina).rangos["grupos_archivos"].setChecked(True)       # grupos 1 y 2
    pagina.panel.seleccionar.click()
    marcados = [a for g in pagina.modelo.resultado.grupos for a in g if a.marcado]
    assert sorted({a.grupo for a in marcados}) == [1, 2] and len(marcados) == 5   # 19c


def test_deshacer_con_filtro(pagina):
    _pulsar(pagina, "Ajustes predefinidos : Ninguna", "Audio / Música")
    pagina.panel.desmarcar.click()
    resultado = pagina.modelo.resultado
    assert not resultado.grupos[0][0].marcado and resultado.marcados == 4   # las ocultas no
    pagina.panel.deshacer.click()
    assert resultado.grupos[0][0].marcado and resultado.marcados == 5


def test_mensaje_cuenta_marcas_ocultas(pagina):
    _pulsar(pagina, "No Marcado")
    assert pagina.mensaje.text().startswith("5 Archivo(s) Marcado(s)")


def test_dialogo_de_rango_activa_y_cambia_el_texto(pagina, monkeypatch):
    dialogo = menu_filtros.DialogoRango("grupos_tamano", [10, "MB", 100, "GB"])
    assert dialogo.windowTitle() == "Filtros" and dialogo.rango() == [10, "MB", 100, "GB"]
    assert [dialogo.campos[1].itemText(i) for i in range(5)] == ["B", "KB", "MB", "GB", "TB"]
    monkeypatch.setattr(menu_filtros.DialogoRango, "exec",
                        lambda self: self.campos[0].setValue(1) or True)
    pagina.editar_rango("grupos_tamano")
    assert "Grupos - Entre 1MB Y 100GB" in _marcadas_y_rangos(_menu(pagina))
    assert sorted({a.grupo for a in _filas(pagina)}) == [1, 4]          # 19d
    pagina.fijar_rango("grupos_archivos", [100, 3])                     # D-07: se intercambian
    assert pagina.rangos["grupos_archivos"] == [3, 100]


def _marcadas_y_rangos(menu):
    return _marcadas(menu) + [c.text() for c in menu.rangos.values() if c.isChecked()]


def test_rangos_se_recuerdan(pagina, tmp_path):
    pagina.fijar_rango("grupos_tamano", [1, "MB", 100, "GB"])
    assert ajustes.leer(tmp_path)["filtro_grupos_tamano"] == [1, "MB", 100, "GB"]
    otra = Duplicados(tmp_path)
    otra.fijar(_muestra())
    assert otra.rangos["grupos_tamano"] == [1, "MB", 100, "GB"]
    assert otra.filtrado.activos() == 0                                 # 19g
    datos = ajustes.leer(tmp_path)
    datos["filtro_grupos_archivos"] = [3, "muchos"]
    ajustes.guardar(datos, tmp_path)
    assert Duplicados(tmp_path).rangos["grupos_archivos"] == [3, 100]


def test_filtrarlo_ruta_desde_el_menu_contextual(pagina):
    fila = next(n for n, a in enumerate(_filas(pagina)) if a.ruta == M + "b\\foto.png")
    next(a for a in pagina.menu_de(fila).actions() if a.text() == "Filtrarlo Ruta").trigger()
    assert len(_filas(pagina)) == 5                                     # 19e
    assert "Ruta - C:\\m\\b\\" in _marcadas(_menu(pagina))
    _seleccionar(pagina, 0)
    entrada = next(a for a in pagina.menu_de(0).actions() if a.text() == "Ruta - C:\\m\\b\\")
    assert entrada.isChecked()
    entrada.trigger()
    assert len(_filas(pagina)) == 15
    tipo = next(a for a in pagina.menu_de(4).actions() if a.text() == "Filtrarlo Tipo de Archivo")
    tipo.trigger()
    assert {a.ruta[-4:] for a in _filas(pagina)} == {".txt"}


def test_menu_contextual_con_filtro(pagina):
    _seleccionar(pagina, 0)
    textos = [a.text() for a in pagina.menu_de(0).actions()]
    assert "Marcar" in textos and "Limpiar otros filtros" not in textos
    next(a for a in pagina.menu_de(0).actions() if a.text() == "Filtrarlo Grupo").trigger()
    assert {a.grupo for a in _filas(pagina)} == {1}
    _seleccionar(pagina, 1)
    textos = [a.text().split("\t")[0] for a in pagina.menu_de(1).actions()]
    dentro = " (Dentro de los archivos filtrados)"
    assert textos[4:8] == ["Marcar" + dentro, "Desmarcar" + dentro, "Desmarcar todo" + dentro,
                           "Invertir marcas de selección" + dentro]
    assert textos[textos.index("Grupo - 1") + 3] == "Limpiar otros filtros"    # 19f
    next(a for a in pagina.menu_de(1).actions()
         if a.text() == "Invertir marcas de selección" + dentro).trigger()
    assert [a.marcado for a in pagina.modelo.resultado.grupos[1]] == [True] * 3  # no se toco
    superior = next(a for a in pagina.menu_de(1).actions() if a.text() == "Carpetas superiores")
    nivel = next(a for a in superior.menu().actions() if a.text() == "C:\\m\\")
    next(a for a in nivel.menu().actions() if a.text() == "Filtrarlo").trigger()
    assert pagina.filtrado.ruta == ("C:\\m", True)


def test_analisis_nuevo_quita_los_filtros(pagina):
    _pulsar(pagina, "Marcado")
    pagina.poner_filtro("grupos_enteros", True)
    pagina.fijar(_muestra())
    assert pagina.filtrado.activos() == 0 and pagina.filtrado.grupos_enteros
    assert pagina.actualizar.isHidden() and len(_filas(pagina)) == 15
