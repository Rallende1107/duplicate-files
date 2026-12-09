"""Pagina Archivos duplicados (REQ-007): filas, fondos, marcas y barra de estado."""

import os
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent                      # noqa: E402
from PySide6.QtWidgets import QApplication             # noqa: E402

from core import ajustes                               # noqa: E402
from core.analisis import Archivo, Resultado           # noqa: E402
from gui import duplicados, tema                       # noqa: E402
from gui.duplicados import Duplicados                  # noqa: E402

CREADO = time.mktime((2026, 12, 4, 23, 40, 25, 0, 0, -1))
TERMINADO = time.mktime((2026, 12, 6, 18, 28, 0, 0, 0, -1))        # domingo


@pytest.fixture(autouse=True)
def app():
    app = QApplication.instance() or QApplication([])
    tema.aplicar(app)
    return app


def _resultado():
    """Tres grupos de dos; la copia de "b" esta protegida."""
    grupos = [[Archivo("C:\\a\\%s.png" % nombre, tamano, CREADO, CREADO, False, hash="ab12"),
               Archivo("C:\\b\\%s.png" % nombre, tamano, CREADO, CREADO, True, hash="ab12")]
              for nombre, tamano in (("uno", 1024), ("dos", 2048), ("tres", 4096))]
    return Resultado(grupos=grupos, terminado=TERMINADO)


@pytest.fixture
def pagina(tmp_path):
    pagina = Duplicados(tmp_path)
    pagina.fijar(_resultado())
    yield pagina
    pagina.deleteLater()
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def test_fila_marcada_tacha_todas_las_columnas(pagina):
    modelo = pagina.modelo
    modelo.conmutar(0)
    rol = duplicados.Qt.ItemDataRole.FontRole
    for columna in range(1, modelo.columnCount()):
        fuente = modelo.data(modelo.index(0, columna), rol)
        assert fuente.strikeOut() and fuente.italic()
        assert modelo.data(modelo.index(1, columna), rol) is None


def _fila(modelo, fila):
    return [modelo.texto(fila, columna) for columna in range(modelo.columnCount())]


def test_columnas_en_el_orden_de_dcp(pagina):
    modelo = pagina.modelo
    assert [modelo.headerData(c, duplicados.Qt.Orientation.Horizontal)
            for c in range(modelo.columnCount())] == [
        "", "Nombre de archivo", "Ruta", "Unidad", "G", "Tamaño", "Creado", "Modificado",
        "Tipo de Archivo", "Hash", "Enlaces"]
    fila = _fila(modelo, 0)
    assert fila[:6] == ["", "uno.png", "C:\\a\\", "C:\\", "1", "1,00 KB"]
    assert fila[8] == duplicados.tipo_de_archivo(".png") != ""
    assert fila[9] == "ab12" and fila[10] == ""
    assert pagina.lista.isColumnHidden(duplicados.ENLACES)     # sin contar (REQ-020 D-03)


def test_columna_enlaces_si_se_contaron(pagina):
    resultado = _resultado()
    resultado.con_enlaces = True
    resultado.grupos[0][0].enlaces = 2
    pagina.fijar(resultado)
    assert not pagina.lista.isColumnHidden(duplicados.ENLACES)
    assert pagina.modelo.texto(0, duplicados.ENLACES) == "2"
    combo = pagina.busqueda.columna
    assert combo.model().item(combo.findText("Enlaces")).isEnabled()
    patron = pagina.panel.columna_patron
    assert patron.model().item(patron.findText("Enlaces")).isEnabled()
    pagina.fijar(_resultado())
    assert not combo.model().item(combo.findText("Enlaces")).isEnabled()


def test_g_numera_los_grupos_desde_uno(pagina):
    assert [pagina.modelo.texto(f, duplicados.GRUPO) for f in range(6)] == list("112233")


def test_fechas_con_el_formato_de_dcp(pagina):
    assert pagina.modelo.texto(0, duplicados.CREADO) == "04-12-2026 23:40:25"
    assert pagina.modelo.texto(0, duplicados.MODIFICADO) == "04-12-2026 23:40:25"


def test_una_fila_por_archivo_en_orden_de_grupo(pagina):
    modelo = pagina.modelo
    assert modelo.rowCount() == 6
    assert [modelo.archivo(f).ruta for f in range(6)] == [
        a.ruta for grupo in modelo.resultado.grupos for a in grupo]
    assert [modelo.empieza_grupo(f) for f in range(6)] == [False, False, True, False, True,
                                                           False]


def test_fondo_alterna_en_cada_grupo(pagina):
    blanco, celeste = tema.BACKGROUND_CONTENT, tema.STATE_GROUP_ALT
    assert [pagina.modelo.fondo(f) for f in range(6)] == [blanco, blanco, celeste, celeste,
                                                          blanco, blanco]


def test_sin_sombreado_de_grupos_todo_va_en_blanco(pagina):
    pagina.sombreado_grupos.setChecked(False)
    assert {pagina.modelo.fondo(f) for f in range(6)} == {tema.BACKGROUND_CONTENT}
    pagina.sombreado_filas.setChecked(True)
    gris = tema.BACKGROUND_PANEL_MUTED
    assert [pagina.modelo.fondo(f) for f in range(4)] == [tema.BACKGROUND_CONTENT, gris] * 2


def test_clic_en_la_casilla_de_un_protegido_no_marca(pagina):
    modelo = pagina.modelo
    assert (modelo.casilla(0), modelo.casilla(1)) == ("casilla", "candado")
    pagina.lista.clicked.emit(modelo.index(1, duplicados.CASILLA))
    assert modelo.casilla(1) == "candado" and modelo.resultado.marcados == 0
    pagina.lista.clicked.emit(modelo.index(0, duplicados.NOMBRE))      # fuera de la casilla
    assert modelo.resultado.marcados == 0
    pagina.lista.clicked.emit(modelo.index(0, duplicados.CASILLA))
    assert modelo.casilla(0) == "aspa"
    fuente = modelo.data(modelo.index(0, duplicados.RUTA), duplicados.Qt.ItemDataRole.FontRole)
    assert fuente.italic() and fuente.strikeOut()
    pagina.lista.clicked.emit(modelo.index(0, duplicados.CASILLA))
    assert modelo.casilla(0) == "casilla"


def test_mensaje_de_estado_con_cero_y_con_marcas(pagina):
    assert pagina.mensaje.text() == "No hay archivos marcados para eliminar."
    pagina.modelo.conmutar(0)
    pagina.modelo.conmutar(2)
    assert pagina.mensaje.text() == "2 Archivo(s) Marcado(s) (3,00 KB)"
    pagina.fijar(_resultado())          # analisis nuevo: sin marcas
    assert pagina.mensaje.text() == "No hay archivos marcados para eliminar."


def test_barra_de_estado_muestra_recuento_tamano_y_fecha_en_espanol(pagina):
    barra = pagina.barra
    assert barra.modo.text() == "Modo Regular (Hash)"
    assert (barra.recuento.text(), barra.tamano.text()) == ("6 archivos", "14,0 KB")
    assert barra.fecha.text() == "domingo, 6 de diciembre de 2026"
    assert barra.seleccion.text() == "0 Seleccionado"
    pagina.lista.selectRow(1)
    assert barra.seleccion.text() == "1 Seleccionado"


def test_los_sombreados_se_guardan_y_se_recuperan(pagina, tmp_path):
    assert not pagina.sombreado_filas.isChecked() and pagina.sombreado_grupos.isChecked()
    assert pagina.detalles.isChecked() and not pagina.miniaturas.isChecked()    # REQ-012
    pagina.sombreado_filas.setChecked(True)
    pagina.sombreado_grupos.setChecked(False)
    assert ajustes.leer(tmp_path)["sombreado_filas"] is True
    assert ajustes.leer(tmp_path)["sombreado_grupos"] is False
    otra = Duplicados(tmp_path)
    assert otra.sombreado_filas.isChecked() and not otra.sombreado_grupos.isChecked()
    otra.deleteLater()


def test_controles_de_reqs_posteriores_van_deshabilitados(pagina):
    assert pagina.asistente.isEnabled() and pagina.filtros.isEnabled()  # REQ-008, REQ-010
    assert all(m.isEnabled() for m in pagina.modos)                    # REQ-012
    assert pagina.modos[0].isChecked()
    assert [boton.isEnabled() for boton in pagina.laterales] == [True] * 4 + [False]  # REQ-011
