"""Analisis de contenido exacto (REQ-006) sobre carpetas temporales."""

import ctypes
import shutil
import threading

import pytest

from core import analisis, hashes
from core.rutas import RutaBusqueda

GEMELAS = ("gui", "gui - copia")


def _escribir(carpeta, nombre, contenido):
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / nombre).write_bytes(contenido)
    return str(carpeta / nombre)


@pytest.fixture
def muestra(tmp_path):
    """Como SPEC 12: dos carpetas gemelas de 14 archivos (12 + overlay + phone/overlay)."""
    for gemela in GEMELAS:
        base = tmp_path / "game" / gemela
        for i in range(12):
            _escribir(base, "boton%02d.png" % i, bytes([i]) * (1000 + 37 * i))
        _escribir(base / "overlay", "menu.png", b"m" * 5000)
        _escribir(base / "phone" / "overlay", "menu.png", b"p" * 6000)
    return tmp_path


def _grupos(resultado):
    return [[a.ruta for a in g] for g in resultado.grupos]


def _analizar(carpeta, metodo="MD5", **mas):
    return analisis.analizar([RutaBusqueda(str(carpeta))], metodo, **mas)


def test_muestra_de_la_spec_12(muestra):
    r = _analizar(muestra)
    assert (r.archivos, r.carpetas, len(r.grupos)) == (28, 10, 14)
    assert all(len(g) == 2 for g in r.grupos)
    assert (r.en_grupos, r.bytes_en_grupos) == (28, r.bytes)
    assert r.omitidos == []


@pytest.mark.parametrize("metodo", hashes.METODOS)
def test_todos_los_metodos_dan_los_mismos_grupos(muestra, metodo):
    assert _grupos(_analizar(muestra, metodo)) == _grupos(_analizar(muestra, "MD5"))


def test_mismo_tamano_distinto_contenido_no_agrupa(tmp_path):
    _escribir(tmp_path, "a.bin", b"a" * 100)
    _escribir(tmp_path, "b.bin", b"b" * 100)
    for metodo in ("MD5", "Byte-to-Byte"):
        assert _analizar(tmp_path, metodo).grupos == []


def test_mismo_tramo_distinto_final_no_agrupa(tmp_path):
    comun = b"x" * hashes.TRAMO
    _escribir(tmp_path, "a.bin", comun + b"a")
    _escribir(tmp_path, "b.bin", comun + b"b")
    fases = []
    r = _analizar(tmp_path, progreso=lambda i, fase, hecho, total: fases.append(fase))
    assert r.grupos == []
    assert any("MD5)" in fase for fase in fases)       # paso el tramo: hubo hash completo


def test_archivos_vacios_forman_un_grupo(tmp_path):
    vacios = [_escribir(tmp_path, nombre, b"") for nombre in ("a.txt", "b.txt")]
    for metodo in ("MD5", "Byte-to-Byte"):
        assert _grupos(_analizar(tmp_path, metodo)) == [vacios]


def test_tamano_unico_se_descarta_sin_leerlo(tmp_path, monkeypatch):
    _escribir(tmp_path, "solo.bin", b"123")
    leidos = []
    monkeypatch.setattr(hashes, "hash_de_archivo", lambda *a, **k: leidos.append(a))
    assert _analizar(tmp_path).grupos == []
    assert leidos == []


def test_copias_originales_y_restantes(tmp_path):
    for nombre in ("a", "b", "c"):
        _escribir(tmp_path, nombre + ".txt", b"igual")
    _escribir(tmp_path, "solo.txt", b"distinto y mas largo")
    r = _analizar(tmp_path)
    assert (r.originales, r.copias, r.restantes) == (1, 2, 1)


def test_tamano_por_extension(tmp_path):
    _escribir(tmp_path, "a.PNG", b"1" * 30)
    _escribir(tmp_path, "b.png", b"2" * 20)
    _escribir(tmp_path, "c.txt", b"3" * 70)
    _escribir(tmp_path, "LEEME", b"4" * 5)
    assert _analizar(tmp_path).tipos() == [("TXT", 70), ("PNG", 50), ("", 5)]


def test_ruta_excluida_no_aporta_archivos(muestra):
    rutas = [RutaBusqueda(str(muestra)),
             RutaBusqueda(str(muestra / "game" / GEMELAS[1]), incluida=False)]
    r = analisis.analizar(rutas, "MD5")
    assert (r.archivos, r.carpetas, r.grupos) == (14, 6, [])


def test_sin_subcarpetas(muestra):
    ruta = RutaBusqueda(str(muestra / "game" / "gui"), subcarpetas=False)
    r = analisis.analizar([ruta], "MD5")
    assert (r.archivos, r.carpetas) == (12, 1)


def test_archivos_de_ruta_protegida_salen_protegidos(muestra):
    rutas = [RutaBusqueda(str(muestra)),
             RutaBusqueda(str(muestra / "game" / "gui"), protegida=True)]
    r = analisis.analizar(rutas, "MD5")
    assert r.archivos == 28
    for grupo in r.grupos:
        assert [a.protegido for a in grupo] == [False, True]       # "gui - copia" va antes


def test_archivo_ilegible_se_omite_y_sigue(muestra, monkeypatch):
    original = hashes.hash_de_archivo

    def con_fallo(ruta, metodo, limite=None):
        if ruta.endswith("gui\\boton00.png"):
            raise PermissionError(ruta)
        return original(ruta, metodo, limite)

    monkeypatch.setattr(hashes, "hash_de_archivo", con_fallo)
    r = _analizar(muestra)
    assert len(r.grupos) == 13
    assert len(r.omitidos) == 1 and r.omitidos[0].endswith("gui\\boton00.png")


def test_carpeta_oculta_no_se_recorre_y_queda_en_omitidos(muestra):
    oculta = muestra / "game" / "gui" / "overlay"
    ctypes.windll.kernel32.SetFileAttributesW(str(oculta), 2)      # FILE_ATTRIBUTE_HIDDEN
    r = _analizar(muestra)
    assert (r.archivos, r.carpetas, len(r.grupos)) == (27, 9, 13)
    assert r.omitidos == [str(oculta)]


def test_dos_rutas_solapadas_no_duplican_archivos(muestra):
    rutas = [RutaBusqueda(str(muestra)), RutaBusqueda(str(muestra / "game" / "gui"))]
    r = analisis.analizar(rutas, "MD5")
    assert (r.archivos, r.carpetas, len(r.grupos)) == (28, 10, 14)


def test_sin_candidatos_no_hay_fases_de_hash(muestra):
    shutil.rmtree(muestra / "game" / GEMELAS[1])
    fases = []
    r = _analizar(muestra, progreso=lambda i, fase, hecho, total: fases.append((fase, hecho, total)))
    assert r.grupos == []
    assert fases == [(analisis.CONSTRUYENDO, None, None), (analisis.COMPARANDO, 14, 14)]


def test_fases_de_byte_a_byte(muestra):
    fases = []

    def progreso(indice, fase, hecho, total):
        if indice == len(fases):
            fases.append(fase)

    _analizar(muestra, "Byte-to-Byte", progreso=progreso)
    assert fases == [analisis.CONSTRUYENDO, analisis.COMPARANDO, analisis.BYTE_A_BYTE]


def test_fases_con_hash(muestra):
    fases = []

    def progreso(indice, fase, hecho, total):
        if indice == len(fases):
            fases.append(fase)

    _analizar(muestra, "SHA-1", progreso=progreso)
    unidad = str(muestra)[:2].upper() + "\\"
    assert fases == [analisis.CONSTRUYENDO, analisis.COMPARANDO,
                     "Calculando hashes (SHA-1 parcial) " + unidad, analisis.COMPARANDO,
                     "Calculando hashes (SHA-1) " + unidad, analisis.COMPARANDO]


def test_el_progreso_nunca_supera_el_total(muestra):
    avances = []
    _analizar(muestra, progreso=lambda i, fase, hecho, total: avances.append((hecho, total)))
    assert all(hecho <= total for hecho, total in avances if total is not None)
    assert (28, 28) in avances


def test_cancelar_no_devuelve_resultado(muestra):
    control = analisis.Control()

    def progreso(indice, fase, hecho, total):
        if hecho == 5:
            control.cancelar()

    assert analisis.analizar([RutaBusqueda(str(muestra))], "MD5", progreso, control) is None


def test_pausar_y_reanudar_da_los_mismos_grupos(muestra):
    control = analisis.Control()
    pausado = threading.Event()

    def progreso(indice, fase, hecho, total):
        if hecho == 5 and not pausado.is_set():
            control.pausar()
            pausado.set()

    salida = []
    hilo = threading.Thread(target=lambda: salida.append(
        analisis.analizar([RutaBusqueda(str(muestra))], "MD5", progreso, control)))
    hilo.start()
    assert pausado.wait(10)
    hilo.join(0.3)
    assert hilo.is_alive()              # detenido en la pausa
    control.reanudar()
    hilo.join(10)
    assert _grupos(salida[0]) == _grupos(_analizar(muestra))


def test_listado_llega_antes_de_comparar(muestra):
    recibido = []
    _analizar(muestra, listado=lambda r: recibido.append((r.archivos, r.carpetas, len(r.grupos))))
    assert recibido == [(28, 10, 0)]


def test_grupos_de_una_carpeta_van_antes_que_los_de_sus_subcarpetas(muestra):
    """REQ-007 D-06: como en DCP, overlay y phone/overlay van al final."""
    primeros = [g[0].ruta for g in _analizar(muestra).grupos]
    base = str(muestra / "game" / "gui - copia")
    assert primeros[:12] == [base + "\\boton%02d.png" % i for i in range(12)]
    assert primeros[12:] == [base + "\\overlay\\menu.png", base + "\\phone\\overlay\\menu.png"]


def test_cada_archivo_de_un_grupo_lleva_su_hash(muestra):
    r = _analizar(muestra, "MD5")
    for grupo in r.grupos:
        assert grupo[0].hash == grupo[1].hash == hashes.hash_de_archivo(grupo[0].ruta, "MD5")
    assert r.terminado > 0


def test_byte_a_byte_deja_el_hash_vacio(muestra):
    assert {a.hash for g in _analizar(muestra, "Byte-to-Byte").grupos for a in g} == {""}


# ---- REQ-009: numero de grupo, carpetas protegidas y "Actualizar lista" ----

def test_cada_archivo_lleva_el_numero_de_su_grupo(muestra):
    r = _analizar(muestra)
    assert [[a.grupo for a in g] for g in r.grupos] == [[n, n] for n in range(1, 15)]


def test_analisis_respeta_las_carpetas_protegidas(muestra):
    from core import rutas
    base = muestra / "game" / "gui"
    ordenes = rutas.ordenar([], str(base), True)
    ordenes = rutas.ordenar(ordenes, str(base / "phone"), False)
    r = _analizar(muestra, ordenes=ordenes)
    protegidos = sorted(a.ruta for g in r.grupos for a in g if a.protegido)
    assert len(protegidos) == 13                # los 12 de gui\ y el de gui\overlay\
    assert all(p.startswith(str(base) + "\\") and "\\phone\\" not in p for p in protegidos)


def test_actualizar_lista_quita_los_que_ya_no_existen(muestra):
    from core import seleccion
    r = _analizar(muestra)
    (muestra / "game" / "gui" / "boton03.png").unlink()
    faltan = seleccion.ausentes(r)
    assert [a.ruta for a in faltan] == [str(muestra / "game" / "gui" / "boton03.png")]
    seleccion.quitar(r, faltan)
    assert r.en_grupos == 26                    # se fue tambien su pareja, ya sin duplicado
    assert (muestra / "game" / "gui - copia" / "boton03.png").is_file()


def test_actualizar_lista_quita_los_de_una_carpeta_borrada(muestra):
    from core import seleccion
    r = _analizar(muestra)
    shutil.rmtree(muestra / "game" / "gui" / "phone")
    seleccion.quitar(r, seleccion.ausentes(r))
    assert r.en_grupos == 26
    assert not any("\\phone\\" in a.ruta for g in r.grupos for a in g)
