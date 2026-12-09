"""Pagina Buscando (REQ-006): resumen, avisos, analisis en su hilo y graficos."""

import ctypes
import os
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent                      # noqa: E402
from PySide6.QtWidgets import QApplication             # noqa: E402

from core import ajustes, analisis, hashes             # noqa: E402
from gui import buscando, tema                         # noqa: E402
from gui.ventana import Ventana                        # noqa: E402


@pytest.fixture(autouse=True)
def app():
    app = QApplication.instance() or QApplication([])
    tema.aplicar(app)
    return app


@pytest.fixture
def carpetas(tmp_path):
    """Carpeta de ajustes y dos carpetas gemelas con tres archivos cada una."""
    (tmp_path / "ajustes").mkdir()
    for gemela in ("uno", "dos"):
        (tmp_path / gemela).mkdir()
        for i in range(3):
            (tmp_path / gemela / ("foto%d.png" % i)).write_bytes(bytes([i]) * (100 + i))
    return tmp_path


@pytest.fixture
def ventana(carpetas):
    ventana = Ventana(carpetas / "ajustes")
    yield ventana
    _destruir(ventana)


def _destruir(ventana):
    """Sin esto las ventanas se acumulan y cada tema.aplicar las vuelve a estilar."""
    ventana.buscando.detener()
    ventana.deleteLater()
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def _esperar(pagina, mientras=lambda pagina: pagina.estado is not None):
    limite = time.monotonic() + 10
    while mientras(pagina):
        assert time.monotonic() < limite, "el analisis no termino"
        QApplication.processEvents()


def _analizar(ventana, *nombres):
    for nombre in nombres:
        ventana.ubicacion.anadir(ventana.ubicacion._carpeta.parent / nombre)
    ventana.buscando.analizar()
    _esperar(ventana.buscando)
    return ventana.buscando


def test_resumen_cuenta_las_rutas_incluidas(ventana, carpetas):
    pagina = ventana.buscando
    ventana.ubicacion.anadir(carpetas / "uno")
    pagina.actualizar()
    assert pagina.linea_rutas.texto() == "1 carpeta de inicio en la siguiente unidad:"
    excluida = ventana.ubicacion.anadir(carpetas / "dos")
    ventana.ubicacion.anadir(carpetas / "ajustes")
    ventana.ubicacion.conmutar(excluida, "incluida")
    pagina.actualizar()
    assert pagina.linea_rutas.texto() == "2 carpetas de inicio en las siguientes unidades:"
    assert pagina.unidades == [str(carpetas)[:2].upper() + "\\"]
    ventana.criterios.metodo.setCurrentText("SHA-256")
    pagina.actualizar()
    assert pagina.linea_metodo.texto() == "Modo Regular: Contenido exacto <i>(SHA-256)</i>"


def test_ruta_inexistente_avisa(ventana, carpetas):
    pagina = ventana.buscando
    ventana.ubicacion.anadir(carpetas / "uno")
    ventana.ubicacion.anadir(carpetas / "no-existe")
    pagina.actualizar()
    assert pagina.avisos == [
        str(carpetas / "no-existe") + "\\ - Esta ruta de búsqueda no es válida"]
    assert pagina.boton_analizar.isEnabled()


def test_sin_rutas_no_se_puede_analizar(ventana):
    pagina = ventana.buscando
    assert pagina.linea_rutas.texto() == "Por favor, seleccione una carpeta"
    assert pagina.avisos == [buscando.SIN_RUTAS]
    assert not pagina.boton_analizar.isEnabled()
    pagina.analizar()
    assert pagina.estado is None
    assert not (pagina.boton_pausa.isEnabled() or pagina.boton_cancelar.isEnabled())


def test_al_terminar_la_ventana_recibe_los_recuentos(ventana):
    pagina = _analizar(ventana, "uno", "dos")
    assert len(pagina.resultado.grupos) == 3
    assert pagina.cabecera.titulo() == "Análisis terminado"
    assert [linea.texto() for linea in pagina.lineas[:4]] == [
        "6 archivo(s) analizados en 2 carpeta(s) (606 Bytes)", "3 grupos de duplicados",
        "6 archivos tienen duplicados (606 Bytes)", "1 grupo de carpetas (606 Bytes)"]
    assert pagina.lineas[4].texto() == buscando.SIGUIENTE_PASO
    assert pagina.tiempo.text() == "Ninguna"
    assert [fase.contador.text() for fase in pagina._fases] == [""] + ["6 / 6"] * 5 + ["1 / 1"]
    assert ventana.pestanas["archivos"].subtitulo() == "6 archivos"
    assert not ventana.pestanas["archivos"].isHidden()
    assert ventana.pestanas["carpetas"].subtitulo() == "1 Grupo de Carpeta"   # REQ-019
    assert not ventana.pestanas["carpetas"].isHidden()
    assert pagina.boton_analizar.isEnabled()


def test_sin_duplicados_la_banda_queda_sin_resultados(ventana):
    pagina = _analizar(ventana, "uno")
    assert pagina.lineas[1].texto() == "0 grupos de duplicados"
    assert pagina.lineas[4].texto() == buscando.SIN_DUPLICADOS
    assert len(pagina._fases) == 3                 # la ultima, la de carpetas (REQ-019)
    assert ventana.pestanas["archivos"].isHidden()


def test_ir_a_resultados_activa_archivos_duplicados(ventana):
    ventana.buscando.ir_a_resultados.setChecked(True)
    _analizar(ventana, "uno", "dos")
    assert ventana.pestanas["archivos"].isChecked()


def test_cancelar_descarta_el_resultado_anterior(ventana, monkeypatch):
    pagina = _analizar(ventana, "uno", "dos")
    assert not ventana.pestanas["archivos"].isHidden()
    original = hashes.hash_de_archivo

    def lento(*a, **k):
        time.sleep(0.05)
        return original(*a, **k)

    monkeypatch.setattr(hashes, "hash_de_archivo", lento)
    pagina.analizar()
    assert pagina.estado == "buscando"
    assert ventana.pestanas["archivos"].isHidden()
    assert ventana.pestanas["analizar"].titulo == "Buscando"
    assert not ventana.pestanas["herramientas"].isEnabled()
    assert not pagina.boton_analizar.isEnabled() and pagina.boton_cancelar.isEnabled()
    _esperar(pagina, lambda pagina: pagina._listado is None)
    pagina.pausar()
    assert pagina.estado == "pausa"
    assert pagina.cabecera.titulo() == "Buscando - En pausa"
    assert ventana.pestanas["analizar"].titulo == "En pausa"
    pagina.cancelar()
    _esperar(pagina)
    assert pagina.resultado is None
    assert pagina.cabecera.titulo() == "Búsqueda cancelada"
    assert ventana.pestanas["archivos"].isHidden()
    assert ventana.pestanas["analizar"].titulo == "Analizar ahora"
    assert ventana.pestanas["herramientas"].isEnabled()
    assert not pagina.pestana_duplicados.isEnabled() and pagina.pestana_tipo.isEnabled()


def test_carpeta_oculta_muestra_la_nota_de_omitidos(ventana, carpetas):
    pagina = _analizar(ventana, "uno", "dos")
    assert pagina.nota_omitidos.isHidden()
    oculta = carpetas / "uno" / "oculta"
    oculta.mkdir()
    ctypes.windll.kernel32.SetFileAttributesW(str(oculta), 2)      # FILE_ATTRIBUTE_HIDDEN
    pagina.analizar()
    _esperar(pagina)
    assert pagina.resultado.omitidos == [str(oculta)]
    assert not pagina.nota_omitidos.isHidden()
    assert pagina.nota_omitidos.texto() == buscando.OMITIDOS

def test_las_casillas_se_recuerdan(carpetas):
    ventana = Ventana(carpetas / "ajustes")
    pagina = ventana.buscando
    assert not pagina.impedir.isChecked() and not pagina.ir_a_resultados.isChecked()
    assert pagina.carpetas.isChecked() and pagina.carpetas.isEnabled()      # REQ-019
    pagina.ir_a_resultados.setChecked(True)
    assert ajustes.leer(carpetas / "ajustes")["ir_a_resultados"] is True
    assert ajustes.leer(carpetas / "ajustes")["impedir_suspension"] is False
    otra = Ventana(carpetas / "ajustes")
    assert otra.buscando.ir_a_resultados.isChecked()
    _destruir(ventana)
    _destruir(otra)


def test_copiar_datos_es_csv(ventana):
    pagina = _analizar(ventana, "uno", "dos")
    assert buscando.csv_de_tipos(pagina.resultado) == "Tipo de archivo,Tamaño\r\nPNG,606\r\n"
    pagina.copiar_datos()
    assert QApplication.clipboard().text().splitlines() == ["Tipo de archivo,Tamaño", "PNG,606"]


def test_mas_de_14_tipos_se_agrupan_en_otros():
    tipos = {"E%02d" % i: 1000 - i for i in range(16)} | {"": 5000}
    r = analisis.Resultado(por_extension=tipos)
    sectores = buscando.sectores_de_tipos(r)
    assert len(sectores) == 15
    assert sectores[0] == (".", "4,88 KB", 5000, tema.CHART_SERIES[0])
    assert sectores[-1] == ("Otros", "2,89 KB", 987 + 986 + 985, tema.CHART_OTHER)


def test_grafico_de_duplicados_sin_sectores_vacios(ventana):
    pagina = _analizar(ventana, "uno", "dos")
    assert [(nombre, valor) for nombre, valor, _, _ in
            buscando.sectores_de_duplicados(pagina.resultado)] == [
        ("Archivos duplicados (copias)", "3"), ("Archivos duplicados (originales)", "3")]
    pagina.pestana_duplicados.setChecked(True)
    assert pagina.copiar.isHidden()
    assert len(pagina.grafico.sectores) == 2


def test_reloj():
    assert [buscando.reloj(s) for s in (0, 0.9, 9, 3725)] == [
        "Ninguna", "Ninguna", "00:00:09", "01:02:05"]


def test_sin_buscar_carpetas_no_hay_grupos_de_carpetas(ventana):
    ventana.buscando.carpetas.setChecked(False)
    pagina = _analizar(ventana, "uno", "dos")
    assert pagina.lineas[3].texto() == "0 grupos de carpetas (0 Bytes)"
    assert len(pagina._fases) == 6 and ventana.pestanas["carpetas"].isHidden()
    assert pagina.carpetas.isEnabled()                 # deshabilitada solo durante el analisis


def test_ignorar_contenido_sin_criterios_avisa_y_no_analiza(ventana, carpetas):
    ventana.ubicacion.anadir(carpetas / "uno")
    ventana.criterios.ignorar.radio.setChecked(True)
    pagina = ventana.buscando
    pagina.actualizar()
    assert pagina.linea_metodo.texto() == "Modo Regular (Ignorar contenido)"
    assert pagina.sin_condicion and not pagina.boton_analizar.isEnabled()
    pagina.analizar()
    assert pagina.estado is None and pagina.resultado is None
    ventana.criterios.mismo_nombre.setChecked(True)
    pagina.actualizar()
    assert pagina.boton_analizar.isEnabled()


def test_resumen_de_filtros(ventana):
    criterios = ventana.criterios
    criterios.todas_las_extensiones.setChecked(False)
    criterios.incluir.setText("jpg;png")
    criterios.cualquier_tamano.setChecked(False)
    criterios.minimo.setText("10")
    ventana.buscando.actualizar()
    assert ventana.buscando.linea_filtro.texto() == "Incluir: jpg;png · Tamaño: 10 KB - sin límite"