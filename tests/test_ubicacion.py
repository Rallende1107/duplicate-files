"""Pagina Ubicacion de busqueda (REQ-005): tabla de rutas, arbol y recuerdo."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt                          # noqa: E402
from PySide6.QtWidgets import QApplication             # noqa: E402

from core import ajustes                               # noqa: E402
from gui import tema                                   # noqa: E402
from gui.ubicacion import Ubicacion                    # noqa: E402


@pytest.fixture(autouse=True)
def app():
    app = QApplication.instance() or QApplication([])
    tema.aplicar(app)
    return app


@pytest.fixture
def carpetas(tmp_path):
    """Carpeta de ajustes y tres carpetas de muestra."""
    for nombre in ("ajustes", "uno", "dos", "tres"):
        (tmp_path / nombre).mkdir()
    return tmp_path


def _pagina(carpetas):
    return Ubicacion(carpetas / "ajustes")


def test_lista_vacia_muestra_el_rotulo(carpetas):
    pagina = _pagina(carpetas)
    assert not pagina.rotulo.isHidden()
    assert pagina.rotulo.text() == "Arrastre carpetas a analizar"
    assert pagina.contador.text() == "0"
    pagina.anadir(carpetas / "uno")
    assert pagina.rotulo.isHidden()


def test_contador_cuenta_solo_las_incluidas(carpetas):
    pagina = _pagina(carpetas)
    uno = pagina.anadir(carpetas / "uno")
    pagina.anadir(carpetas / "dos")
    assert pagina.contador.text() == "2"
    pagina.conmutar(uno, "incluida")
    assert pagina.contador.text() == "1"


def test_ruta_repetida_selecciona_la_existente(carpetas):
    pagina = _pagina(carpetas)
    uno = pagina.anadir(carpetas / "uno")
    pagina.anadir(carpetas / "dos")
    assert pagina.anadir(str(carpetas / "UNO") + "\\") is uno
    assert len(pagina.rutas) == 2
    assert pagina.seleccionada() is uno


def test_excluida_oculta_sus_otros_controles(carpetas):
    pagina = _pagina(carpetas)
    uno = pagina.anadir(carpetas / "uno")
    assert set(pagina.controles(uno)) == {"estado", "protegido", "subcarpetas", "buscar",
                                          "mostrar"}
    assert pagina.controles(uno)["estado"].text() == "Incluido(s)"
    pagina.conmutar(uno, "incluida")
    assert set(pagina.controles(uno)) == {"estado"}
    assert pagina.controles(uno)["estado"].text() == "Excluido(s)"


def test_reincluir_conserva_los_valores(carpetas):
    pagina = _pagina(carpetas)
    uno = pagina.anadir(carpetas / "uno")
    pagina.controles(uno)["protegido"].click()
    pagina.controles(uno)["subcarpetas"].click()
    pagina.controles(uno)["estado"].click()
    pagina.controles(uno)["estado"].click()
    assert uno.incluida and uno.protegida and not uno.subcarpetas
    assert pagina.controles(uno)["protegido"].text() == "Sí"
    assert pagina.controles(uno)["subcarpetas"].text() == "No"


def test_buscar_duplicados_y_mostrar_archivos_deshabilitados(carpetas):
    pagina = _pagina(carpetas)
    c = pagina.controles(pagina.anadir(carpetas / "uno"))
    assert (c["buscar"].text(), c["buscar"].isEnabled()) == ("Sí", False)
    assert (c["mostrar"].text(), c["mostrar"].isEnabled()) == ("No", False)


def test_ruta_inexistente_lleva_aviso(carpetas):
    assert Ubicacion._icono_de(_pagina(carpetas).anadir(carpetas / "uno"))[0] == "folder"
    pagina = _pagina(carpetas)
    falta = pagina.anadir(carpetas / "no-existe")
    assert Ubicacion._icono_de(falta)[0] == "triangle-alert"
    pagina.conmutar(falta, "incluida")              # excluida: sin icono
    assert Ubicacion._icono_de(falta)[0] is None
    protegida = pagina.anadir(carpetas / "dos")
    pagina.conmutar(protegida, "protegida")
    assert Ubicacion._icono_de(protegida)[0] == "folder-lock"
    pagina.conmutar(protegida, "incluida")          # excluida y protegida: conserva el candado
    assert Ubicacion._icono_de(protegida)[0] == "folder-lock"


def test_flechas_deshabilitadas_sin_seleccion(carpetas):
    pagina = _pagina(carpetas)
    assert not pagina.boton_anadir.isEnabled()
    assert not pagina.boton_quitar.isEnabled()
    assert not pagina.boton_eliminar.isEnabled()
    pagina.arbol.setCurrentItem(pagina.arbol.topLevelItem(0))
    assert pagina.boton_anadir.isEnabled()
    pagina.anadir(carpetas / "uno")                 # la fila nueva queda seleccionada
    assert pagina.boton_quitar.isEnabled() and pagina.boton_eliminar.isEnabled()
    pagina.quitar()
    assert pagina.rutas == []
    assert not pagina.boton_quitar.isEnabled()


def test_sin_agrupar_no_hay_cabeceras_de_unidad(carpetas):
    pagina = _pagina(carpetas)
    pagina.anadir(carpetas / "uno")
    pagina.anadir(carpetas / "dos")
    assert len(pagina.grupos) == 1
    assert pagina.tabla.topLevelItemCount() == 1
    assert pagina.tabla.topLevelItem(0).childCount() == 3          # dos rutas y la linea
    pagina.agrupar.setChecked(False)
    assert pagina.grupos == []
    assert [pagina.tabla.topLevelItem(i).text(0) for i in range(2)] \
        == [str(carpetas / "dos") + "\\", str(carpetas / "uno") + "\\"]


def test_ruta_escrita_inexistente_avisa(carpetas, monkeypatch):
    pagina = _pagina(carpetas)
    avisos = []
    monkeypatch.setattr(pagina, "_avisar", avisos.append)
    pagina.campo.setText(str(carpetas / "no-existe"))
    pagina.ir_a()
    assert avisos == ["No se puede encontrar " + str(carpetas / "no-existe")]
    assert pagina.campo.text() == str(carpetas / "no-existe")
    assert not pagina.arbol.selectedItems()


def test_ruta_escrita_despliega_y_selecciona_la_carpeta(carpetas, monkeypatch):
    pagina = _pagina(carpetas)
    monkeypatch.setattr(pagina, "_avisar", lambda texto: pytest.fail(texto))
    pagina.ocultos.setChecked(True)         # la carpeta temporal cuelga de una oculta
    pagina.campo.setText(str(carpetas / "uno"))
    pagina.ir_a()
    nodo = pagina.arbol.currentItem()
    assert nodo.text(0) == "uno"
    assert nodo.data(0, Qt.ItemDataRole.UserRole).lower() == str(carpetas / "uno").lower()
    assert pagina.boton_anadir.isEnabled()
    pagina.boton_anadir.click()
    assert [r.ruta.lower() for r in pagina.rutas] == [str(carpetas / "uno").lower()]


def test_las_rutas_se_recuerdan_al_abrir(carpetas):
    pagina = _pagina(carpetas)
    uno = pagina.anadir(carpetas / "uno")
    pagina.anadir(carpetas / "dos")
    pagina.conmutar(uno, "protegida")
    pagina.conmutar(uno, "incluida")
    ajustes.guardar({**ajustes.leer(carpetas / "ajustes"), "metodo": "SHA-256"},
                    carpetas / "ajustes")
    otra = _pagina(carpetas)
    assert otra.rutas == pagina.rutas
    assert otra.contador.text() == "1"
    otra.vaciar()
    assert ajustes.leer(carpetas / "ajustes") == {"metodo": "SHA-256", "rutas": []}
