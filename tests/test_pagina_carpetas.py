"""Pagina Carpetas duplicadas (REQ-019): arbol, marcas compartidas, Asistente e informacion."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent                      # noqa: E402
from PySide6.QtWidgets import QApplication             # noqa: E402

from core import ajustes, analisis                     # noqa: E402
from core.rutas import RutaBusqueda                    # noqa: E402
from gui import carpetas as pagina_carpetas, tema      # noqa: E402
from gui.carpetas import Carpetas                      # noqa: E402
from gui.eliminar import Eliminar                      # noqa: E402


@pytest.fixture(autouse=True)
def app():
    app = QApplication.instance() or QApplication([])
    tema.aplicar(app)
    return app


@pytest.fixture
def pagina(tmp_path):
    pagina = Carpetas(tmp_path / "ajustes")
    yield pagina
    pagina.deleteLater()
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def _resultado(tmp_path):
    """Como 13e: gui y gui - copia, con overlay y phone\\overlay."""
    for carpeta in ("gui", "gui - copia"):
        for relativa, contenido in (("a.png", b"a" * 3000), ("b.png", b"b" * 2000),
                                    ("overlay/m.png", b"o" * 500),
                                    ("phone/overlay/m.png", b"p" * 700)):
            ruta = tmp_path / "game" / carpeta / relativa
            ruta.parent.mkdir(parents=True, exist_ok=True)
            ruta.write_bytes(contenido)
    return analisis.analizar([RutaBusqueda(str(tmp_path / "game"))], "MD5", carpetas=True)


def test_arbol_como_09(pagina, tmp_path):
    pagina.fijar(_resultado(tmp_path))
    assert pagina.arbol.topLevelItemCount() == 1
    assert [f.carpeta.ruta for f in pagina.filas] == [str(tmp_path / "game" / "gui"),
                                                      str(tmp_path / "game" / "gui - copia")]
    assert [f.estado() for f in pagina.filas] == ["candado", "candado"]
    assert pagina.estado.text() == pagina_carpetas.SIN_MARCAS
    assert pagina.paginadores[0].texto.text() == "Página 1 / 1"
    assert pagina.barra.recuento.text() == "1 Grupo de Carpeta"
    assert pagina.un_click.isChecked() and not pagina.filtros.isEnabled()
    assert pagina.asistente.isVisibleTo(pagina) and pagina.informacion.isVisibleTo(pagina)


def test_clic_marca_la_carpeta_y_el_estado_la_cuenta(pagina, tmp_path):
    r = _resultado(tmp_path)
    pagina.fijar(r)
    cambios = []
    pagina.cambio.connect(lambda: cambios.append(1))
    copia = pagina.filas[1].carpeta
    pagina._al_pulsar(pagina.item_de(copia))
    assert copia.marcada and pagina.filas[1].estado() == "aspa"
    assert pagina.filas[1].ruta.font().strikeOut()
    assert pagina.estado.text() == ("3 carpeta(s) duplicada(s) marcada(s). (4 archivos - %s)"
                                    % "6,05 KB")
    assert r.marcados == 4 and cambios == [1]


def test_sin_un_click_el_clic_solo_selecciona(tmp_path):
    carpeta = tmp_path / "ajustes"
    primera = Carpetas(carpeta)
    primera.fijar(_resultado(tmp_path))
    primera.un_click.setChecked(False)
    assert ajustes.leer(carpeta)[pagina_carpetas.UN_CLICK] is False
    copia = primera.filas[1].carpeta
    primera._al_pulsar(primera.item_de(copia))
    assert not copia.marcada
    primera.filas[1].marca.click()                  # el aspa/candado si marca
    assert copia.marcada
    assert not Carpetas(carpeta).un_click.isChecked()


def test_informacion_muestra_los_archivos_de_la_carpeta(pagina, tmp_path):
    pagina.fijar(_resultado(tmp_path))
    pagina.arbol.setCurrentItem(pagina.item_de(pagina.filas[0].carpeta))
    assert pagina.informacion.nombres() == ["a.png", "b.png", "overlay\\m.png",
                                            "phone\\overlay\\m.png"]
    pagina.informacion.cerrar.click()
    assert not pagina.informacion.isVisibleTo(pagina) and not pagina.laterales[1].isChecked()
    pagina.laterales[1].click()
    assert pagina.informacion.isVisibleTo(pagina)


def test_asistente_y_deshacer(pagina, tmp_path):
    r = _resultado(tmp_path)
    pagina.fijar(r)
    asistente = pagina.asistente
    assert asistente.estrategia.currentText() == "Todas las carpetas menos una en cada grupo"
    assert asistente.regla.opcion.currentText() == "Nombre de ruta más larga de cada grupo"
    assert not asistente.regla.casilla.isChecked()
    assert asistente.columna_patron.count() == 1
    asistente.regla.casilla.setChecked(True)
    asistente.seleccionar.click()
    gui, copia = (f.carpeta for f in pagina.filas)
    assert copia.marcada and not gui.marcada
    assert pagina.filas[1].estado() == "aspa"
    assert asistente.deshacer.isVisibleTo(asistente)
    asistente.deshacer.click()
    assert r.marcados == 0
    asistente.patron.setText("copia")
    asistente.marcar_patron.click()
    assert copia.marcada
    asistente.invertir.click()
    assert gui.marcada and not copia.marcada
    asistente.desmarcar.click()
    assert r.marcados == 0


def test_actualizar_tras_quitar_archivos(pagina, tmp_path):
    r = _resultado(tmp_path)
    pagina.fijar(r)
    from core import seleccion
    seleccion.quitar(r, [r.grupos[0][0]])           # ya no son gemelas
    pagina.actualizar.click()
    assert pagina.arbol.topLevelItemCount() == 2    # overlay y phone quedan como grupos
    assert pagina.barra.recuento.text() == "2 Grupos de Carpetas"


def test_exportar_carpetas_desde_eliminar(tmp_path):
    r = _resultado(tmp_path)
    eliminar = Eliminar(tmp_path / "ajustes")
    eliminar.fijar(r)
    assert eliminar.insignia_exportar_carpetas.text() == "1 Grupo de Carpeta"
    assert eliminar.exportar_carpetas.isEnabled()
    eliminar.pedir_destino = lambda titulo, filtro: str(tmp_path / "carpetas.csv")
    eliminar.exportar_carpetas.click()
    filas = (tmp_path / "carpetas.csv").read_text(encoding="utf-8-sig").splitlines()
    assert len(filas) == 3 and filas[1].startswith("1;%s;" % (tmp_path / "game" / "gui"))


def test_marcas_compartidas_con_la_lista_de_archivos(tmp_path):
    from gui.ventana import Ventana
    ventana = Ventana(tmp_path / "ajustes")
    r = _resultado(tmp_path)
    ventana.duplicados.fijar(r)
    ventana.carpetas.fijar(r)
    ventana.eliminar.fijar(r)
    copia = ventana.carpetas.filas[1]
    copia.marca.click()
    assert ventana.duplicados.mensaje.text() == "4 Archivo(s) Marcado(s) (6,05 KB)"
    assert ventana.eliminar.insignia.text() == "4 Archivo(s) Marcado(s) (6,05 KB)"
    modelo = ventana.duplicados.modelo
    fila = next(f for f in range(modelo.rowCount()) if modelo.archivo(f).marcado)
    modelo.conmutar(fila)                       # desde la lista: la carpeta ya no esta entera
    assert copia.estado() == "candado"
    assert ventana.carpetas.estado.text() == pagina_carpetas.SIN_MARCAS
    ventana.deleteLater()