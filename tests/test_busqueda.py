"""Panel de busqueda (REQ-011, gui.busqueda). Muestra parecida a la de SPEC 12.16."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent                      # noqa: E402
from PySide6.QtWidgets import QApplication             # noqa: E402

from core.analisis import Archivo, Resultado           # noqa: E402
from gui import tema                                   # noqa: E402
from gui.busqueda import FINALIZADO                    # noqa: E402
from gui.duplicados import Duplicados                  # noqa: E402

M = "C:\\m\\"


@pytest.fixture(autouse=True)
def app():
    app = QApplication.instance() or QApplication([])
    tema.aplicar(app)
    return app


def _resultado():
    def grupo(*rutas):
        return [Archivo(M + r, 100, 0.0, 0.0, False, hash="ab") for r in rutas]
    return Resultado(grupos=[
        grupo("a\\f1.txt", "a\\f2.txt"),
        grupo("b\\notas.txt", "b\\n\\notas_copia.txt", "a\\notas.txt"),
        grupo("b\\rojo.png", "a\\Rojo.png"),
    ])


@pytest.fixture
def pagina(tmp_path):
    pagina = Duplicados(tmp_path)
    pagina.fijar(_resultado())
    pagina.abrir_busqueda(True)
    yield pagina
    pagina.deleteLater()
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def _buscar(pagina, texto, siguiente=False):
    pagina.busqueda.campo.setEditText(texto)
    (pagina.busqueda.siguiente if siguiente else pagina.busqueda.buscar).click()
    return pagina.lista.currentIndex().row()


def _seleccionadas(pagina):
    return sorted(i.row() for i in pagina.lista.selectionModel().selectedRows())


def test_buscar_selecciona_la_primera_coincidencia(pagina):
    assert _buscar(pagina, "notas") == 2
    assert _seleccionadas(pagina) == [2]
    pagina.lista.selectRow(5)
    assert _buscar(pagina, "notas") == 2               # "Buscar" empieza siempre arriba


def test_buscar_siguiente_no_vuelve_al_principio(pagina):
    _buscar(pagina, "notas")
    assert _buscar(pagina, "notas", True) == 3
    assert _buscar(pagina, "notas", True) == 4
    assert pagina.busqueda.aviso.isHidden()
    assert _buscar(pagina, "notas", True) == 4          # tras la ultima, se queda
    assert not pagina.busqueda.aviso.isHidden()
    assert pagina.busqueda.aviso.text() == FINALIZADO


def test_sin_coincidencia_muestra_finalizado(pagina):
    pagina.lista.selectRow(1)
    assert _buscar(pagina, "verde") == 1
    assert not pagina.busqueda.aviso.isHidden()
    _buscar(pagina, "rojo")
    assert pagina.busqueda.aviso.isHidden()             # se borra al encontrar


def test_busca_sin_mayusculas_y_con_ellas(pagina):
    assert _buscar(pagina, "Rojo") == 5
    pagina.busqueda.mayusculas.setChecked(True)
    assert _buscar(pagina, "Rojo") == 6


def test_comparar_columna_completa(pagina):
    pagina.busqueda.completa.setChecked(True)
    assert _buscar(pagina, "NOTAS.TXT") == 2
    assert _buscar(pagina, "NOTAS.TXT", True) == 4      # se salta notas_copia.txt


def test_busca_en_la_columna_elegida(pagina):
    pagina.busqueda.columna.setCurrentText("Ruta")
    assert _buscar(pagina, "\\b\\") == 2
    assert pagina.busqueda.columna.count() == 9          # "Enlaces", deshabilitada (REQ-020)


def test_campo_vacio_deshabilita_buscar(pagina):
    b = pagina.busqueda
    assert not b.buscar.isEnabled() and not b.siguiente.isEnabled()
    assert b.filtrar.isEnabled()
    b.campo.setEditText("x")
    assert b.buscar.isEnabled() and b.siguiente.isEnabled()


def test_historial_sin_repetidos_en_orden(pagina):
    for texto in ("rojo", "notas", "rojo", "Rojo"):
        _buscar(pagina, texto)
    campo = pagina.busqueda.campo
    assert [campo.itemText(i) for i in range(campo.count())] == ["rojo", "notas", "Rojo"]


def test_usar_como_filtro_conserva_la_seleccion(pagina):
    _buscar(pagina, "rojo")
    pagina.busqueda.filtrar.click()
    assert [a.ruta for a in pagina.modelo.filas()] == [M + "b\\rojo.png", M + "a\\Rojo.png"]
    assert _seleccionadas(pagina) == [0]
    assert pagina.busqueda.quitar.isEnabled()
    assert pagina.filtros.text().startswith("₁")


def test_eliminar_filtro_las_devuelve(pagina):
    assert not pagina.busqueda.quitar.isEnabled()
    pagina.busqueda.campo.setEditText("rojo")
    pagina.busqueda.filtrar.click()
    pagina.busqueda.quitar.click()
    assert pagina.modelo.rowCount() == 7
    assert not pagina.busqueda.quitar.isEnabled()


def test_cerrar_el_panel_deja_el_filtro(pagina):
    pagina.busqueda.campo.setEditText("rojo")
    pagina.busqueda.filtrar.click()
    pagina.busqueda.cerrar.click()
    assert pagina.busqueda.isHidden() and not pagina.laterales[3].isChecked()
    assert pagina.modelo.rowCount() == 2


def test_limpiar_otros_filtros_quita_el_de_texto(pagina):
    pagina.busqueda.campo.setEditText("rojo")
    pagina.busqueda.filtrar.click()
    pagina.limpiar.click()
    assert pagina.modelo.rowCount() == 7 and pagina.filtrado.texto is None


def test_menu_filtros_muestra_el_filtro_de_texto(pagina):
    pagina.busqueda.campo.setEditText("rojo")
    pagina.busqueda.filtrar.click()
    menu = pagina.filtros.menu()
    menu.armar()
    textos = [a.text() for a in menu.actions()]
    assert 'Filtrarlo: "rojo"' in textos
