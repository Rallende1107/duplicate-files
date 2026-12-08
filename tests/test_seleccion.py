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


# ---- menu de fila (REQ-009 CAMBIO-02 y 05) ----

M = "C:\\m\\"


def _lista():
    """Cinco grupos: carpetas a\\ y b\\, la subcarpeta b\\n2\\n3\\ y otra unidad."""
    def grupo(*rutas):
        return [Archivo(r if ":" in r else M + r, 100, 0.0, 0.0, False) for r in rutas]
    return Resultado(grupos=[
        grupo("a\\azul.png", "b\\n2\\n3\\azul.PNG"),
        grupo("a\\informe.txt", "b\\informe.txt"),
        grupo("a\\rojo.png", "b\\rojo.png", "b\\n2\\n3\\rojo.png"),
        grupo("a\\tono.wav", "D:\\x\\tono.wav"),
        grupo("b\\solo.txt", "b\\solo2.txt"),
    ])


def _marcadas(r):
    return [a.ruta.removeprefix(M) for g in r.grupos for a in g if a.marcado]


def _donde(alcance, referencia=M + "b", valor=True, r=None):
    r = r or _lista()
    seleccion.marcar_donde(r, referencia, alcance, valor)
    return _marcadas(r)


def test_marcar_los_de_este_tipo():
    assert _donde(seleccion.TIPO, M + "a\\azul.png") == [
        "a\\azul.png", "b\\n2\\n3\\azul.PNG", "a\\rojo.png", "b\\rojo.png",
        "b\\n2\\n3\\rojo.png"]                  # la extension, sin distinguir mayusculas


def test_marcar_los_de_esta_carpeta():
    assert _donde(seleccion.CARPETA) == ["b\\informe.txt", "b\\rojo.png", "b\\solo.txt",
                                         "b\\solo2.txt"]


def test_marcar_los_de_este_arbol():
    assert _donde(seleccion.ARBOL) == ["b\\n2\\n3\\azul.PNG", "b\\informe.txt", "b\\rojo.png",
                                       "b\\n2\\n3\\rojo.png", "b\\solo.txt", "b\\solo2.txt"]


def test_marcar_los_de_esta_unidad():
    assert _donde(seleccion.UNIDAD, "d:\\otra\\cosa.txt") == ["D:\\x\\tono.wav"]


def test_marcar_fuera_de_la_carpeta_con_duplicado_dentro():
    assert _donde(seleccion.FUERA_DE_CARPETA) == ["a\\informe.txt", "a\\rojo.png",
                                                  "b\\n2\\n3\\rojo.png"]


def test_marcar_fuera_del_arbol_con_duplicado_dentro():
    assert _donde(seleccion.FUERA_DE_ARBOL) == ["a\\azul.png", "a\\informe.txt", "a\\rojo.png"]


def test_marcar_los_de_la_carpeta_con_duplicado_fuera():
    assert _donde(seleccion.EN_CARPETA_CON_FUERA) == ["b\\informe.txt", "b\\rojo.png"]


def test_marcar_los_del_arbol_con_duplicado_fuera():
    assert _donde(seleccion.EN_ARBOL_CON_FUERA) == [
        "b\\n2\\n3\\azul.PNG", "b\\informe.txt", "b\\rojo.png", "b\\n2\\n3\\rojo.png"]


def test_desmarcar_con_los_mismos_alcances():
    r = _lista()
    seleccion.invertir(r)                       # todo marcado
    assert _donde(seleccion.ARBOL, valor=False, r=r) == [
        "a\\azul.png", "a\\informe.txt", "a\\rojo.png", "a\\tono.wav", "D:\\x\\tono.wav"]
    assert _donde(seleccion.TIPO, M + "a\\tono.wav", valor=False, r=r) == [
        "a\\azul.png", "a\\informe.txt", "a\\rojo.png"]


def test_marcar_y_desmarcar_los_seleccionados():
    r = _lista()
    elegidos = [r.grupos[0][0], r.grupos[2][1]]
    seleccion.marcar_estos(r, elegidos)
    assert _marcadas(r) == ["a\\azul.png", "b\\rojo.png"]
    seleccion.marcar_estos(r, elegidos[:1], False)
    assert _marcadas(r) == ["b\\rojo.png"]


def test_protegido_no_se_marca_desde_el_menu():
    r = _lista()
    r.grupos[1][1].protegido = True             # b\informe.txt
    assert "b\\informe.txt" not in _donde(seleccion.CARPETA, r=r)
    seleccion.marcar_estos(r, r.grupos[1])
    assert _marcadas(r).count("b\\informe.txt") == 0


def test_quitar_deja_fuera_los_grupos_de_uno():
    r = _lista()
    seleccion.quitar(r, [r.grupos[1][0], r.grupos[2][0]])
    assert [[a.ruta.removeprefix(M) for a in g] for g in r.grupos][1:3] == [
        ["b\\rojo.png", "b\\n2\\n3\\rojo.png"], ["a\\tono.wav", "D:\\x\\tono.wav"]]
    assert len(r.grupos) == 4                   # el de "informe" quedo con uno y se fue


def test_quitar_conserva_el_numero_de_los_grupos():
    r = _lista()
    seleccion.quitar(r, r.grupos[1] + r.grupos[2][:2])
    assert [g[0].grupo for g in r.grupos] == [1, 4, 5]


def test_quitar_actualiza_archivos_y_bytes_en_grupos():
    r = _lista()
    assert (r.en_grupos, r.bytes_en_grupos) == (11, 1100)
    seleccion.quitar(r, r.grupos[1] + r.grupos[2][:1])
    assert (r.en_grupos, r.bytes_en_grupos, r.originales) == (8, 800, 4)


def test_deshacer_tras_quitar_no_marca_otros_archivos():
    r = _lista()
    r.marcar(r.grupos[2][0])                    # a\rojo.png, a mano
    foto = seleccion.marcas(r)
    seleccion.marcar_donde(r, M + "b", seleccion.ARBOL)
    seleccion.quitar(r, r.grupos[0])            # se va el primer grupo: las filas se corren
    seleccion.restaurar(r, foto)
    assert _marcadas(r) == ["a\\rojo.png"]


# ---- REQ-013: cuarta estrategia, reglas 5 a 7, patron de texto y ubicacion ----

def test_cuarta_estrategia_marca_todos_menos_un_conjunto():
    r = _con(("contiene", "copia"), estrategia=seleccion.POR_CONJUNTOS)
    assert _marcados(r, 2) == ["a\\informe_copia.txt"]
    r = _con("nombre_largo", estrategia=seleccion.POR_CONJUNTOS)
    assert _sin_marcar(r, 3) == ["a\\n.txt"]
    assert _sin_marcar(r, 2) == ["a\\informe 2.txt"]          # los dos de 17 letras, un conjunto


def test_cuarta_estrategia_empate_no_marca():
    assert _con("pequenos", estrategia=seleccion.POR_CONJUNTOS).marcados == 0
    assert _marcados(_con("modificacion_antigua", estrategia=seleccion.POR_CONJUNTOS), 4) == []


def test_cuarta_estrategia_sin_reglas_no_marca():
    assert _con(estrategia=seleccion.POR_CONJUNTOS).marcados == 0


def test_regla_6_menor_marca_el_menor():
    assert _sin_marcar(_con(("menor", "", seleccion.MODIFICADO)), 1) == ["a\\fecha3.txt"]
    assert _sin_marcar(_con(("menor", "", seleccion.NOMBRE)), 3) == ["a\\nnn.txt"]
    r = Resultado(grupos=[[_archivo("a\\x.txt"), _archivo("b\\x.txt")]])
    r.grupos[0][1].hash = "ab"
    seleccion.por_grupo(r, TODOS_MENOS_UNO, [("menor", "", seleccion.HASH)])
    assert _marcados(r, 1) == ["a\\x.txt"]                    # vacio, el menor


def test_regla_6_mayor_marca_el_mayor():
    assert _sin_marcar(_con(("mayor", "", seleccion.MODIFICADO)), 1) == ["a\\fecha1.txt"]
    assert _sin_marcar(_con(("mayor", "", seleccion.NOMBRE)), 3) == ["a\\n.txt"]
    r = Resultado(grupos=[[_archivo("a\\x.txt"), _archivo("b\\x.txt")]])
    r.grupos[0][1].hash = "ab"
    seleccion.por_grupo(r, TODOS_MENOS_UNO, [("mayor", "", seleccion.HASH)])
    assert _marcados(r, 1) == ["b\\x.txt"]


def test_regla_7_empieza_por_sin_mayusculas():
    r = _con(("empieza", "INFORME_"))
    assert _sin_marcar(r, 2) == ["a\\informe 2.txt"]
    assert _sin_marcar(_con(("empieza", "")), 2) == ["a\\informe_final.txt"]   # vacio no cuenta


def test_regla_7_en_columna_ruta():
    assert _sin_marcar(_con(("no_contiene", "LARGA", seleccion.RUTA)), 4) == [
        "bb\\larga\\ruta.txt"]
    leer = lambda a, c: "Archivo TXT" if c == seleccion.TIPO_DE_ARCHIVO else ""  # noqa: E731
    r = _muestra()
    seleccion.por_grupo(r, SOLO_UNO, [("empieza", "archivo", seleccion.TIPO_DE_ARCHIVO)],
                        texto_de=leer)              # como lo escribe la lista
    assert _marcados(r, 1) == ["a\\fecha1.txt"]


def test_profundidad_cuenta_carpetas():
    assert seleccion._profundidad(Archivo("C:\\a\\b\\x.txt", 1, 0.0, 0.0, False)) == 2
    assert _marcados(_con("profundidad_mayor", estrategia=SOLO_UNO), 4) == ["bb\\larga\\ruta.txt"]
    assert _sin_marcar(_con("profundidad_menor"), 4) == ["bb\\larga\\ruta.txt"]


def test_protegido_no_se_marca_y_pasa_al_siguiente():
    r = _muestra()
    r.grupos[2][2].protegido = True                         # nnn.txt, el mas largo
    seleccion.por_grupo(r, SOLO_UNO, [("nombre_largo", "")])
    assert _marcados(r, 3) == ["a\\nn.txt"]
    seleccion.por_grupo(r, TODOS_MENOS_UNO, [("nombre_largo", "")])
    assert _marcados(r, 3) == ["a\\n.txt", "a\\nn.txt"]


def _nombre(a):
    return seleccion.texto_de(a, seleccion.NOMBRE)


def _patron(patron, r=None, **opciones):
    r = r or _muestra()
    seleccion.por_patron(r, _nombre, patron, **opciones)
    return r


def test_patron_marca_grupo_entero():
    r = _patron("FECHA")
    assert r.marcados == 3 and _sin_marcar(r, 1) == []
    assert _patron("n.txt", completa=True).marcados == 1
    assert _patron("FECHA", mayusculas=True).marcados == 0


def test_patron_salta_protegidos():
    r = _muestra()
    r.grupos[0][1].protegido = True
    assert _marcados(_patron("fecha", r), 1) == ["a\\fecha1.txt", "a\\fecha3.txt"]


def test_patron_desmarcar_solo_coincidencias():
    r = _muestra()
    seleccion.invertir(r)
    _patron("informe", r, valor=False)
    assert r.marcados == 9 and _marcados(r, 2) == []


def test_patron_expresion_regular():
    r = _patron(r"^N+\.txt$", regular=True)
    assert _marcados(r, 3) == ["a\\n.txt", "a\\nn.txt", "a\\nnn.txt"] and r.marcados == 3
    assert _patron(r"^N", regular=True, mayusculas=True).marcados == 0
    r = _muestra()
    r.marcar(r.grupos[0][0])
    assert _patron("[", r, regular=True).marcados == 1      # mal escrita: no hace nada
    assert _patron("").marcados == 0


def test_patron_sustituye_marcas_sin_dejar():
    r = _muestra()
    r.marcar(r.grupos[0][0])                                # fecha1, a mano
    _patron("informe", r)
    assert r.marcados == 3 and _marcados(r, 1) == []
    r.marcar(r.grupos[0][0])
    _patron("n", r, completa=False, dejar_marcas=True)
    assert "a\\fecha1.txt" in _marcados(r, 1)


def _ubicacion(r=None, **opciones):
    r = r or _lista()
    seleccion.por_ubicacion(r, M + "b", **opciones)
    return _marcadas(r)


def test_ubicacion_marca_afuera():
    assert _ubicacion() == ["a\\azul.png", "a\\informe.txt", "a\\rojo.png"]
    r = _lista()
    seleccion.invertir(r)                                   # todo marcado
    assert _ubicacion(r) == ["a\\azul.png", "a\\informe.txt", "a\\rojo.png", "a\\tono.wav",
                             "D:\\x\\tono.wav", "b\\solo.txt", "b\\solo2.txt"]


def test_ubicacion_marcar_dentro():
    assert _ubicacion(afuera=False) == ["b\\n2\\n3\\azul.PNG", "b\\informe.txt", "b\\rojo.png",
                                        "b\\n2\\n3\\rojo.png"]
    r = _lista()
    seleccion.invertir(r)
    assert "a\\azul.png" not in _ubicacion(r, afuera=False)


def test_ubicacion_sin_conservar_deja_marcas():
    r = _lista()
    seleccion.invertir(r)
    _ubicacion(r, conservar=False)
    _ubicacion(r, afuera=False, conservar=False)
    assert r.marcados == 11


def test_ubicacion_sin_subcarpetas():
    assert _ubicacion(afuera=False, subcarpetas=False) == ["b\\informe.txt", "b\\rojo.png"]
    assert _ubicacion(subcarpetas=False) == ["a\\informe.txt", "a\\rojo.png",
                                             "b\\n2\\n3\\rojo.png"]
    assert seleccion.por_ubicacion(_lista(), "") is None
