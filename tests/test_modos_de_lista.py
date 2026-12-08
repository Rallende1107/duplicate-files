"""Modos de lista: detalles, lista con vista previa y miniaturas (REQ-012)."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent                       # noqa: E402
from PySide6.QtGui import QColor, QImage                # noqa: E402
from PySide6.QtWidgets import QApplication              # noqa: E402

from core import ajustes                                # noqa: E402
from core.analisis import Archivo, Resultado            # noqa: E402
from gui import duplicados, tema                        # noqa: E402
from gui.duplicados import Duplicados                   # noqa: E402


@pytest.fixture(autouse=True)
def app():
    app = QApplication.instance() or QApplication([])
    tema.aplicar(app)
    return app


@pytest.fixture
def carpeta(tmp_path):
    """Un grupo de imagenes y otro de textos, en dos carpetas."""
    img = QImage(320, 200, QImage.Format.Format_RGB32)
    img.fill(QColor("red"))
    for sub in ("a", "b"):
        (tmp_path / sub).mkdir()
        img.save(str(tmp_path / sub / "rojo.png"))
        (tmp_path / sub / "notas.txt").write_text("hola")
    (tmp_path / "ajustes").mkdir()
    return tmp_path


def _resultado(carpeta):
    def grupo(nombre):
        return [Archivo(str(carpeta / sub / nombre), 100, 0.0, 0.0, False, hash="ab")
                for sub in ("a", "b")]
    return Resultado(grupos=[grupo("rojo.png"), grupo("notas.txt")])


@pytest.fixture
def pagina(carpeta):
    pagina = Duplicados(carpeta / "ajustes")
    pagina.fijar(_resultado(carpeta))
    yield pagina
    pagina.deleteLater()
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def test_un_solo_modo_activo(pagina):
    assert [m.isChecked() for m in pagina.modos] == [True, False, False]
    for modo in (1, 2, 0):
        pagina.modos[modo].click()
        assert [m.isChecked() for m in pagina.modos] == [i == modo for i in range(3)]
    pagina.modos[0].click()                                 # pulsar el activo no lo suelta
    assert pagina.modos[0].isChecked()


def test_menu_vista_refleja_el_modo(pagina):
    pagina.miniaturas.trigger()
    assert pagina.modo == 2 and pagina.miniaturas.isChecked()
    assert not pagina.detalles.isChecked()
    pagina.modos[1].click()                                 # la vista previa no esta en el menu
    assert not pagina.detalles.isChecked() and not pagina.miniaturas.isChecked()
    pagina.detalles.trigger()
    assert pagina.modo == 0 and pagina.detalles.isChecked()


def test_vista_previa_anade_la_columna(pagina):
    modelo, cabecera = pagina.modelo, pagina.lista.horizontalHeader()
    assert modelo.columnCount() == 10
    pagina.modos[1].click()
    assert modelo.columnCount() == 11
    assert modelo.headerData(duplicados.VISTA, duplicados.Qt.Orientation.Horizontal) == \
        "Vista previa"
    assert cabecera.visualIndex(duplicados.VISTA) == duplicados.NOMBRE  # delante del nombre
    assert [pagina.lista.rowHeight(f) for f in range(4)] == [94, 94, 31, 31]
    previa = modelo.previa(0)
    assert previa.width() <= tema.RESULT_PREVIEW_WIDTH and previa.height() <= 94
    pagina.modos[0].click()
    assert modelo.columnCount() == 10
    assert pagina.lista.rowHeight(0) == tema.GRID_ROW_HEIGHT


def test_miniaturas_agrupa_por_grupo(pagina):
    pagina.modos[2].click()
    pagina.mosaico.armar()
    assert pagina.pila.currentWidget() is pagina.mosaico
    assert len(pagina.mosaico.bloques) == 2
    assert [f.archivo for f in pagina.mosaico.fichas] == pagina.modelo.filas()
    titulos = [b.findChild(duplicados.QLabel, "tituloBloque").text()
               for b in pagina.mosaico.bloques]
    assert titulos == ["Grupo 1", "Grupo 2"]


def test_cabecera_con_filtro_cuenta_archivos(pagina):
    pagina.modos[2].click()
    pagina.filtrar_grupo(2)
    pagina.mosaico.armar()
    assert [b.findChild(duplicados.QLabel, "tituloBloque").text()
            for b in pagina.mosaico.bloques] == ["Grupo 2   -   2 archivos"]


def test_marcar_en_la_ficha_marca_en_el_resultado(pagina):
    pagina.modos[2].click()
    pagina.mosaico.armar()
    ficha = pagina.mosaico.fichas[1]
    ficha.casilla.click()
    assert ficha.archivo.marcado
    assert pagina.mensaje.text().startswith("1 Archivo(s) Marcado(s)")


def test_pulsar_ficha_selecciona_la_fila(pagina):
    pagina.modos[2].click()
    pagina.mosaico.armar()
    ficha = pagina.mosaico.fichas[2]
    pagina.seleccionar_archivo(ficha.archivo)
    assert pagina.seleccionados() == [ficha.archivo]
    assert ficha.property("elegida") and not pagina.mosaico.fichas[0].property("elegida")


def test_botones_eligen_los_textos_de_la_ficha(pagina):
    pagina.modos[2].click()
    pagina.mosaico.armar()
    ficha, textos = pagina.mosaico.fichas[0], pagina.mosaico.textos
    assert [textos[c].isChecked() for c in ("tamano", "nombre", "ruta")] == [True, True, False]
    assert not ficha.tamano.isHidden() and ficha.ruta.isHidden()
    textos["ruta"].click()
    textos["tamano"].click()
    assert not ficha.ruta.isHidden() and ficha.tamano.isHidden()


def test_cambiar_de_modo_conserva_las_marcas(pagina):
    pagina.modelo.conmutar(1)
    pagina.lista.selectRow(2)
    pagina.modos[1].click()
    assert pagina.modelo.archivo(1).marcado
    pagina.lista.selectRow(2)
    pagina.modos[2].click()
    assert pagina.modelo.archivo(1).marcado
    assert pagina.seleccionados() == []                     # como DCP (20k)


def test_modo_de_lista_se_recuerda(pagina, carpeta):
    pagina.modos[2].click()
    assert ajustes.leer(carpeta / "ajustes")["modo_de_lista"] == "miniaturas"
    otra = Duplicados(carpeta / "ajustes")
    assert otra.modo == 2 and otra.modos[2].isChecked()
    otra.deleteLater()


def test_modo_de_lista_desconocido_vale_detalles(carpeta):
    ajustes.guardar({"modo_de_lista": "mosaico"}, carpeta / "ajustes")
    pagina = Duplicados(carpeta / "ajustes")
    assert pagina.modo == 0 and pagina.modos[0].isChecked()
    pagina.deleteLater()
