"""Asistente de Seleccion (REQ-008 CAMBIO-04 y 05) sobre la muestra de SPEC 12.12."""

from core import seleccion
from core.analisis import Archivo, Resultado
from core.seleccion import POR_CARPETA, SOLO_UNO, TODOS_MENOS_UNO

DIA = 86400.0
R = "C:\\dcp-muestra\\"


def _archivo(ruta, modificado=5.0, creado=5.0, protegido=False):
    return Archivo(R + ruta, 100, creado * DIA, modificado * DIA, protegido)


def _muestra():
    """Los cuatro grupos de SPEC 12.12, en el orden de la lista."""
    return Resultado(grupos=[
        [_archivo("a\\fecha1.txt", 1, 3), _archivo("a\\fecha2.txt", 2, 2),
         _archivo("a\\fecha3.txt", 3, 1)],
        [_archivo("a\\informe 2.txt"), _archivo("a\\informe_copia.txt"),
         _archivo("a\\informe_final.txt")],
        [_archivo("a\\n.txt"), _archivo("a\\nn.txt"), _archivo("a\\nnn.txt")],
        [_archivo("bb\\ruta.txt"), _archivo("bb\\larga\\ruta.txt"), _archivo("a\\ruta.txt")],
    ])


def _sin_marcar(r, grupo):
    """Rutas, sin la raiz, de los archivos del grupo (desde 1) que quedaron sin marca."""
    return [a.ruta[len(R):] for a in r.grupos[grupo - 1] if not a.marcado]


def _marcados(r, grupo):
    return [a.ruta[len(R):] for a in r.grupos[grupo - 1] if a.marcado]


def _con(*reglas, estrategia=TODOS_MENOS_UNO):
    r = _muestra()
    seleccion.por_grupo(r, estrategia, [(c, "") if isinstance(c, str) else c for c in reglas])
    return r


def test_sin_reglas_conserva_el_ultimo_de_cada_grupo():
    r = _con()
    assert r.marcados == 8
    assert [_sin_marcar(r, g) for g in (1, 2, 3, 4)] == [
        ["a\\fecha3.txt"], ["a\\informe_final.txt"], ["a\\nnn.txt"], ["a\\ruta.txt"]]


def test_solo_uno_marca_el_primero_de_cada_grupo():
    r = _con(estrategia=SOLO_UNO)
    assert [_marcados(r, g) for g in (1, 2, 3, 4)] == [
        ["a\\fecha1.txt"], ["a\\informe 2.txt"], ["a\\n.txt"], ["bb\\ruta.txt"]]


def test_por_carpeta_marca_todos_menos_el_ultimo_de_cada_carpeta():
    r = _con(estrategia=POR_CARPETA)
    assert [_sin_marcar(r, g) for g in (1, 2, 3)] == [
        ["a\\fecha3.txt"], ["a\\informe_final.txt"], ["a\\nnn.txt"]]


def test_por_carpeta_sin_carpetas_repetidas_no_marca():
    assert _marcados(_con(estrategia=POR_CARPETA), 4) == []


def test_protegido_no_se_marca_y_es_el_que_se_conserva():
    r = Resultado(grupos=[[_archivo("a\\x.txt"), _archivo("b\\x.txt", protegido=True),
                           _archivo("c\\x.txt")]])
    seleccion.por_grupo(r, TODOS_MENOS_UNO)
    assert _marcados(r, 1) == ["a\\x.txt", "c\\x.txt"]
    seleccion.por_grupo(r, SOLO_UNO)
    assert _marcados(r, 1) == ["a\\x.txt"]


def test_grupo_con_todo_protegido_queda_sin_marcas():
    r = Resultado(grupos=[[_archivo("a\\x.txt", protegido=True),
                           _archivo("b\\x.txt", protegido=True)]])
    for estrategia in (TODOS_MENOS_UNO, SOLO_UNO, POR_CARPETA):
        seleccion.por_grupo(r, estrategia)
        assert r.marcados == 0


def test_modificacion_mas_antigua_conserva_la_mas_reciente():
    assert _sin_marcar(_con("modificacion_antigua"), 1) == ["a\\fecha3.txt"]


def test_creacion_mas_antigua_conserva_la_mas_reciente():
    assert _sin_marcar(_con("creacion_antigua"), 1) == ["a\\fecha1.txt"]


def test_opcion_mas_reciente_invierte_el_orden():
    assert _sin_marcar(_con("modificacion_reciente"), 1) == ["a\\fecha1.txt"]
    assert _sin_marcar(_con("creacion_reciente"), 1) == ["a\\fecha3.txt"]


def test_nombre_mas_largo_conserva_el_mas_corto():
    r = _con("nombre_largo")
    assert _sin_marcar(r, 3) == ["a\\n.txt"]
    assert _sin_marcar(r, 2) == ["a\\informe 2.txt"]
    assert _sin_marcar(_con("nombre_corto"), 3) == ["a\\nnn.txt"]


def test_ruta_mas_larga_conserva_la_carpeta_mas_corta():
    assert _sin_marcar(_con("ruta_larga"), 4) == ["a\\ruta.txt"]


def test_ruta_mas_corta_conserva_la_carpeta_mas_larga():
    assert _sin_marcar(_con("ruta_corta"), 4) == ["bb\\larga\\ruta.txt"]


def test_contiene_conserva_el_ultimo_que_no_lo_contiene():
    assert _sin_marcar(_con(("contiene", "COPIA")), 2) == ["a\\informe_final.txt"]


def test_no_contiene_conserva_el_que_lo_contiene():
    assert _sin_marcar(_con(("no_contiene", "copia")), 2) == ["a\\informe_copia.txt"]


def test_texto_vacio_no_cuenta():
    for clave in ("contiene", "no_contiene"):
        assert _sin_marcar(_con((clave, "")), 2) == ["a\\informe_final.txt"]


def test_la_regla_de_mas_arriba_manda():
    assert _sin_marcar(_con("modificacion_antigua", "creacion_antigua"), 1) == ["a\\fecha3.txt"]
    assert _sin_marcar(_con("creacion_antigua", "modificacion_antigua"), 1) == ["a\\fecha1.txt"]


def test_empate_conserva_el_ultimo():
    r = _con("modificacion_antigua")           # solo distingue en el grupo 1
    assert [_sin_marcar(r, g) for g in (2, 3, 4)] == [
        ["a\\informe_final.txt"], ["a\\nnn.txt"], ["a\\ruta.txt"]]
    r = _con("pequenos")                       # todos pesan lo mismo
    assert _sin_marcar(r, 1) == ["a\\fecha3.txt"]


def test_dejar_marcas_aplica_solo_a_los_no_marcados():
    r = _muestra()
    r.marcar(r.grupos[2][2])                    # nnn.txt, a mano
    seleccion.por_grupo(r, TODOS_MENOS_UNO, dejar_marcas=True)
    assert _sin_marcar(r, 3) == ["a\\nn.txt"]
    assert _sin_marcar(r, 1) == ["a\\fecha3.txt"]


def test_sin_dejar_marcas_empieza_de_cero():
    r = _muestra()
    r.marcar(r.grupos[2][2])
    seleccion.por_grupo(r, TODOS_MENOS_UNO)
    assert _sin_marcar(r, 3) == ["a\\nnn.txt"]


def test_desmarcar_todo():
    r = _con()
    seleccion.desmarcar_todo(r)
    assert r.marcados == 0


def test_invertir_no_marca_protegidos():
    r = Resultado(grupos=[[_archivo("a\\x.txt"), _archivo("b\\x.txt", protegido=True),
                           _archivo("c\\x.txt")]])
    r.marcar(r.grupos[0][0])
    seleccion.invertir(r)
    assert _marcados(r, 1) == ["c\\x.txt"]
    r = _con()
    seleccion.invertir(r)                       # un grupo puede quedar entero marcado...
    assert r.marcados == 4
    seleccion.desmarcar_todo(r)
    seleccion.invertir(r)
    assert r.marcados == 12                     # ...como aqui


def test_restaurar_devuelve_las_marcas_anteriores():
    r = _muestra()
    r.marcar(r.grupos[0][1])                    # a mano
    foto = seleccion.marcas(r)
    seleccion.por_grupo(r, TODOS_MENOS_UNO)
    seleccion.restaurar(r, foto)
    assert _marcados(r, 1) == ["a\\fecha2.txt"]
    assert r.marcados == 1
