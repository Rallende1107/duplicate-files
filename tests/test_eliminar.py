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
    assert not any(b.isEnabled() for b in pagina.subpestanas[1:])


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
