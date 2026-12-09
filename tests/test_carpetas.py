"""Carpetas duplicadas (REQ-019): analisis real sobre una carpeta temporal y marcas."""

import os

from core import analisis, carpetas, exportar, seleccion
from core.rutas import RutaBusqueda


def _escribir(raiz, relativa, contenido):
    ruta = raiz / relativa
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(contenido)


def _gemelas(raiz, extra=None):
    """Como SPEC 12: game\\gui y game\\gui - copia con overlay y phone\\overlay."""
    for carpeta in ("gui", "gui - copia"):
        for i in range(3):
            _escribir(raiz, "game/%s/f%d.png" % (carpeta, i), bytes([i]) * 1000 * (i + 1))
        _escribir(raiz, "game/%s/overlay/m.png" % carpeta, b"o" * 500)
        _escribir(raiz, "game/%s/phone/overlay/m.png" % carpeta, b"p" * 700)
    if extra:
        _escribir(raiz, extra, b"distinto")


def _analizar(raiz, rutas=None):
    rutas = rutas or [RutaBusqueda(str(raiz / "game"))]
    return analisis.analizar(rutas, "MD5", carpetas=True)


def _rutas(grupo):
    return [os.path.basename(c.ruta) for c in grupo]


def test_dos_carpetas_gemelas_forman_grupo(tmp_path):
    _gemelas(tmp_path)
    r = _analizar(tmp_path)
    assert len(r.grupos_carpetas) == 1                  # las subcarpetas gemelas, ocultas (13e)
    grupo = r.grupos_carpetas[0]
    assert _rutas(grupo) == ["gui", "gui - copia"]
    assert carpetas.tamano(grupo) == 2 * (1000 + 2000 + 3000 + 500 + 700)
    assert grupo[0].subcarpetas == [(str(tmp_path / "game" / "gui" / "overlay"), 500),
                                    (str(tmp_path / "game" / "gui" / "phone"), 700)]
    assert grupo[0].grupo == 1 and not grupo[0].contenida


def test_un_archivo_distinto_rompe_el_grupo(tmp_path):
    _gemelas(tmp_path, extra="game/gui/solo.txt")
    r = _analizar(tmp_path)
    nombres = sorted(_rutas(g)[0] for g in r.grupos_carpetas)
    assert nombres == ["overlay", "phone"]          # gui ya no; sus subcarpetas, si


def test_subcarpetas_cuentan(tmp_path):
    _gemelas(tmp_path)
    (tmp_path / "game" / "gui - copia" / "phone" / "overlay" / "m.png").write_bytes(b"q" * 700)
    r = _analizar(tmp_path)
    assert sorted(_rutas(g)[0] for g in r.grupos_carpetas) == ["overlay"]


def test_archivos_fuera_del_analisis_no_cuentan(tmp_path):
    _gemelas(tmp_path, extra="game/gui/ignorada/x.bin")
    rutas = [RutaBusqueda(str(tmp_path / "game")),
             RutaBusqueda(str(tmp_path / "game" / "gui" / "ignorada"), incluida=False)]
    r = _analizar(tmp_path, rutas)
    assert [_rutas(g) for g in r.grupos_carpetas] == [["gui", "gui - copia"]]


def test_grupo_contenido_en_otro_no_se_muestra(tmp_path):
    _gemelas(tmp_path)
    r = _analizar(tmp_path)
    todas = {c.ruta for g in r.grupos_carpetas for c in g}
    assert str(tmp_path / "game" / "gui" / "overlay") not in todas


def test_carpeta_contenida_en_otro_grupo_va_en_cursiva(tmp_path):
    """Como el Grupo 7 de 09: scrollbar suelta y dentro de phone, que es otro grupo."""
    for juego in ("A", "B"):
        _escribir(tmp_path, "game/%s/solo.txt" % juego, juego.encode() * 10)
        _escribir(tmp_path, "game/%s/phone/x.png" % juego, b"x" * 900)
        _escribir(tmp_path, "game/%s/phone/scrollbar/s.png" % juego, b"s" * 300)
        _escribir(tmp_path, "game/%s/scrollbar/s.png" % juego, b"s" * 300)
    r = _analizar(tmp_path)
    assert [_rutas(g) for g in r.grupos_carpetas] == [["phone", "phone"],
                                                      ["scrollbar"] * 4]
    cursiva = [(c.ruta, c.contenida) for c in r.grupos_carpetas[1]]
    assert [d for _, d in cursiva] == [True, False, True, False]
    assert carpetas.clave(cursiva[0][0]).endswith("a\\phone\\scrollbar")


def test_marcar_carpeta_marca_sus_archivos(tmp_path):
    _gemelas(tmp_path)
    r = _analizar(tmp_path)
    copia = r.grupos_carpetas[0][1]
    assert carpetas.alternar(r, copia)
    assert copia.marcada and len(copia.archivos) == 5
    assert carpetas.recuento(r.grupos_carpetas)[0] == 3      # la carpeta y 2 subcarpetas (13e)
    assert r.marcados == 5
    carpetas.alternar(r, copia)
    assert r.marcados == 0


def test_marcas_compartidas_con_la_lista(tmp_path):
    _gemelas(tmp_path)
    r = _analizar(tmp_path)
    copia = r.grupos_carpetas[0][1]
    for a in copia.archivos[:-1]:
        r.marcar(a)
    assert not copia.marcada                    # le falta uno
    r.marcar(copia.archivos[-1])
    assert copia.marcada
    assert carpetas.recuento(r.grupos_carpetas) == (3, copia.archivos)


def test_carpeta_protegida_no_se_marca(tmp_path):
    _gemelas(tmp_path)
    rutas = [RutaBusqueda(str(tmp_path / "game")),
             RutaBusqueda(str(tmp_path / "game" / "gui"), protegida=True)]
    r = _analizar(tmp_path, rutas)
    gui = r.grupos_carpetas[0][0]
    assert gui.protegida and not carpetas.marcar(r, gui)
    assert r.marcados == 0


def test_asistente_conserva_una_por_grupo(tmp_path):
    _gemelas(tmp_path)
    r = _analizar(tmp_path)
    gui, copia = r.grupos_carpetas[0]
    carpetas.por_grupo(r, r.grupos_carpetas)
    assert gui.marcada and not copia.marcada                    # sin reglas, se queda la ultima
    carpetas.por_grupo(r, r.grupos_carpetas, ["ruta_larga"])
    assert copia.marcada and not gui.marcada                    # la de ruta mas larga se marca
    foto = seleccion.marcas(r)
    carpetas.invertir(r, r.grupos_carpetas)
    assert gui.marcada and not copia.marcada
    seleccion.restaurar(r, foto)
    assert copia.marcada
    carpetas.desmarcar_todo(r, r.grupos_carpetas)
    assert r.marcados == 0


def test_patron_sobre_la_ruta(tmp_path):
    _gemelas(tmp_path)
    r = _analizar(tmp_path)
    gui, copia = r.grupos_carpetas[0]
    carpetas.por_patron(r, r.grupos_carpetas, "COPIA")
    assert copia.marcada and not gui.marcada
    carpetas.por_patron(r, r.grupos_carpetas, "COPIA$", regular=True, valor=False)
    assert not copia.marcada
    carpetas.por_patron(r, r.grupos_carpetas, "[", regular=True)       # mal escrita: nada
    assert r.marcados == 0


def test_paginas_de_100_grupos():
    grupos = list(range(250))
    assert carpetas.paginas([]) == 1 and carpetas.paginas(grupos) == 3
    assert carpetas.pagina(grupos, 1) == list(range(100))
    assert carpetas.pagina(grupos, 3) == list(range(200, 250))


def test_sin_buscar_carpetas_no_hay_grupos(tmp_path):
    _gemelas(tmp_path)
    fases = []
    r = analisis.analizar([RutaBusqueda(str(tmp_path / "game"))], "MD5",
                          progreso=lambda i, nombre, *a: fases.append(nombre))
    assert r.grupos_carpetas == [] and analisis.CARPETAS not in fases
    assert carpetas.grupos_de_carpetas(r)                # la pagina puede recalcularlos


def test_csv_de_carpetas(tmp_path):
    for juego in ("A", "B"):
        _escribir(tmp_path, "game/%s/solo.txt" % juego, juego.encode() * 10)
        _escribir(tmp_path, "game/%s/phone/x.png" % juego, b"x" * 900)
        _escribir(tmp_path, "game/%s/phone/scrollbar/s.png" % juego, b"s" * 300)
        _escribir(tmp_path, "game/%s/scrollbar/s.png" % juego, b"s" * 300)
    r = _analizar(tmp_path)
    carpetas.marcar(r, r.grupos_carpetas[0][0])
    destino = tmp_path / "carpetas.csv"
    exportar.carpetas_a_csv(r.grupos_carpetas, destino)
    filas = destino.read_text(encoding="utf-8-sig").splitlines()
    assert filas[0] == "Grupo;Ruta;Tamaño;Archivos;Marcada;Protegida"
    assert len(filas) == 1 + 2 + 2                  # sin las dos en cursiva
    assert filas[1] == "1;%s;1200;2;Sí;No" % (tmp_path / "game" / "A" / "phone")
    assert filas[3].startswith("2;%s;300;1;" % (tmp_path / "game" / "A" / "scrollbar"))
