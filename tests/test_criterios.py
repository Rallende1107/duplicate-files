"""Pagina Criterios (REQ-004, REQ-020): metodo, Mas opciones y Filtros de busqueda, recuerdo y
lo aun no construido."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication             # noqa: E402

from core import ajustes, criterios, hashes            # noqa: E402
from gui import tema                                   # noqa: E402
from gui.criterios import Criterios                    # noqa: E402


@pytest.fixture(autouse=True)
def app():
    app = QApplication.instance() or QApplication([])
    tema.aplicar(app)
    return app


def test_md5_por_defecto_y_avanzada_plegada(tmp_path):
    pagina = Criterios(tmp_path)
    assert pagina.metodo.currentText() == "MD5"
    assert [pagina.metodo.itemText(i) for i in range(pagina.metodo.count())] \
        == list(hashes.METODOS)
    assert not pagina.avanzada.isChecked()
    assert pagina.fila_metodo.isHidden()
    pagina.avanzada.click()
    assert not pagina.fila_metodo.isHidden()
    assert not (tmp_path / ajustes.ARCHIVO).exists()       # mirar no escribe nada


def test_elegir_metodo_lo_guarda(tmp_path):
    ajustes.guardar({"de-otro-req": 7}, tmp_path)
    pagina = Criterios(tmp_path)
    pagina.metodo.setCurrentText("SHA-256")
    assert ajustes.leer(tmp_path) == {"de-otro-req": 7, "metodo": "SHA-256"}
    otra = Criterios(tmp_path)
    assert otra.metodo.currentText() == "SHA-256"


def test_metodo_guardado_desconocido_abre_en_md5(tmp_path):
    ajustes.guardar({"metodo": "ROT13"}, tmp_path)
    pagina = Criterios(tmp_path)
    assert pagina.metodo.currentText() == "MD5"


def test_lo_no_construido_esta_deshabilitado(tmp_path):
    pagina = Criterios(tmp_path)
    assert [m.isEnabled() for m in pagina.modos] == [True, False, False, False]
    assert pagina.modos[0].isChecked()
    assert pagina.exacto.radio.isChecked() and pagina.exacto.isEnabled()
    assert pagina.exacto.property("elegida") is True
    assert not pagina.similar.isEnabled()
    assert pagina.ignorar.isEnabled()                    # REQ-020
    assert pagina.cualquier_dimension.isChecked() and not pagina.cualquier_dimension.isEnabled()


def test_paneles_como_02(tmp_path):
    pagina = Criterios(tmp_path)
    assert pagina.criterios() == criterios.Criterios()
    assert pagina.ignorar_copia.isChecked() and not pagina.ignorar_copia.isEnabled()
    assert not pagina.solo_dia_creacion.isEnabled() and not pagina.excluir_enlazados.isEnabled()
    assert pagina.modo_todas.isChecked() and not pagina.modo_todas.isEnabled()
    assert pagina.tolerancia.value() == 3 and pagina.profundidad.value() == 1
    assert pagina.detalle_tamano.isHidden() and pagina.detalle_extensiones.isHidden()
    assert not (tmp_path / ajustes.ARCHIVO).exists()       # mirar no escribe nada


def test_casillas_dependientes_se_habilitan(tmp_path):
    pagina = Criterios(tmp_path)
    pagina.nombre_similar.setChecked(True)
    assert pagina.ignorar_copia.isEnabled()
    pagina.misma_creacion.setChecked(True)
    assert pagina.solo_dia_creacion.isEnabled() and not pagina.solo_dia_modificacion.isEnabled()
    pagina.mismas_carpetas.setChecked(True)
    assert pagina.modo_raiz.isEnabled() and not pagina.profundidad.isEnabled()
    pagina.modo_arriba.setChecked(True)
    assert pagina.profundidad.isEnabled()
    pagina.contar_enlaces.setChecked(True)
    assert pagina.excluir_enlazados.isEnabled()


def test_al_desmarcar_cualquier_tamano_aparecen_minimo_y_maximo(tmp_path):
    pagina = Criterios(tmp_path)
    pagina.cualquier_tamano.setChecked(False)
    assert not pagina.detalle_tamano.isHidden()
    pagina.minimo.setText("10")
    pagina.unidad_maximo.setCurrentText("GB")
    c = pagina.criterios()
    assert (c.cualquier_tamano, c.minimo, c.unidad_minimo, c.unidad_maximo) == (
        False, "10", "KB", "GB")
    pagina.cualquier_fecha.setChecked(False)
    assert not pagina.detalle_fecha.isHidden()


def test_criterios_se_recuerdan(tmp_path):
    pagina = Criterios(tmp_path)
    pagina.ignorar.radio.setChecked(True)
    pagina.mismo_nombre.setChecked(True)
    pagina.mismas_carpetas.setChecked(True)
    pagina.modo_raiz.setChecked(True)
    pagina.todas_las_extensiones.setChecked(False)
    pagina.incluir.setText("jpg;png")
    guardado = ajustes.leer(tmp_path)["criterios"]
    assert guardado["ignorar_contenido"] and guardado["modo_carpetas"] == "desde_raiz"
    otra = Criterios(tmp_path)
    assert otra.criterios() == pagina.criterios()
    assert otra.ignorar.radio.isChecked() and otra.modo_raiz.isChecked()
    assert not otra.detalle_extensiones.isHidden()
