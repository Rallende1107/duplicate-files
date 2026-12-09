"""Banda de pestanas (REQ-003): dos formas, recuentos y compactado."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication             # noqa: E402

from gui import tema                                   # noqa: E402
from gui.ventana import Ventana                        # noqa: E402

SIN_RESULTADOS = ["inicio", "criterios", "ubicacion", "analizar", "herramientas", "opciones"]
TODAS = ["inicio", "criterios", "ubicacion", "analizar", "archivos", "carpetas",
         "eliminar", "herramientas", "opciones"]


@pytest.fixture
def ventana(tmp_path):
    app = QApplication.instance() or QApplication([])
    tema.aplicar(app)
    return Ventana(tmp_path)


def _visibles(ventana):
    return [clave for clave, p in ventana.pestanas.items() if not p.isHidden()]


def _compactas(ventana):
    return {clave for clave, p in ventana.pestanas.items() if p.compacta()}


def test_sin_resultados_hay_seis_pestanas(ventana):
    assert _visibles(ventana) == SIN_RESULTADOS
    ventana._acomodar(5000)
    assert _compactas(ventana) == {"inicio"}
    assert ventana.pestanas["analizar"].subtitulo() == "Modo Regular"
    assert ventana.pestanas["inicio"].isChecked()


def test_con_resultados_hay_nueve_pestanas(ventana):
    ventana.fijar_recuentos(576, 11)
    assert _visibles(ventana) == TODAS
    ventana._acomodar(5000)
    assert _compactas(ventana) == {"inicio", "analizar", "eliminar", "herramientas",
                                   "opciones"}
    ventana.fijar_recuentos(0, 0)
    assert _visibles(ventana) == SIN_RESULTADOS


def test_subtitulos_reflejan_los_recuentos(ventana):
    ventana.fijar_recuentos(28, 1)
    assert ventana.pestanas["archivos"].subtitulo() == "28 archivos"
    assert ventana.pestanas["carpetas"].subtitulo() == "1 Grupo de Carpeta"       # 13e (REQ-019)
    ventana.fijar_recuentos(576, 11)
    assert ventana.pestanas["carpetas"].subtitulo() == "11 Grupos de Carpetas"     # 09


def test_si_la_pestana_activa_desaparece_pasa_a_analizar(ventana):
    ventana.fijar_recuentos(28, 1)
    ventana.pestanas["archivos"].click()
    assert ventana._pila.currentIndex() == TODAS.index("archivos")
    ventana.fijar_recuentos(0, 0)
    assert ventana.pestanas["analizar"].isChecked()
    assert ventana._pila.currentIndex() == TODAS.index("analizar")


def test_banda_que_no_cabe_compacta_las_pestanas_de_texto(ventana):
    ventana.fijar_recuentos(576, 11)
    ventana._acomodar(600)
    assert _compactas(ventana) == set(TODAS)
    assert ventana.pestanas["criterios"].toolTip() == "Criterios de análisis"
    assert ventana.pestanas["criterios"].width() == tema.MAIN_TAB_ICON_ONLY_WIDTH
    ventana._acomodar(5000)
    assert "criterios" not in _compactas(ventana)
    assert ventana.pestanas["criterios"].toolTip() == ""


def test_pestana_activa_es_cuatro_px_mas_alta(ventana):
    ventana.show()
    QApplication.processEvents()
    assert ventana.pestanas["inicio"].height() == tema.MAIN_TAB_HEIGHT + 4
    assert ventana.pestanas["criterios"].height() == tema.MAIN_TAB_HEIGHT
    ventana.pestanas["criterios"].click()
    QApplication.processEvents()
    assert ventana.pestanas["inicio"].height() == tema.MAIN_TAB_HEIGHT
    assert ventana.pestanas["criterios"].height() == tema.MAIN_TAB_HEIGHT + 4


def test_sin_grupos_de_carpetas_no_hay_pestana_de_carpetas(ventana):
    ventana.fijar_recuentos(8, 0)
    assert _visibles(ventana) == [clave for clave in TODAS if clave != "carpetas"]


def test_banda_durante_el_analisis(ventana):
    ventana.fijar_recuentos(576, 11)
    ventana.fijar_analisis("buscando")
    assert _visibles(ventana) == SIN_RESULTADOS
    ventana._acomodar(5000)
    assert _compactas(ventana) == {"inicio", "herramientas", "opciones"}
    assert ventana.pestanas["analizar"].titulo == "Buscando"
    assert not ventana.pestanas["herramientas"].isEnabled()
    ventana.fijar_analisis("pausa")
    assert ventana.pestanas["analizar"].titulo == "En pausa"
    ventana.fijar_analisis(None)
    ventana._acomodar(5000)
    assert ventana.pestanas["analizar"].titulo == "Analizar ahora"
    assert ventana.pestanas["herramientas"].isEnabled()
    assert _compactas(ventana) == {"inicio"}


def test_eliminar_quita_de_la_lista_y_cambia_el_recuento(ventana, tmp_path):
    """REQ-014: la pagina sigue a las marcas y lo eliminado sale de la lista."""
    from core.analisis import Archivo, Resultado
    grupos = []
    for nombre in ("uno", "dos"):
        par = []
        for carpeta in ("a", "b"):
            ruta = tmp_path / "datos" / carpeta / (nombre + ".txt")
            ruta.parent.mkdir(parents=True, exist_ok=True)
            ruta.write_bytes(nombre.encode() * 100)
            info = os.stat(ruta)
            par.append(Archivo(str(ruta), info.st_size, info.st_mtime, info.st_mtime, False))
        grupos.append(par)
    resultado = Resultado(grupos=grupos)
    ventana.duplicados.fijar(resultado)
    ventana.eliminar.fijar(resultado)
    ventana.fijar_recuentos(4, 0)
    pagina = ventana.eliminar
    assert not pagina.boton.isEnabled()
    ventana.duplicados.modelo.conmutar(1)           # marca la copia de "uno"
    assert pagina.boton.isEnabled() and pagina.estado.text() == "1 Archivo(s) Marcado(s)"
    pagina.casillas["papelera"].setChecked(False)   # sin tocar la Papelera real (D-06)
    pagina.casillas["shell"].setChecked(False)
    pagina.confirmar = lambda *a: True
    pagina.boton.click()
    pagina.esperar()
    assert ventana.duplicados.modelo.rowCount() == 2
    assert ventana.pestanas["archivos"].subtitulo() == "2 archivos"
    assert not pagina.boton.isEnabled()
