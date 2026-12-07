"""Panel Asistente de Seleccion (REQ-008): botones, reglas y deshacer."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent                      # noqa: E402
from PySide6.QtWidgets import QApplication             # noqa: E402

from core import ajustes                               # noqa: E402
from core.analisis import Archivo, Resultado           # noqa: E402
from gui import asistente, duplicados, tema            # noqa: E402
from gui.duplicados import Duplicados                  # noqa: E402


@pytest.fixture(autouse=True)
def app():
    app = QApplication.instance() or QApplication([])
    tema.aplicar(app)
    return app


def _resultado():
    """Tres grupos de dos; la copia de "b" esta protegida."""
    return Resultado(grupos=[[Archivo("C:\\a\\%s.png" % n, 1024, 0.0, 0.0, False),
                              Archivo("C:\\b\\%s.png" % n, 1024, 0.0, 0.0, True)]
                             for n in ("uno", "dos", "tres")])


@pytest.fixture
def pagina(tmp_path):
    pagina = Duplicados(tmp_path)
    pagina.fijar(_resultado())
    yield pagina
    pagina.deleteLater()
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def _abierto(pagina):
    return (not pagina.panel.isHidden(), pagina.asistente.isChecked(),
            pagina.laterales[0].isChecked())


def _textos(panel):
    return [r.opcion.currentText() for r in panel.reglas]


def test_los_dos_botones_abren_y_cierran_el_panel(pagina):
    assert _abierto(pagina) == (True, True, True)           # abierto la primera vez
    pagina.asistente.click()
    assert _abierto(pagina) == (False, False, False)
    pagina.laterales[0].click()
    assert _abierto(pagina) == (True, True, True)
    pagina.panel.cerrar.click()
    assert _abierto(pagina) == (False, False, False)


def test_el_panel_recuerda_si_quedo_abierto(pagina, tmp_path):
    pagina.panel.cerrar.click()
    assert ajustes.leer(tmp_path)["asistente_abierto"] is False
    otra = Duplicados(tmp_path)
    assert _abierto(otra) == (False, False, False)
    otra.asistente.click()
    assert _abierto(Duplicados(tmp_path)) == (True, True, True)


def test_seleccionar_por_grupo_actualiza_el_mensaje(pagina):
    pagina.panel.seleccionar.click()
    assert pagina.mensaje.text() == "3 Archivo(s) Marcado(s) (3,00 KB)"
    assert [pagina.modelo.casilla(f) for f in range(6)] == ["aspa", "candado"] * 3
    pagina.panel.estrategia.setCurrentIndex(1)              # solo un archivo
    pagina.panel.seleccionar.click()
    assert pagina.modelo.resultado.marcados == 3


def test_seleccionar_usa_las_reglas_marcadas_en_su_orden(pagina):
    r = Resultado(grupos=[[Archivo("C:\\a\\n.txt", 1, 1.0, 1.0, False),
                           Archivo("C:\\a\\nnn.txt", 1, 2.0, 2.0, False)]])
    pagina.fijar(r)
    panel = pagina.panel
    panel.reglas[3].casilla.setChecked(True)                # nombre mas largo
    panel.seleccionar.click()
    assert [a.marcado for a in r.grupos[0]] == [False, True]
    panel.reglas[0].casilla.setChecked(True)                # modificacion mas antigua, arriba
    panel.seleccionar.click()
    assert [a.marcado for a in r.grupos[0]] == [True, False]
    panel.restablecer()
    panel.reglas[6].casilla.setChecked(True)
    panel.reglas[6].texto.setText("NNN")
    panel.seleccionar.click()
    assert [a.marcado for a in r.grupos[0]] == [False, True]


def test_subir_y_bajar_cambia_el_orden_de_las_reglas(pagina):
    panel = pagina.panel
    antes = _textos(panel)
    quinta = panel.reglas[4]
    quinta.subir.click()
    assert panel.reglas.index(quinta) == 3
    assert panel._filas.indexOf(quinta) == 3
    quinta.bajar.click()
    assert _textos(panel) == antes
    panel.reglas[0].subir.click()                           # ya esta arriba
    panel.reglas[-1].bajar.click()                          # ya esta abajo
    assert _textos(panel) == antes


def test_casilla_marcada_pone_el_desplegable_en_negrita(pagina):
    regla = pagina.panel.reglas[0]
    assert not regla.opcion.font().bold()
    regla.casilla.setChecked(True)
    assert regla.opcion.font().bold()


def test_mas_anade_una_copia_de_la_regla(pagina):
    panel = pagina.panel
    septima = panel.reglas[6]
    septima.opcion.setCurrentIndex(1)                       # No contiene
    septima.texto.setText("copia")
    septima.mas.click()
    assert len(panel.reglas) == 8
    copia = panel.reglas[7]
    assert copia.opcion.currentText() == "No contiene"
    assert copia.casilla.isChecked() and copia.texto.text() == ""


def test_restablecer_deja_todo_como_al_abrir(pagina):
    panel = pagina.panel
    antes = _textos(panel)
    panel.reglas[6].mas.click()
    panel.reglas[4].subir.click()
    panel.reglas[0].casilla.setChecked(True)
    panel.reglas[0].opcion.setCurrentIndex(1)
    panel.boton_restablecer.click()
    assert _textos(panel) == antes and len(panel.reglas) == 7
    assert not any(r.casilla.isChecked() for r in panel.reglas)


def test_deshacer_aparece_tras_una_operacion_y_se_oculta_al_usarlo(pagina):
    panel, r = pagina.panel, pagina.modelo.resultado
    assert panel.deshacer.isHidden()
    pagina.modelo.conmutar(0)                               # a mano
    for boton, marcados in ((panel.seleccionar, 3), (panel.invertir, 0),
                            (panel.desmarcar, 0)):
        boton.click()
        assert not panel.deshacer.isHidden() and r.marcados == marcados
    panel.invertir.click()                                  # 3 marcados
    panel.desmarcar.click()
    panel.deshacer.click()                                  # un solo nivel
    assert r.marcados == 3 and panel.deshacer.isHidden()
    assert pagina.mensaje.text() == "3 Archivo(s) Marcado(s) (3,00 KB)"


def test_analisis_nuevo_oculta_deshacer(pagina):
    pagina.panel.seleccionar.click()
    pagina.fijar(_resultado())
    assert pagina.panel.deshacer.isHidden()


def test_marcar_a_mano_no_muestra_deshacer(pagina):
    pagina.modelo.conmutar(0)
    assert pagina.panel.deshacer.isHidden()


def test_sin_resultado_los_botones_no_hacen_nada(pagina):
    pagina.fijar(None)
    for boton in (pagina.panel.seleccionar, pagina.panel.invertir, pagina.panel.desmarcar):
        boton.click()
    assert pagina.panel.deshacer.isHidden()
    assert pagina.mensaje.text() == duplicados.SIN_MARCAS


def test_lo_no_comprobado_va_deshabilitado(pagina):
    panel = pagina.panel

    def habilitadas(combo):
        return [combo.itemText(i) for i in range(combo.count())
                if combo.model().item(i).isEnabled()]

    assert len(habilitadas(panel.estrategia)) == 3 and panel.estrategia.count() == 4
    assert habilitadas(panel.reglas[4].opcion) == ["Nombre de ruta más larga de cada grupo",
                                                   "Nombre de ruta más corta de cada grupo"]
    sexta, septima = panel.reglas[5], panel.reglas[6]
    assert not sexta.casilla.isEnabled() and not sexta.opcion.isEnabled()
    assert habilitadas(septima.columna) == ["Nombre de archivo"]
    assert septima.columna.count() == len(asistente.COLUMNAS) == 9
    assert habilitadas(septima.opcion) == ["Contiene", "No contiene"]
    for w in (panel.ayuda, panel.por_texto, panel.por_ubicacion):
        assert not w.isEnabled()
