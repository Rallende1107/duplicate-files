"""Mas opciones de busqueda, Filtros de busqueda e Ignorar contenido (REQ-020)."""

import os
import time

import pytest

from core import analisis, criterios
from core.analisis import Archivo
from core.criterios import Criterios
from core.rutas import RutaBusqueda


def _escribir(raiz, relativa, contenido=b"igual", modificado=None):
    ruta = raiz / relativa
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(contenido)
    if modificado is not None:
        os.utime(ruta, (modificado, modificado))
    return ruta


def _grupos(raiz, **opciones):
    r = analisis.analizar([RutaBusqueda(str(raiz))], "MD5", criterios=Criterios(**opciones))
    return sorted(sorted(os.path.relpath(a.ruta, raiz) for a in g) for g in r.grupos)


def _archivo(ruta, creado=0.0, modificado=0.0):
    return Archivo(ruta, 1, creado, modificado, False)


def test_mismo_nombre(tmp_path):
    for relativa in ("a/foto.jpg", "b/foto.png", "c/otra.jpg"):
        _escribir(tmp_path, relativa)
    assert _grupos(tmp_path) == [["a\\foto.jpg", "b\\foto.png", "c\\otra.jpg"]]
    assert _grupos(tmp_path, mismo_nombre=True) == [["a\\foto.jpg", "b\\foto.png"]]


def test_misma_extension(tmp_path):
    for relativa in ("a/foto.jpg", "b/foto.png", "c/otra.JPG"):
        _escribir(tmp_path, relativa)
    assert _grupos(tmp_path, misma_extension=True) == [["a\\foto.jpg", "c\\otra.JPG"]]


def test_nombre_similar_dentro_de_la_tolerancia(tmp_path):
    for relativa in ("a/foto_01.jpg", "b/foto-1.jpg", "c/vacaciones.jpg"):
        _escribir(tmp_path, relativa)
    assert _grupos(tmp_path, nombre_similar=True) == [["a\\foto_01.jpg", "b\\foto-1.jpg"]]
    assert _grupos(tmp_path, nombre_similar=True, tolerancia=1) == []
    assert criterios.distancia("foto_01", "foto-1") == 2


def test_ignora_la_parte_copia(tmp_path):
    for relativa in ("foto.jpg", "foto - Copy.jpg", "foto - copia (2).jpg"):
        _escribir(tmp_path, relativa)
    assert _grupos(tmp_path, mismo_nombre=True) == [
        ["foto - Copy.jpg", "foto - copia (2).jpg", "foto.jpg"]]
    assert _grupos(tmp_path, mismo_nombre=True, ignorar_copia=False) == []


def test_misma_fecha_de_creacion_y_solo_dia():
    manana = time.mktime((2026, 12, 8, 9, 0, 0, 0, 0, -1))
    a, b = _archivo(r"C:\a\x.txt", creado=manana), _archivo(r"C:\b\x.txt", creado=manana + 3600)
    exacta = Criterios(misma_creacion=True)
    dia = Criterios(misma_creacion=True, solo_dia_creacion=True)
    assert criterios.clave(a, None, exacta) != criterios.clave(b, None, exacta)
    assert criterios.clave(a, None, dia) == criterios.clave(b, None, dia)
    modificacion = Criterios(misma_modificacion=True, solo_dia_modificacion=True)
    c = _archivo(r"C:\c\x.txt", modificado=manana + 86400)
    assert criterios.clave(a, None, modificacion) != criterios.clave(c, None, modificacion)


def test_misma_unidad():
    c = Criterios(misma_unidad=True)
    assert criterios.clave(_archivo(r"C:\a\x"), None, c) == criterios.clave(
        _archivo(r"c:\b\y"), None, c)
    assert criterios.clave(_archivo(r"C:\a\x"), None, c) != criterios.clave(
        _archivo(r"D:\a\x"), None, c)


def test_carpetas_todas_desde_arriba_y_desde_la_raiz():
    ruta_a, ruta_b = r"C:\uno\fotos\2026\x.jpg", r"D:\dos\fotos\2026\x.jpg"
    todas = Criterios(mismas_carpetas=True)
    assert criterios.carpetas_de(ruta_a, None, todas) == "uno\\fotos\\2026"
    assert criterios.carpetas_de(ruta_b, None, todas) == "dos\\fotos\\2026"
    arriba = Criterios(mismas_carpetas=True, modo_carpetas=criterios.DESDE_ARRIBA, profundidad=2)
    assert criterios.carpetas_de(ruta_a, None, arriba) == criterios.carpetas_de(ruta_b, None,
                                                                                arriba)
    raiz = Criterios(mismas_carpetas=True, modo_carpetas=criterios.DESDE_RAIZ)
    assert criterios.carpetas_de(ruta_a, r"C:\uno", raiz) == "fotos\\2026"
    assert criterios.carpetas_de(ruta_b, r"D:\dos", raiz) == "fotos\\2026"
    assert criterios.carpetas_de(r"C:\uno\x.jpg", r"C:\uno", raiz) == ""


def test_ignorar_grupos_en_la_misma_carpeta(tmp_path):
    for relativa in ("a/x.txt", "a/y.txt", "b/z.bin", "c/w.bin"):
        _escribir(tmp_path, relativa, b"uno" if relativa.startswith("a") else b"dos")
    assert len(_grupos(tmp_path)) == 2
    assert _grupos(tmp_path, ignorar_misma_carpeta=True) == [["b\\z.bin", "c\\w.bin"]]


def test_distingue_mayusculas_si_se_pide(tmp_path):
    for relativa in ("a/Foto.jpg", "b/foto.jpg"):
        _escribir(tmp_path, relativa)
    assert len(_grupos(tmp_path, mismo_nombre=True)) == 1
    assert _grupos(tmp_path, mismo_nombre=True, mayusculas=True) == []


def test_filtro_de_extensiones(tmp_path):
    for relativa in ("a.jpg", "b.JPG", "c.png", "d.txt"):
        _escribir(tmp_path, relativa)
    assert _grupos(tmp_path, todas_las_extensiones=False, incluir="jpg; .png",
                   excluir="png") == [["a.jpg", "b.JPG"]]
    assert _grupos(tmp_path, todas_las_extensiones=True, incluir="txt") == [
        ["a.jpg", "b.JPG", "c.png", "d.txt"]]


def test_filtro_de_tamano(tmp_path):
    for nombre, tamano in (("p1", 100), ("p2", 100), ("g1", 3000), ("g2", 3000)):
        _escribir(tmp_path, nombre, b"x" * tamano)
    assert _grupos(tmp_path, cualquier_tamano=False, minimo="1", unidad_minimo="KB") == [
        ["g1", "g2"]]
    assert _grupos(tmp_path, cualquier_tamano=False, maximo="100", unidad_maximo="B") == [
        ["p1", "p2"]]


def test_excluye_tamano_cero(tmp_path):
    for nombre in ("v1", "v2"):
        _escribir(tmp_path, nombre, b"")
    assert _grupos(tmp_path) == [["v1", "v2"]]
    assert _grupos(tmp_path, excluir_cero=True) == []


def test_filtro_de_fecha(tmp_path):
    viejo = time.mktime((2020, 5, 1, 12, 0, 0, 0, 0, -1))
    nuevo = time.mktime((2026, 12, 8, 12, 0, 0, 0, 0, -1))
    for nombre, fecha in (("v1", viejo), ("v2", viejo), ("n1", nuevo), ("n2", nuevo)):
        _escribir(tmp_path, nombre, nombre[0].encode(), fecha)
    assert _grupos(tmp_path, cualquier_fecha=False, desde="2026-12-08") == [["n1", "n2"]]
    assert _grupos(tmp_path, cualquier_fecha=False, hasta="2020-05-01") == [["v1", "v2"]]


def _enlace_duro(tmp_path):
    original = _escribir(tmp_path, "a/x.txt")
    (tmp_path / "b").mkdir()
    try:
        os.link(original, tmp_path / "b" / "x.txt")
    except OSError:
        pytest.skip("este volumen no admite enlaces duros")


def test_cuenta_enlaces_duros(tmp_path):
    _enlace_duro(tmp_path)
    r = analisis.analizar([RutaBusqueda(str(tmp_path))], "MD5",
                          criterios=Criterios(contar_enlaces=True))
    assert r.con_enlaces and [a.enlaces for a in r.grupos[0]] == [2, 2]
    sin = analisis.analizar([RutaBusqueda(str(tmp_path))], "MD5")
    assert not sin.con_enlaces and [a.enlaces for a in sin.grupos[0]] == [0, 0]


def test_excluye_el_mismo_archivo_enlazado(tmp_path):
    _enlace_duro(tmp_path)
    _escribir(tmp_path, "c/x.txt")
    assert _grupos(tmp_path, contar_enlaces=True) == [["a\\x.txt", "b\\x.txt", "c\\x.txt"]]
    assert _grupos(tmp_path, contar_enlaces=True, excluir_enlazados=True) == [
        ["a\\x.txt", "c\\x.txt"]]
    (tmp_path / "c" / "x.txt").unlink()
    assert _grupos(tmp_path, contar_enlaces=True, excluir_enlazados=True) == []


def test_ignorar_contenido_agrupa_por_nombre(tmp_path):
    for relativa, contenido in (("a/foto.jpg", b"1"), ("b/foto.jpg", b"22"),
                                ("c/otra.jpg", b"1")):
        _escribir(tmp_path, relativa, contenido)
    r = analisis.analizar([RutaBusqueda(str(tmp_path))], "MD5",
                          criterios=Criterios(ignorar_contenido=True, mismo_nombre=True))
    assert [[os.path.relpath(a.ruta, tmp_path) for a in g] for g in r.grupos] == [
        ["a\\foto.jpg", "b\\foto.jpg"]]
    assert all(a.hash == "" for a in r.grupos[0])


def test_sin_ninguna_condicion_no_analiza(tmp_path):
    _escribir(tmp_path, "x.txt")
    with pytest.raises(ValueError, match="Ignorar contenido"):
        analisis.analizar([RutaBusqueda(str(tmp_path))], "MD5",
                          criterios=Criterios(ignorar_contenido=True, ignorar_misma_carpeta=True))


def test_criterios_mal_guardados_vuelven_por_defecto():
    assert criterios.desde_ajustes(None) == Criterios()
    assert criterios.desde_ajustes("x") == Criterios()
    c = criterios.desde_ajustes({"mismo_nombre": True, "tolerancia": "3", "modo_carpetas": "x",
                                 "unidad_minimo": "TB", "profundidad": 0, "otra": 1,
                                 "todas_las_extensiones": 0})
    assert c == Criterios(mismo_nombre=True, profundidad=1)
    guardado = Criterios(misma_unidad=True, incluir="jpg").guardable()
    assert criterios.desde_ajustes(guardado) == Criterios(misma_unidad=True, incluir="jpg")
