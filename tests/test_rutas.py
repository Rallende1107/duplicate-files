"""Reglas de las rutas de busqueda (REQ-005)."""

import ctypes

from core import rutas
from core.rutas import RutaBusqueda


def test_gobierna_la_ruta_mas_especifica():
    fuera, dentro = RutaBusqueda(r"C:\datos"), RutaBusqueda(r"C:\datos\fotos")
    lista = [fuera, dentro]
    assert rutas.gobierna(lista, r"C:\datos\fotos\2020\a.png") is dentro
    assert rutas.gobierna(lista, r"C:\datos\notas.txt") is fuera
    assert rutas.gobierna(lista, r"c:\DATOS\Fotos\a.png") is dentro


def test_archivo_fuera_de_toda_ruta_no_entra():
    lista = [RutaBusqueda(r"C:\datos")]
    assert rutas.gobierna(lista, r"D:\otro\a.png") is None
    assert not rutas.entra(lista, r"D:\otro\a.png")
    assert not rutas.protegido(lista, r"D:\otro\a.png")


def test_excluida_dentro_de_incluida_queda_fuera():
    lista = [RutaBusqueda(r"C:\datos"), RutaBusqueda(r"C:\datos\cache", incluida=False)]
    assert rutas.entra(lista, r"C:\datos\a.png")
    assert not rutas.entra(lista, r"C:\datos\cache\a.png")
    assert not rutas.entra(lista, r"C:\datos\cache\sub\a.png")


def test_sin_subcarpetas_solo_archivos_directos():
    lista = [RutaBusqueda(r"C:\datos", subcarpetas=False)]
    assert rutas.entra(lista, r"C:\datos\a.png")
    assert not rutas.entra(lista, r"C:\datos\sub\a.png")


def test_sin_subcarpetas_dentro_de_otra_manda_la_mas_especifica():
    # D-08: las subcarpetas de la ruta interior quedan fuera aunque la exterior las analice
    lista = [RutaBusqueda(r"C:\a"), RutaBusqueda(r"C:\a\b", subcarpetas=False)]
    assert rutas.entra(lista, r"C:\a\b\x.png")
    assert not rutas.entra(lista, r"C:\a\b\c\x.png")
    assert rutas.entra(lista, r"C:\a\otra\c\x.png")


def test_protegida_alcanza_a_sus_subcarpetas():
    lista = [RutaBusqueda(r"C:\datos", protegida=True)]
    assert rutas.protegido(lista, r"C:\datos\a.png")
    assert rutas.protegido(lista, r"C:\datos\sub\otra\a.png")


def test_ruta_sin_proteger_dentro_de_protegida_no_esta_protegida():
    lista = [RutaBusqueda(r"C:\datos", protegida=True), RutaBusqueda(r"C:\datos\libre")]
    assert not rutas.protegido(lista, r"C:\datos\libre\a.png")
    assert rutas.protegido(lista, r"C:\datos\a.png")


def test_carpeta_de_nombre_parecido_no_es_subcarpeta():
    lista = [RutaBusqueda(r"C:\a\b")]
    assert rutas.gobierna(lista, r"C:\a\bc\x.png") is None
    assert rutas.gobierna(lista, r"C:\a\b\x.png") is lista[0]


def test_ruta_repetida_no_se_duplica():
    lista = []
    primera = rutas.anadir(lista, r"C:\Datos\Fotos")
    assert rutas.anadir(lista, "c:\\datos\\fotos\\") is primera
    assert rutas.anadir(lista, "C:/Datos/Fotos") is primera
    assert len(lista) == 1
    assert primera.ruta == r"C:\Datos\Fotos"
    rutas.anadir(lista, r"C:\Datos")            # una ruta dentro de otra si se admite
    assert len(lista) == 2


def test_ajustes_con_campos_faltantes_toman_el_defecto():
    lista = rutas.de_ajustes([{"ruta": r"C:\a"}, {"ruta": r"C:\b", "protegida": True,
                                                  "incluida": "no", "de_otra_version": 1}])
    assert lista == [RutaBusqueda(r"C:\a"), RutaBusqueda(r"C:\b", protegida=True)]
    assert rutas.de_ajustes(rutas.a_ajustes(lista)) == lista


def test_ajustes_con_entrada_rota_se_ignora():
    assert rutas.de_ajustes(None) == []
    assert rutas.de_ajustes("C:\\a") == []
    lista = rutas.de_ajustes(["C:\\a", {"sin": "ruta"}, {"ruta": 7}, {"ruta": ""},
                              {"ruta": r"C:\buena"}])
    assert lista == [RutaBusqueda(r"C:\buena")]


def test_subcarpetas_en_orden_y_sin_ocultas(tmp_path):
    for nombre in ("beta", "Alfa", "oculta"):
        (tmp_path / nombre).mkdir()
    (tmp_path / "archivo.txt").write_text("x")
    ctypes.windll.kernel32.SetFileAttributesW(str(tmp_path / "oculta"), 2)     # oculto
    nombres = [p.rsplit("\\", 1)[1] for p in rutas.subcarpetas(tmp_path)]
    assert nombres == ["Alfa", "beta"]
    assert len(rutas.subcarpetas(tmp_path, ocultas=True)) == 3
    assert rutas.tiene_subcarpetas(tmp_path)
    assert not rutas.tiene_subcarpetas(tmp_path / "beta")


def test_carpeta_ilegible_no_tiene_subcarpetas(tmp_path):
    assert rutas.subcarpetas(tmp_path / "no-existe") == []
    assert not rutas.tiene_subcarpetas(tmp_path / "no-existe")
