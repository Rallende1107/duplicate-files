"""Pagina Criterios (REQ-004): metodo por defecto, recuerdo y lo aun no construido."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication             # noqa: E402

from core import ajustes, hashes                       # noqa: E402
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
    assert not pagina.ignorar.isEnabled()
