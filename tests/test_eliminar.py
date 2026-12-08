"""Pagina Eliminar archivo (REQ-014): estado sin y con marcas, casillas y la accion."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent                      # noqa: E402
from PySide6.QtWidgets import QApplication             # noqa: E402

from core import ajustes                               # noqa: E402
from core.analisis import Archivo, Resultado           # noqa: E402
from gui import eliminar, tema                         # noqa: E402
from gui.eliminar import Eliminar                      # noqa: E402

SIN = "No hay archivos marcados para eliminar."


@pytest.fixture(autouse=True)
def app():
    app = QApplication.instance() or QApplication([])
    tema.aplicar(app)
    return app


@pytest.fixture
def pagina(tmp_path):
    pagina = Eliminar(tmp_path / "ajustes")
    yield pagina
    pagina.deleteLater()
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def _resultado(tmp_path):
    grupos = []
    for nombre in ("uno", "dos"):
        par = []
        for carpeta in ("a", "b"):
            ruta = tmp_path / "datos" / carpeta / (nombre + ".txt")
            ruta.parent.mkdir(parents=True, exist_ok=True)
            ruta.write_bytes(b"z" * 1024)
            info = os.stat(ruta)
            par.append(Archivo(str(ruta), 1024, info.st_mtime, info.st_mtime, False))
        grupos.append(par)
    return Resultado(grupos=grupos)


def test_sin_marcas_botones_deshabilitados_e_insignia(pagina, tmp_path):
    pagina.fijar(_resultado(tmp_path))
    assert not pagina.boton.isEnabled()
    assert pagina.insignia.text() == SIN
    assert pagina.estado.text() == SIN
    assert pagina.textos_del_aviso == [SIN]
    assert not pagina.cancelar.isEnabled() and not pagina.ver_log.isEnabled()


def test_con_marcas_muestra_el_recuento_y_el_desglose_por_unidad(pagina, tmp_path):
    r = _resultado(tmp_path)
    for g in r.grupos:
        g[1].marcado = True
    pagina.fijar(r)
    unidad = os.path.splitdrive(str(tmp_path))[0].upper() + "\\"
    assert pagina.boton.isEnabled()
    assert pagina.estado.text() == "2 Archivo(s) Marcado(s)"
    assert pagina.insignia.text() == "2 Archivo(s) Marcado(s) (2,00 KB)"
    assert pagina.textos_del_aviso == ["2 Archivo(s) Marcado(s) (2,00 KB)", unidad,
                                       "2 archivos (2,00 KB)"]


def test_las_otras_subpestanas_van_deshabilitadas(pagina):
    assert [b.text() for b in pagina.subpestanas] == [t for t, _ in eliminar.SUBPESTANAS]
    assert pagina.subpestanas[0].isChecked() and pagina.subpestanas[0].isEnabled()
    assert pagina.subpestanas[1].isEnabled()            # REQ-015
    assert pagina.subpestanas[2].isEnabled()            # REQ-016
    assert pagina.subpestanas[3].isEnabled()            # REQ-017
    assert pagina.subpestanas[4].isEnabled()            # REQ-018
    pagina.subpestanas[1].click()
    assert pagina.subpaginas.currentIndex() == 1
    pagina.subpestanas[2].click()
    assert pagina.subpaginas.currentIndex() == 2
    pagina.subpestanas[0].click()
    assert pagina.subpaginas.currentIndex() == 0


def test_casillas_por_defecto_marcadas_y_se_recuerdan(tmp_path):
    carpeta = tmp_path / "ajustes"
    primera = Eliminar(carpeta)
    assert all(c.isChecked() for c in primera.casillas.values())
    assert [c.text() for c in primera.casillas.values()] == [t for _, t in eliminar.CASILLAS]
    primera.casillas["papelera"].setChecked(False)
    assert ajustes.leer(carpeta)["eliminar"]["papelera"] is False
    segunda = Eliminar(carpeta)
    assert not segunda.casillas["papelera"].isChecked()
    assert segunda.casillas["proteccion"].isChecked()


def test_casillas_mal_guardadas_vuelven_marcadas(tmp_path):
    carpeta = tmp_path / "ajustes"
    ajustes.guardar({"eliminar": "roto"}, carpeta)
    pagina = Eliminar(carpeta)
    assert all(c.isChecked() for c in pagina.casillas.values())


def test_textos_de_confirmacion():
    assert eliminar.textos_de_confirmacion(14, 1700000, True) == (
        "¿Eliminar 14 archivo(s) (1,62 MB)?", "Se enviarán a la Papelera de reciclaje.")
    assert eliminar.textos_de_confirmacion(1, 10, False)[1] == "Se eliminarán de forma permanente."


def test_decir_no_no_elimina_nada(pagina, tmp_path):
    r = _resultado(tmp_path)
    r.grupos[0][1].marcado = True
    pagina.fijar(r)
    pedidos = []
    pagina.confirmar = lambda n, b, papelera: pedidos.append((n, b, papelera)) or False
    pagina.boton.click()
    assert pedidos == [(1, 1024, True)]
    assert os.path.exists(r.grupos[0][1].ruta)


def test_eliminar_quita_de_la_lista_y_registra(pagina, tmp_path):
    """Sin Papelera ni shell, para no tocar la Papelera real (D-06)."""
    r = _resultado(tmp_path)
    for g in r.grupos:
        g[1].marcado = True
    pagina.fijar(r)
    pagina.casillas["papelera"].setChecked(False)
    pagina.casillas["shell"].setChecked(False)
    ajustes.guardar(dict(ajustes.leer(pagina._carpeta),
                         rutas=[{"ruta": str(tmp_path / "datos")}]), pagina._carpeta)
    quitados = []
    pagina.eliminados.connect(lambda archivos: quitados.extend(archivos))
    pagina.confirmar = lambda *a: True
    pagina.boton.click()
    pagina.esperar()
    assert [a.ruta for a in quitados] == [g[1].ruta for g in r.grupos]
    assert not (tmp_path / "datos" / "b").exists()          # carpeta que quedo vacia
    lineas = pagina.registro.toPlainText().splitlines()
    assert lineas[0] == "Eliminado: %s" % r.grupos[0][1].ruta
    assert lineas[-1] == "2 archivo(s) eliminado(s) (2,00 KB)"
    assert pagina.casillas["papelera"].isEnabled() and not pagina.cancelar.isEnabled()


# ---- Mover/Copiar archivos (REQ-015) ----

def _marcado(tmp_path):
    r = _resultado(tmp_path)
    for g in r.grupos:
        g[1].marcado = True
    return r


def test_mover_copiar_como_10b(pagina, tmp_path):
    assert [c.text() for c in pagina.casillas_traslado.values()] == [
        t for _, t in eliminar.CASILLAS_TRASLADO]
    assert [c.isChecked() for c in pagina.casillas_traslado.values()] == [
        False, True, True, True, True]
    assert pagina.subcarpetas.currentText() == eliminar.SUBCARPETAS[0][1]
    assert pagina.subcarpetas.count() == 2
    pagina.fijar(None)
    assert pagina.insignia_traslado.text() == SIN


def test_mover_copiar_sin_destino_deshabilitado(pagina, tmp_path):
    pagina.fijar(_marcado(tmp_path))
    botones = (pagina.comprobar, pagina.mover, pagina.copiar)
    assert not any(b.isEnabled() for b in botones)
    pagina.destino.setText(str(tmp_path))
    assert all(b.isEnabled() for b in botones)
    pagina.fijar(_resultado(tmp_path))          # sin marcas
    assert not any(b.isEnabled() for b in botones)


def test_mover_copiar_se_recuerda(tmp_path):
    carpeta = tmp_path / "ajustes"
    primera = Eliminar(carpeta)
    primera.destino.setText("D:\\copias")
    primera.subcarpetas.setCurrentIndex(1)
    primera.casillas_traslado["sobrescribir"].setChecked(True)
    primera.casillas_traslado["shell"].setChecked(False)
    assert ajustes.leer(carpeta)["mover_copiar"] == {
        "sobrescribir": True, "shell": False, "saltar": True, "carpetas_vacias": True,
        "proteccion": True, "destino": "D:\\copias", "subcarpetas": "estructura"}
    segunda = Eliminar(carpeta)
    assert segunda.destino.text() == "D:\\copias"
    assert segunda.subcarpetas.currentIndex() == 1
    assert segunda.casillas_traslado["sobrescribir"].isChecked()
    assert not segunda.casillas_traslado["shell"].isChecked()
    assert segunda.casillas["shell"].isChecked()        # las de Eliminar, aparte


def test_comprobar_escribe_en_el_registro(pagina, tmp_path):
    pagina.fijar(_marcado(tmp_path))
    pagina.destino.setText(str(tmp_path / "no_esta"))
    pagina.comprobar.click()
    lineas = pagina.registro.toPlainText().splitlines()
    assert lineas[0].startswith("Problema: la carpeta de destino no existe")
    assert lineas[-1] == "1 problema(s)"


def test_decir_no_no_mueve_nada(pagina, tmp_path):
    r = _marcado(tmp_path)
    pagina.fijar(r)
    pagina.destino.setText(str(tmp_path))
    preguntas = []
    pagina.confirmar_traslado = lambda pregunta, titulo: preguntas.append(pregunta) or False
    pagina.mover.click()
    assert preguntas == ["¿Mover 2 archivo(s) (2,00 KB) a %s?" % tmp_path]
    assert os.path.exists(r.grupos[0][1].ruta)


def test_mover_quita_de_la_lista_y_copiar_no(pagina, tmp_path):
    r = _marcado(tmp_path)
    pagina.fijar(r)
    pagina.casillas_traslado["shell"].setChecked(False)
    for nombre in ("copia", "movidos"):
        (tmp_path / nombre).mkdir()
    quitados = []
    pagina.eliminados.connect(lambda archivos: quitados.extend(archivos))
    pagina.confirmar_traslado = lambda *a: True
    pagina.destino.setText(str(tmp_path / "copia"))
    pagina.copiar.click()
    pagina.esperar()
    assert not quitados and sorted(os.listdir(tmp_path / "copia")) == ["dos.txt", "uno.txt"]
    assert pagina.registro.toPlainText().splitlines()[-1] == "2 archivo(s) copiado(s) (2,00 KB)"
    pagina.destino.setText(str(tmp_path / "movidos"))
    pagina.mover.click()
    pagina.esperar()
    assert [a.ruta for a in quitados] == [g[1].ruta for g in r.grupos]
    assert not os.path.exists(r.grupos[0][1].ruta)
    assert pagina.mover.isEnabled() and not pagina.cancelar.isEnabled()


def test_fallo_duro_avisa(pagina, tmp_path):
    r = _resultado(tmp_path)
    r.grupos[0][1].marcado = True
    os.remove(r.grupos[0][1].ruta)
    pagina.fijar(r)
    pagina.casillas["saltar"].setChecked(False)
    avisos = []
    pagina.avisar = avisos.append
    pagina.confirmar = lambda *a: True
    pagina.boton.click()
    pagina.esperar()
    assert len(avisos) == 1 and "ya no existe" in avisos[0]


# ---- Renombrar archivos (REQ-016) ----

def test_renombrar_como_10c_y_se_recuerda(tmp_path):
    carpeta = tmp_path / "ajustes"
    primera = Eliminar(carpeta)
    assert primera.prefijo.text() == "" and primera.sufijo.text() == "_DUPLICATE"
    assert primera.proteccion_renombrar.isChecked()
    assert primera.insignia_renombrar.text() == SIN
    primera.prefijo.setText("x_")
    assert ajustes.leer(carpeta)["renombrar"] == {"prefijo": "x_", "sufijo": "_DUPLICATE"}
    segunda = Eliminar(carpeta)
    assert segunda.prefijo.text() == "x_"


def test_renombrar_sin_prefijo_ni_sufijo_deshabilitado(pagina, tmp_path):
    assert not pagina.renombrar_boton.isEnabled()           # sin marcas
    pagina.fijar(_marcado(tmp_path))
    assert pagina.renombrar_boton.isEnabled()
    pagina.sufijo.setText("")
    assert not pagina.renombrar_boton.isEnabled()
    pagina.prefijo.setText("p_")
    assert pagina.renombrar_boton.isEnabled()


def test_el_resultado_refleja_los_nombres_nuevos(pagina, tmp_path):
    r = _marcado(tmp_path)
    pagina.fijar(r)
    preguntas, cambios = [], []
    pagina.confirmar_traslado = lambda pregunta, titulo: preguntas.append(pregunta) or True
    pagina.renombrados.connect(lambda c: cambios.extend(c))
    pagina.renombrar_boton.click()
    pagina.esperar()
    assert preguntas == ["¿Renombrar 2 archivo(s)?"]
    assert sorted(os.listdir(tmp_path / "datos" / "b")) == ["dos_DUPLICATE.txt",
                                                            "uno_DUPLICATE.txt"]
    assert [(a, os.path.basename(n)) for a, n in cambios] == [
        (r.grupos[0][1], "uno_DUPLICATE.txt"), (r.grupos[1][1], "dos_DUPLICATE.txt")]
    assert pagina.registro.toPlainText().splitlines()[-1] == "2 archivo(s) renombrado(s)"


# ---- Vincular archivos (REQ-017) ----

def test_vincular_como_10d(pagina, tmp_path):
    assert pagina.subpestanas[3].isEnabled()
    pagina.subpestanas[3].click()
    assert pagina.subpaginas.currentIndex() == 3
    assert pagina.proteccion_vincular.isChecked()
    assert [b.text() for b in pagina.botones_vincular.values()] == [
        "Crear atajos de Windows", "Crear enlaces simbólicos", "Crear Enlace(s)"]
    assert not any(b.isEnabled() for b in pagina.botones_vincular.values())     # sin marcas
    pagina.fijar(_marcado(tmp_path))
    assert all(b.isEnabled() for b in pagina.botones_vincular.values())


def test_vincular_sustituye_y_quita_de_la_lista(pagina, tmp_path):
    r = _marcado(tmp_path)
    pagina.fijar(r)
    pagina.casillas["papelera"].setChecked(False)       # nunca la Papelera real en tests
    pagina.casillas["shell"].setChecked(False)
    preguntas, quitados = [], []
    pagina.confirmar_traslado = lambda pregunta, titulo: preguntas.append(pregunta) or True
    pagina.eliminados.connect(lambda archivos: quitados.extend(archivos))
    pagina.botones_vincular["duro"].click()
    pagina.esperar()
    assert preguntas == ["¿Sustituir 2 archivo(s) por enlaces?"]
    assert [a.ruta for a in quitados] == [g[1].ruta for g in r.grupos]
    assert os.path.samefile(r.grupos[0][0].ruta, r.grupos[0][1].ruta)
    assert pagina.registro.toPlainText().splitlines()[-1] == (
        "2 archivo(s) sustituido(s) por enlaces")


def test_sin_permiso_de_simbolicos_avisa_y_no_pregunta(pagina, tmp_path, monkeypatch):
    r = _marcado(tmp_path)
    pagina.fijar(r)
    monkeypatch.setattr(eliminar.acciones, "simbolicos_permitidos", lambda: False)
    avisos, preguntas = [], []
    pagina.avisar = avisos.append
    pagina.confirmar_traslado = lambda *a: preguntas.append(a) or True
    pagina.botones_vincular["simbolico"].click()
    assert avisos == [eliminar.acciones.SIN_SIMBOLICOS] and not preguntas
    assert sorted(os.listdir(tmp_path / "datos" / "b")) == ["dos.txt", "uno.txt"]

# ---- Exportar (REQ-018) ----

def test_exportar_insignias_con_recuento(pagina, tmp_path):
    pagina.subpestanas[4].click()
    assert pagina.subpaginas.currentIndex() == 4
    assert pagina.insignia_exportar_marcados.text() == SIN
    assert pagina.insignia_exportar_todos.text() == "0 archivos"
    assert pagina.insignia_exportar_carpetas.text() == "0 Grupos de Carpetas"
    assert not pagina.exportar_marcados.isEnabled() and not pagina.exportar_todos.isEnabled()
    assert not pagina.exportar_carpetas.isEnabled()                 # REQ-019
    pagina.fijar(_marcado(tmp_path))
    assert pagina.insignia_exportar_marcados.text() == "2 Archivo(s) Marcado(s) (2,00 KB)"
    assert pagina.insignia_lotes.text() == "2 Archivo(s) Marcado(s) (2,00 KB)"
    assert pagina.insignia_exportar_todos.text() == "4 archivos"
    assert pagina.exportar_marcados.isEnabled() and pagina.exportar_todos.isEnabled()


def test_lotes_sin_plantilla_deshabilitado(tmp_path):
    carpeta = tmp_path / "ajustes"
    primera = Eliminar(carpeta)
    assert primera.plantilla.text() == ""
    primera.fijar(_marcado(tmp_path))
    assert not primera.crear_lotes.isEnabled()
    primera.plantilla.setText("del /file")
    assert primera.crear_lotes.isEnabled()
    assert ajustes.leer(carpeta)["exportar"] == {"plantilla": "del /file"}
    assert Eliminar(carpeta).plantilla.text() == "del /file"


def test_exportar_escribe_el_csv_y_el_lote(pagina, tmp_path):
    r = _marcado(tmp_path)
    pagina.fijar(r)
    destinos = iter([str(tmp_path / "todos.csv"), "", str(tmp_path / "lote.bat")])
    pagina.pedir_destino = lambda titulo, filtro: next(destinos)
    pagina.exportar_todos.click()
    assert (tmp_path / "todos.csv").read_text(encoding="utf-8-sig").count("\n") == 5
    assert pagina.registro.toPlainText() == "4 archivo(s) exportado(s) a %s" % (
        tmp_path / "todos.csv")
    pagina.exportar_marcados.click()                    # cancelado: no escribe nada
    pagina.plantilla.setText("echo /file")
    pagina.crear_lotes.click()
    assert (tmp_path / "lote.bat").read_text(encoding="oem").splitlines() == [
        'echo "%s"' % g[1].ruta for g in r.grupos]
    assert all(os.path.exists(a.ruta) for g in r.grupos for a in g)