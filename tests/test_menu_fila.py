"""Menu de fila y atajos de Archivos duplicados (REQ-009)."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent                      # noqa: E402
from PySide6.QtWidgets import QApplication             # noqa: E402

from core import ajustes                               # noqa: E402
from core.analisis import Archivo, Resultado           # noqa: E402
from gui import duplicados, menu_fila, tema            # noqa: E402
from gui.duplicados import Duplicados                  # noqa: E402

M = "C:\\m\\"


@pytest.fixture(autouse=True)
def app():
    app = QApplication.instance() or QApplication([])
    tema.aplicar(app)
    return app


def _resultado():
    """Como la muestra de SPEC 12.14 (carpetas a, b y b/n2/n3): 11 archivos en 5 grupos."""
    def grupo(*rutas):
        return [Archivo(M + r, 1024, 0.0, 0.0, False) for r in rutas]
    return Resultado(grupos=[
        grupo("b\\n2\\n3\\azul.png", "a\\azul.png"),
        grupo("b\\informe.txt", "a\\informe.txt"),
        grupo("b\\n2\\n3\\notas.txt", "a\\notas.txt"),
        grupo("b\\rojo.png", "b\\n2\\n3\\rojo.png", "a\\rojo.png"),
        grupo("b\\tono.wav", "a\\tono.wav"),
    ])


@pytest.fixture
def pagina(tmp_path):
    pagina = Duplicados(tmp_path)
    pagina.fijar(_resultado())
    yield pagina
    pagina.deleteLater()
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def _textos(menu):
    return ["—" if a.isSeparator() else a.text() for a in menu.actions()]


def _accion(menu, *camino):
    """La entrada a la que se llega por esos textos (sin el atajo), submenu a submenu."""
    for paso in camino:
        accion = next(a for a in menu.actions() if a.text().split("\t")[0] == paso)
        menu = accion.menu()
    return accion


def _seleccionar(pagina, *filas):
    pagina.lista.clearSelection()
    modo = pagina.lista.selectionMode()
    pagina.lista.setSelectionMode(pagina.lista.SelectionMode.MultiSelection)
    for fila in filas:
        pagina.lista.selectRow(fila)
    pagina.lista.setSelectionMode(modo)


def _filas(pagina):
    modelo = pagina.modelo
    return [modelo.archivo(f).ruta.removeprefix(M) for f in range(modelo.rowCount())]


def _casillas(pagina):
    return [pagina.modelo.casilla(f) for f in range(pagina.modelo.rowCount())]


def test_entradas_en_el_orden_de_dcp(pagina):
    assert _textos(pagina.menu_de(3)) == [
        "Abrir informe.txt\tEnter", "Previsualizar\tF4", "—", "Eliminar informe.txt\tDel",
        "Marcar", "Desmarcar", "Desmarcar todo", "Invertir marcas de selección", "—",
        "Proteger carpeta", "Desproteger carpeta", "—", "Carpetas superiores", "—",
        "Filtros", "Filtrar por la selección - 1 Seleccionado", "Filtrarlo Ruta",
        "Filtrarlo Grupo", "Filtrarlo Tipo de Archivo", "Filtrarlo Archivo comprimido", "—",
        "Lista de ignorados", "Eliminar seleccionados de la lista\tShift+Del",
        "Eliminar Marcados de Lista\tCTRL+Del",
        "Quitar este árbol de carpetas de la lista\tCTRL+Shift+Del", "—",
        "Copiar nombre(s) de ruta/archivo al portapapeles",
        "Mostrar carpeta en el Explorador de Windows\tCTRL+Enter",
        "Enviar a Herramienta hash\tCTRL+H", "—", "Renombrar Archivo\tF2", "—",
        "Actualizar lista\tF5", "Propiedades\tCTRL+P"]
    menu = pagina.menu
    assert len(_textos(_accion(menu, "Marcar").menu())) == 10           # 9 y un separador
    assert len(_textos(_accion(menu, "Desmarcar").menu())) == 8
    assert _textos(_accion(menu, "Copiar nombre(s) de ruta/archivo al portapapeles").menu()) \
        == ["Ruta + Nombre de archivo\tF6", "Ruta\tCTRL+F6", "Nombre de archivo\tShift+F6"]


def test_menu_de_varias_filas(pagina):
    _seleccionar(pagina, 0, 2, 3)
    assert _textos(pagina.menu_de(2)) == [
        "3 Seleccionado", "Abrir 3 Seleccionado", "—", "Eliminar 3 Seleccionado\tDel",
        "Marcar todos los seleccionados", "Desmarcar todos los seleccionados", "—",
        "Filtros", "Filtrar por la selección - 3 Seleccionado", "—",
        "Lista de ignorados", "Eliminar seleccionados de la lista\tShift+Del", "—",
        "Copiar nombre(s) de ruta/archivo al portapapeles",
        "Enviar a Herramienta hash\tCTRL+H", "Actualizar lista\tF5", "Propiedades\tCTRL+P"]
    _accion(pagina.menu, "Marcar todos los seleccionados").trigger()
    assert [f for f, c in enumerate(_casillas(pagina)) if c == "aspa"] == [0, 2, 3]
    _seleccionar(pagina, 0, 2)
    _accion(pagina.menu_de(0), "Desmarcar todos los seleccionados").trigger()
    assert [f for f, c in enumerate(_casillas(pagina)) if c == "aspa"] == [3]


def test_lo_de_otros_req_va_deshabilitado(pagina):
    menu = pagina.menu_de(3)
    apagadas = [a.text().split("\t")[0] for a in menu.actions()
                if not a.isSeparator() and not a.isEnabled()]
    assert apagadas == [
        "Eliminar informe.txt", "Filtrarlo Archivo comprimido",
        "Lista de ignorados", "Enviar a Herramienta hash"]           # Renombrar: REQ-016
    zip_ = "Marcar todos los archivos que se encuentran en este archivo Zip"
    assert not _accion(menu, "Marcar", zip_).isEnabled()
    nivel = ("Carpetas superiores", "C:\\m\\")
    assert _accion(menu, *nivel, "Filtrarlo").isEnabled()                    # REQ-010
    assert not _accion(menu, *nivel, "Añadir esta carpeta a la lista de ignorados").isEnabled()
    _seleccionar(pagina, 0, 1)
    assert [a.text().split("\t")[0] for a in pagina.menu_de(0).actions()
            if not a.isSeparator() and not a.isEnabled()] == [
        "2 Seleccionado", "Eliminar 2 Seleccionado", "Lista de ignorados",
        "Enviar a Herramienta hash"]
    for teclas in ("Del", "Ctrl+H"):
        assert teclas not in pagina.atajos                          # D-04
    assert "F4" in pagina.atajos and "F2" in pagina.atajos          # REQ-011, REQ-016


def test_carpetas_superiores_sin_la_propia(pagina):
    assert menu_fila.superiores(M + "b\\n2\\n3\\azul.png") == [
        "C:\\", "C:\\m", "C:\\m\\b", "C:\\m\\b\\n2"]
    superiores = _accion(pagina.menu_de(0), "Carpetas superiores").menu()
    assert _textos(superiores) == ["C:\\", "C:\\m\\", "C:\\m\\b\\", "C:\\m\\b\\n2\\"]
    nivel = superiores.actions()[2].menu()
    assert _textos(nivel) == [
        "Marcar", "Filtrarlo", "Quitar este árbol de carpetas de la lista",
        "Proteger carpeta", "Desproteger carpeta",
        "Añadir esta carpeta a la lista de ignorados"]
    assert len(_textos(nivel.actions()[0].menu())) == 6
    _accion(nivel, "Marcar", "Marcar todos los archivos encontrados en esta carpeta").trigger()
    assert [f for f, c in zip(_filas(pagina), _casillas(pagina)) if c == "aspa"] == [
        "b\\informe.txt", "b\\rojo.png", "b\\tono.wav"]
    _accion(nivel, "Quitar este árbol de carpetas de la lista").trigger()
    assert pagina.modelo.rowCount() == 0        # sin b\ ni sus subcarpetas no queda grupo


def test_archivo_en_la_raiz_no_tiene_carpetas_superiores(pagina):
    pagina.fijar(Resultado(grupos=[[Archivo("C:\\uno.txt", 1, 0.0, 0.0, False),
                                    Archivo("C:\\a\\uno.txt", 1, 0.0, 0.0, False)]]))
    assert menu_fila.superiores("C:\\uno.txt") == []
    assert not _accion(pagina.menu_de(0), "Carpetas superiores").isEnabled()
    assert _accion(pagina.menu_de(1), "Carpetas superiores").isEnabled()


def test_proteger_carpeta_pone_candado_y_quita_la_marca(pagina):
    pagina.modelo.conmutar(2)                   # b\informe.txt, marcado
    _accion(pagina.menu_de(2), "Proteger carpeta").trigger()
    assert [f for f, c in zip(_filas(pagina), _casillas(pagina)) if c == "candado"] == [
        "b\\n2\\n3\\azul.png", "b\\informe.txt", "b\\n2\\n3\\notas.txt", "b\\rojo.png",
        "b\\n2\\n3\\rojo.png", "b\\tono.wav"]
    assert pagina.mensaje.text() == duplicados.SIN_MARCAS
    pagina.lista.clicked.emit(pagina.modelo.index(2, duplicados.CASILLA))
    assert pagina.modelo.resultado.marcados == 0
    _accion(pagina.menu_de(0), "Desproteger carpeta").trigger()     # solo b\n2\n3\
    assert [f for f, c in zip(_filas(pagina), _casillas(pagina)) if c == "candado"] == [
        "b\\informe.txt", "b\\rojo.png", "b\\tono.wav"]
    _accion(pagina.menu_de(0), "Carpetas superiores", "C:\\m\\", "Desproteger carpeta").trigger()
    assert "candado" not in _casillas(pagina)


def test_proteger_se_recuerda_en_ajustes(pagina, tmp_path):
    _accion(pagina.menu_de(2), "Proteger carpeta").trigger()
    _accion(pagina.menu_de(0), "Desproteger carpeta").trigger()
    assert ajustes.leer(tmp_path)["carpetas_protegidas"] == [
        {"ruta": "C:\\m\\b", "protegida": True},
        {"ruta": "C:\\m\\b\\n2\\n3", "protegida": False}]


def test_desproteger_no_quita_la_proteccion_de_la_ruta_de_busqueda(pagina, tmp_path):
    ajustes.guardar({"rutas": [{"ruta": "C:\\m\\b", "protegida": True}]}, tmp_path)
    _accion(pagina.menu_de(2), "Desproteger carpeta").trigger()
    assert pagina.modelo.casilla(2) == "candado"


def test_copiar_deja_una_linea_por_fila(pagina):
    _seleccionar(pagina, 3, 0)
    copiar = "Copiar nombre(s) de ruta/archivo al portapapeles"
    _accion(pagina.menu_de(0), copiar, "Ruta + Nombre de archivo").trigger()
    portapapeles = QApplication.clipboard()
    assert portapapeles.text() == "C:\\m\\b\\n2\\n3\\azul.png\nC:\\m\\a\\informe.txt"
    _accion(pagina.menu, copiar, "Ruta").trigger()
    assert portapapeles.text() == "C:\\m\\b\\n2\\n3\\\nC:\\m\\a\\"
    _accion(pagina.menu, copiar, "Nombre de archivo").trigger()
    assert portapapeles.text() == "azul.png\ninforme.txt"


def test_clic_derecho_fuera_de_la_seleccion_la_reemplaza(pagina):
    _seleccionar(pagina, 0, 1, 2)
    pagina.menu_de(5)
    assert [a.ruta for a in pagina.seleccionados()] == [M + "a\\notas.txt"]
    assert pagina.barra.seleccion.text() == "1 Seleccionado"
    assert pagina.menu.actions()[0].text() == "Abrir notas.txt\tEnter"


def test_clic_derecho_dentro_de_la_seleccion_la_conserva(pagina):
    _seleccionar(pagina, 0, 1, 2)
    pagina.menu_de(1)
    assert len(pagina.seleccionados()) == 3
    assert pagina.menu.actions()[0].text() == "3 Seleccionado"


def test_atajos_actuan_sobre_la_seleccion(pagina, monkeypatch):
    abiertos = []
    monkeypatch.setattr(duplicados, "_abrir", abiertos.append)
    monkeypatch.setattr(duplicados.os.path, "isfile", lambda ruta: True)
    _seleccionar(pagina, 0, 1)
    pagina.atajos["Return"].activated.emit()
    assert abiertos == [M + "b\\n2\\n3\\azul.png", M + "a\\azul.png"]
    pagina.atajos["Shift+F6"].activated.emit()
    assert QApplication.clipboard().text() == "azul.png\nazul.png"
    pagina.modelo.conmutar(9)                   # b\tono.wav, marcado
    pagina.atajos["Ctrl+Del"].activated.emit()  # no depende de la seleccion
    assert pagina.modelo.rowCount() == 9 and len(pagina.seleccionados()) == 2
    pagina.atajos["Shift+Del"].activated.emit()
    assert _filas(pagina) == ["b\\informe.txt", "a\\informe.txt", "b\\n2\\n3\\notas.txt",
                              "a\\notas.txt", "b\\rojo.png", "b\\n2\\n3\\rojo.png",
                              "a\\rojo.png"]
    assert [pagina.modelo.texto(f, duplicados.GRUPO) for f in range(7)] == list("2233444")
    assert pagina.barra.recuento.text() == "7 archivos"


def test_con_varias_filas_ctrl_enter_y_ctrl_shift_supr_no_hacen_nada(pagina, monkeypatch):
    mostrados = []
    monkeypatch.setattr(duplicados, "_explorador", mostrados.append)
    monkeypatch.setattr(duplicados.os.path, "isfile", lambda ruta: True)
    _seleccionar(pagina, 2, 3)
    pagina.atajos["Ctrl+Return"].activated.emit()
    pagina.atajos["Ctrl+Shift+Del"].activated.emit()
    assert mostrados == [] and pagina.modelo.rowCount() == 11
    _seleccionar(pagina, 2)
    pagina.atajos["Ctrl+Return"].activated.emit()
    assert mostrados == [M + "b\\informe.txt"]
    pagina.atajos["Ctrl+Shift+Del"].activated.emit()        # b\ y sus subcarpetas
    assert pagina.modelo.rowCount() == 0


def test_abrir_un_archivo_que_ya_no_existe_avisa_y_no_cambia_la_lista(pagina, monkeypatch):
    avisos = []
    monkeypatch.setattr(pagina, "_avisar", avisos.append)
    monkeypatch.setattr(duplicados, "_abrir", lambda ruta: pytest.fail("no debe abrirse"))
    _seleccionar(pagina, 0)
    pagina.abrir()
    assert len(avisos) == 1 and M + "b\\n2\\n3\\azul.png" in avisos[0]
    assert pagina.modelo.rowCount() == 11


def test_quitar_seleccionados_deja_la_seleccion_vacia(pagina):
    cambios = []
    pagina.lista_cambiada.connect(lambda: cambios.append(pagina.modelo.resultado.en_grupos))
    _seleccionar(pagina, 2, 3, 4)               # las dos de "informe" y una de "notas"
    pagina.quitar_seleccionados()
    assert pagina.modelo.rowCount() == 7 and cambios == [7]     # se va la pareja de "notas"
    assert pagina.barra.seleccion.text() == "0 Seleccionado"
    assert (pagina.barra.recuento.text(), pagina.barra.tamano.text()) == ("7 archivos",
                                                                         "7,00 KB")


def test_actualizar_lista_conserva_la_seleccion(pagina, monkeypatch):
    borrado = M + "b\\informe.txt"
    monkeypatch.setattr(duplicados.seleccion.os.path, "isfile", lambda ruta: ruta != borrado)
    _seleccionar(pagina, 0, 6)
    pagina.atajos["F5"].activated.emit()
    assert pagina.modelo.rowCount() == 9
    assert [a.ruta.removeprefix(M) for a in pagina.seleccionados()] == [
        "b\\n2\\n3\\azul.png", "b\\rojo.png"]


def test_marcar_desde_el_menu_deja_deshacer(pagina):
    assert pagina.panel.deshacer.isHidden()
    menu = pagina.menu_de(2)
    _accion(menu, "Marcar", "Marcar todos los archivos de este tipo").trigger()
    assert pagina.mensaje.text() == "4 Archivo(s) Marcado(s) (4,00 KB)"
    assert not pagina.panel.deshacer.isHidden()
    pagina.quitar_arbol(M + "a")                # quedan solo los tres "rojo" de b\
    pagina.panel.deshacer.click()
    assert pagina.modelo.resultado.marcados == 0


def test_sombreados_son_excluyentes(pagina, tmp_path):
    modelo = pagina.modelo
    assert modelo.linea_de_grupo(2)
    pagina.sombreado_filas.setChecked(True)
    assert not pagina.sombreado_grupos.isChecked() and not modelo.linea_de_grupo(2)
    assert (ajustes.leer(tmp_path)["sombreado_filas"],
            ajustes.leer(tmp_path)["sombreado_grupos"]) == (True, False)
    pagina.sombreado_grupos.setChecked(True)
    assert not pagina.sombreado_filas.isChecked() and modelo.linea_de_grupo(2)
    pagina.sombreado_grupos.setChecked(False)   # pueden quedar los dos desmarcados
    assert not pagina.sombreado_filas.isChecked() and not modelo.linea_de_grupo(2)


def test_ajustes_con_los_dos_sombreados_gana_el_de_grupos(tmp_path):
    ajustes.guardar({"sombreado_filas": True, "sombreado_grupos": True}, tmp_path)
    pagina = Duplicados(tmp_path)
    assert pagina.sombreado_grupos.isChecked() and not pagina.sombreado_filas.isChecked()
    pagina.deleteLater()


def test_f2_renombra_una_fila_y_la_lista_lo_refleja(pagina, monkeypatch):
    """REQ-016 CAMBIO-02: dialogo con el nombre; pasa por core.acciones."""
    pedidos, avisos = [], []
    monkeypatch.setattr(duplicados.acciones, "renombrar_uno",
                        lambda a, nombre: pedidos.append(nombre) or M + "a\\" + nombre)
    pagina.pedir_nombre = lambda nombre: (avisos.append(nombre), "celeste.png")[1]
    _seleccionar(pagina, 0, 1)
    pagina.atajos["F2"].activated.emit()            # con dos filas, nada
    assert pedidos == []
    _seleccionar(pagina, 1)
    marcado = pagina.modelo.archivo(1)
    pagina.modelo.conmutar(1)
    pagina.atajos["F2"].activated.emit()
    assert avisos == ["azul.png"] and pedidos == ["celeste.png"]
    assert pagina.modelo.texto(1, duplicados.NOMBRE) == "celeste.png"
    assert marcado.marcado and pagina.modelo.archivo(1) is marcado     # marcas igual
    _accion(pagina.menu_de(1), "Renombrar Archivo").trigger()          # el menu, lo mismo
    assert avisos == ["azul.png", "celeste.png"]
    assert pedidos == ["celeste.png"]               # el mismo nombre: no se toca nada


def test_f2_con_nombre_invalido_avisa(pagina, monkeypatch):
    def falla(a, nombre):
        raise OSError("el nombre tiene caracteres no válidos")
    monkeypatch.setattr(duplicados.acciones, "renombrar_uno", falla)
    avisos = []
    pagina._avisar = avisos.append
    pagina.pedir_nombre = lambda nombre: "a?b.png"
    _seleccionar(pagina, 1)
    pagina.renombrar_uno()
    assert avisos == ["No se pudo renombrar C:\\m\\a\\azul.png: el nombre tiene caracteres "
                      "no válidos"]
    assert pagina.modelo.texto(1, duplicados.NOMBRE) == "azul.png"
