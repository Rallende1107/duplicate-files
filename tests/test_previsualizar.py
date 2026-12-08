"""Ventana Previsualizar y paneles a la vez (REQ-011, gui.previsualizar y gui.duplicados)."""

import os
import struct

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QBuffer, QByteArray, QEvent, QIODevice   # noqa: E402
from PySide6.QtGui import QColor, QImage                            # noqa: E402
from PySide6.QtWidgets import QApplication                          # noqa: E402

from core import ajustes                                            # noqa: E402
from core.analisis import Archivo, Resultado                        # noqa: E402
from gui import previsualizar, tema                                 # noqa: E402
from gui.duplicados import Duplicados                               # noqa: E402


@pytest.fixture(autouse=True)
def app():
    app = QApplication.instance() or QApplication([])
    tema.aplicar(app)
    return app


def _jpg_girado():
    """320 x 200 con EXIF Orientation = 6, como la muestra de SPEC 12.16."""
    img = QImage(320, 200, QImage.Format.Format_RGB32)
    img.fill(QColor("blue"))
    datos = QByteArray()
    buf = QBuffer(datos)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "JPG")
    jpg = bytes(datos)
    tiff = b"II*\x00" + struct.pack("<I", 8) + struct.pack("<H", 1) + \
        struct.pack("<HHIHH", 0x0112, 3, 1, 6, 0) + struct.pack("<I", 0)
    exif = b"Exif\x00\x00" + tiff
    return jpg[:2] + b"\xFF\xE1" + struct.pack(">H", len(exif) + 2) + exif + jpg[2:]


@pytest.fixture
def carpeta(tmp_path):
    """Grupos: texto, PNG, texto, JPG girado."""
    for sub in ("a", "b"):
        (tmp_path / sub).mkdir()
        (tmp_path / sub / "notas.txt").write_text("hola")
        img = QImage(320, 200, QImage.Format.Format_RGB32)
        img.fill(QColor("red"))
        img.save(str(tmp_path / sub / "rojo.png"))
        (tmp_path / sub / "otro.txt").write_text("adios")
        (tmp_path / sub / "girada.jpg").write_bytes(_jpg_girado())
    return tmp_path


def _resultado(carpeta):
    def grupo(nombre):
        return [Archivo(str(carpeta / sub / nombre), 100, 0.0, 0.0, False, hash="ab")
                for sub in ("b", "a")]
    return Resultado(grupos=[grupo("notas.txt"), grupo("rojo.png"), grupo("otro.txt"),
                             grupo("girada.jpg")])


@pytest.fixture
def pagina(carpeta):
    ajustes_dir = carpeta / "ajustes"
    ajustes_dir.mkdir()
    pagina = Duplicados(ajustes_dir)
    pagina.fijar(_resultado(carpeta))
    yield pagina
    pagina.previa.close()
    pagina.deleteLater()
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def _abierta(pagina, fila=None):
    if fila is not None:
        pagina.lista.selectRow(fila)
    pagina.laterales[1].click()
    return pagina.previa


def test_sigue_a_la_fila_seleccionada(pagina):
    previa = _abierta(pagina, 2)
    assert previa.archivo is pagina.modelo.archivo(2)
    assert previa.grupo.text() == "Grupo 2" and previa.nombre.text() == "rojo.png"
    pagina.lista.selectRow(7)
    assert previa.archivo is pagina.modelo.archivo(7)


def test_sin_seleccion_abre_el_grupo_1(pagina):
    previa = _abierta(pagina)
    assert previa.archivo is pagina.modelo.archivo(0)
    assert previa.grupo.text() == "Grupo 1"


def test_archivo_sin_imagen_muestra_marcador(pagina):
    previa = _abierta(pagina, 0)
    assert previa.nombre.text() == "" and previa.ruta.text() == ""          # 17j
    assert not previa.casillas["ajustar"].isEnabled()
    assert not previa.casillas["orientacion"].isEnabled()
    assert previa.miniaturas == []


def test_flechas_saltan_grupos_sin_imagen(pagina):
    previa = _abierta(pagina, 2)                         # grupo 2: la unica anterior es texto
    assert not previa.anterior.isEnabled() and previa.siguiente.isEnabled()
    previa.siguiente.click()                             # se salta el grupo 3 (texto)
    assert previa.grupo.text() == "Grupo 4"
    assert pagina.lista.currentIndex().row() == 6        # y lo selecciona en la lista
    assert not previa.siguiente.isEnabled()
    previa.anterior.click()
    assert previa.grupo.text() == "Grupo 2"


def test_flecha_sin_grupo_con_imagen_deshabilitada(pagina):
    previa = _abierta(pagina, 0)
    assert not previa.anterior.isEnabled() and previa.siguiente.isEnabled()


def test_pulsar_miniatura_selecciona_en_la_lista(pagina):
    previa = _abierta(pagina, 2)
    assert [m.archivo for m in previa.miniaturas] == [pagina.modelo.archivo(2),
                                                      pagina.modelo.archivo(3)]
    previa.miniaturas[1].mousePressEvent(None)
    assert pagina.lista.currentIndex().row() == 3
    assert previa.archivo is pagina.modelo.archivo(3)


def test_miniaturas_no_se_repiten_al_refrescar(pagina):
    previa = _abierta(pagina, 2)
    previa.casillas["etiquetas"].setChecked(True)
    pagina.lista.selectRow(3)
    assert len(previa.miniaturas) == 2
    assert previa.lista_miniaturas.count() == 3                 # las dos y el relleno


def test_marcar_desde_la_ventana_marca_en_la_lista(pagina):
    previa = _abierta(pagina, 2)
    previa.marca.click()
    assert pagina.modelo.archivo(2).marcado
    assert pagina.mensaje.text().startswith("1 Archivo(s) Marcado(s)")      # al momento
    previa.miniaturas[1].casilla.click()
    assert pagina.modelo.archivo(3).marcado


def test_orientacion_correcta_gira_la_imagen(pagina):
    previa = _abierta(pagina, 6)
    girada = previa.leida(pagina.modelo.archivo(6).ruta)
    assert (girada.width(), girada.height()) == (200, 320)
    previa.casillas["orientacion"].setChecked(False)
    tal_cual = previa.leida(pagina.modelo.archivo(6).ruta)
    assert (tal_cual.width(), tal_cual.height()) == (320, 200)


def test_sin_miniaturas_desaparece_el_deslizante(pagina):
    previa = _abierta(pagina, 2)
    assert previa.deslizante.isVisible() and previa.columna_scroll.isVisible()
    previa.casillas["miniaturas"].setChecked(False)
    assert not previa.deslizante.isVisible() and not previa.flechas.isVisible()
    assert not previa.columna_scroll.isVisible()


def test_deslizante_cambia_el_tamano_de_las_miniaturas(pagina):
    previa = _abierta(pagina, 2)
    previa.deslizante.setValue(150)
    assert previa.miniaturas[0].dibujo.pixmap().deviceIndependentSize().width() == 150


def test_etiquetas_ruta_sin_barra_final(pagina, carpeta):
    previa = _abierta(pagina, 6)
    previa.casillas["etiquetas"].setChecked(True)
    assert previa.tabla.isVisible()
    filas = {previa.tabla.item(i, 0).text(): previa.tabla.item(i, 1).text()
             for i in range(previa.tabla.rowCount())}
    assert filas["Archivo:"] == "girada.jpg"
    assert filas["Ruta:"] == str(carpeta / "b")
    assert filas["Tamaño:"] == "320 x 200"                 # el guardado, aunque se vea girada
    assert filas["Profundidad:"] == "24 Bit"


def test_casillas_se_recuerdan(pagina, carpeta):
    _abierta(pagina, 2).casillas["etiquetas"].setChecked(True)
    assert ajustes.leer(carpeta / "ajustes")["previsualizar"] == {
        "ajustar": True, "orientacion": True, "etiquetas": True, "miniaturas": True}
    otra = Duplicados(carpeta / "ajustes")
    assert otra.previa.casillas["etiquetas"].isChecked()
    otra.deleteLater()


def test_casillas_mal_guardadas_valen_las_de_dcp(carpeta):
    ajustes.guardar({"previsualizar": {"etiquetas": "si", "ajustar": False}}, carpeta)
    pagina = Duplicados(carpeta)
    assert pagina.previa.valores() == {"ajustar": False, "orientacion": True,
                                       "etiquetas": False, "miniaturas": True}
    pagina.deleteLater()


def test_pdf_y_svg_muestran_marcador():
    assert previsualizar.es_imagen("x.PNG") and previsualizar.es_imagen("x.avif")
    assert not previsualizar.es_imagen("x.pdf") and not previsualizar.es_imagen("x.svg")


def test_abre_avif(tmp_path):
    from PIL import Image
    ruta = tmp_path / "x.avif"
    Image.new("RGB", (64, 32), "green").save(ruta)
    leida, guardado = previsualizar.cargar(str(ruta), True)
    assert guardado == (64, 32) and (leida.width(), leida.height()) == (64, 32)


def test_previsualizar_y_reproductor_son_excluyentes(pagina):
    pagina.laterales[2].click()
    assert pagina.reproductor.isVisible() or not pagina.reproductor.isHidden()
    pagina.laterales[1].click()
    assert pagina.reproductor.isHidden() and not pagina.laterales[2].isChecked()
    pagina.laterales[2].click()
    assert not pagina.previa.isVisible() and not pagina.laterales[1].isChecked()


def test_cerrar_previsualizar_suelta_el_boton(pagina):
    previa = _abierta(pagina, 2)
    assert pagina.laterales[1].isChecked() and pagina.lista.property("previa")
    previa.close()
    assert not pagina.laterales[1].isChecked() and not pagina.lista.property("previa")


def test_busqueda_convive_con_los_demas(pagina):
    pagina.laterales[3].click()
    pagina.laterales[2].click()
    assert not pagina.busqueda.isHidden() and not pagina.reproductor.isHidden()
    pagina.laterales[1].click()
    assert not pagina.busqueda.isHidden()
    assert [b.isChecked() for b in pagina.laterales[1:4]] == [True, False, True]


def test_reproductor_ampliar_y_contraer(pagina):
    pagina.laterales[2].click()
    r = pagina.reproductor
    assert all(not b.isEnabled() for b in r.controles)          # Modo Regular (17l)
    r.ampliar.click()
    assert r.flotante() and r.windowTitle() == "Reproductor multimedia"
    r.ampliar.click()
    assert not r.flotante() and not r.isHidden()
    r.ampliar.click()
    r.close()                                                    # su "✕" cierra el reproductor
    assert not pagina.laterales[2].isChecked() and not r.flotante()


def test_f4_abre_previsualizar(pagina):
    pagina.lista.selectRow(2)
    pagina.atajos["F4"].activated.emit()
    assert pagina.previa.isVisible() and pagina.laterales[1].isChecked()
