"""Marcas del resultado (REQ-007 CAMBIO-07), con datos armados en memoria."""

from core.analisis import Archivo, Resultado


def _resultado():
    """Dos grupos de dos; el segundo archivo de cada grupo esta protegido."""
    grupos = [[Archivo("C:\\a\\uno.png", 100, 0.0, 0.0, False),
               Archivo("C:\\b\\uno.png", 100, 0.0, 0.0, True)],
              [Archivo("C:\\a\\dos.png", 250, 0.0, 0.0, False),
               Archivo("C:\\b\\dos.png", 250, 0.0, 0.0, True)]]
    return Resultado(grupos=grupos)


def test_marcar_y_desmarcar():
    r = _resultado()
    archivo = r.grupos[0][0]
    r.marcar(archivo)
    assert archivo.marcado
    r.marcar(archivo, False)
    assert not archivo.marcado


def test_protegido_no_se_marca():
    r = _resultado()
    protegido = r.grupos[0][1]
    r.marcar(protegido)
    assert not protegido.marcado
    assert r.marcados == 0


def test_totales_de_marcados():
    r = _resultado()
    assert (r.marcados, r.bytes_marcados) == (0, 0)
    for grupo in r.grupos:
        for archivo in grupo:
            r.marcar(archivo)
    assert (r.marcados, r.bytes_marcados) == (2, 350)


def test_analisis_nuevo_no_hereda_marcas(tmp_path):
    from core import analisis
    from core.rutas import RutaBusqueda
    for nombre in ("a.bin", "b.bin"):
        (tmp_path / nombre).write_bytes(b"x" * 100)
    lista = [RutaBusqueda(str(tmp_path))]
    primero = analisis.analizar(lista, "MD5")
    primero.marcar(primero.grupos[0][0])
    assert primero.marcados == 1
    assert analisis.analizar(lista, "MD5").marcados == 0
