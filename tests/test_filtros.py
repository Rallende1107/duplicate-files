"""Que filas dejan pasar los filtros (REQ-010, core.filtros). Muestra de SPEC 12.15."""

from core import filtros as f
from core.analisis import Archivo, Resultado
from core.filtros import Filtros, visibles, vista

M = "C:\\m\\"
KB = 1024


def _muestra():
    """15 archivos en 6 grupos, como la muestra de la prueba en DCP."""
    def grupo(nombre, tamano, *carpetas):
        return [Archivo(M + c + nombre, tamano, 0.0, 0.0, False) for c in carpetas]
    return Resultado(grupos=[
        grupo("cancion.mp3", 300 * KB, "a\\", "a\\sub\\", "b\\", "c\\"),
        grupo("doc.txt", 50 * KB, "a\\", "b\\", "c\\"),
        grupo("foto.png", 2 * KB, "a\\", "b\\"),
        grupo("imagen.jpg", 600 * KB, "a\\", "c\\"),
        grupo("nota.txt", 1 * KB, "a\\", "b\\"),
        grupo("video.mp4", 10 * KB, "b\\", "c\\"),
    ])


def _marcada(r):
    """Las marcas de la prueba: 1 de 4 en el grupo 1, el grupo 2 entero y 1 de 2 en el 4."""
    for a in (r.grupos[0][0], *r.grupos[1], r.grupos[3][0]):
        a.marcado = True
    return r


def _nombres(filas):
    return [a.ruta.removeprefix(M) for a in filas]


def _grupos(filas):
    return sorted({a.grupo for a in filas})


def test_marcado_y_no_marcado():
    r = _marcada(_muestra())
    assert len(visibles(r, Filtros(marcas=f.MARCADO))) == 5
    assert all(not a.marcado for a in visibles(r, Filtros(marcas=f.NO_MARCADO)))
    assert len(visibles(r, Filtros(marcas=f.NO_MARCADO))) == 10


def test_grupo_con_y_sin_marcas():
    r = _marcada(_muestra())
    con = visibles(r, Filtros(marcas=f.GRUPO_CON_MARCAS))
    assert len(con) == 9 and _grupos(con) == [1, 2, 4]           # grupos enteros (12.15)
    assert _grupos(visibles(r, Filtros(marcas=f.GRUPO_SIN_MARCAS))) == [3, 5, 6]


def test_grupo_con_algunas_y_todo_marcado():
    r = _marcada(_muestra())
    assert _grupos(visibles(r, Filtros(marcas=f.GRUPO_ALGUNOS))) == [1, 4]
    assert _grupos(visibles(r, Filtros(marcas=f.GRUPO_TODOS))) == [2]


def test_protegido():
    r = _muestra()
    r.grupos[2][1].protegido = True
    assert _nombres(visibles(r, Filtros(marcas=f.PROTEGIDO))) == ["b\\foto.png"]


def test_grupos_por_numero_de_archivos():
    r = _muestra()
    assert _grupos(visibles(r, Filtros(grupos_archivos=(3, 100)))) == [1, 2]


def test_grupos_por_suma_de_tamanos():
    """1 MB o mas: el grupo de 4 x 300 KB y el de 2 x 600 KB, aunque ningun archivo llega."""
    r = _muestra()
    assert _grupos(visibles(r, Filtros(grupos_tamano=(1024 * KB, 100 * KB ** 3)))) == [1, 4]


def test_tamano_de_archivo():
    r = _muestra()
    assert _grupos(visibles(r, Filtros(tamano_archivo=(100 * KB, 1024 * KB)))) == [1, 4]


def test_predefinido_por_patron():
    r = _muestra()
    r.grupos[3][1].ruta = M + "c\\IMAGEN.JPEG"                   # *.jp*g, sin mayusculas
    assert _grupos(visibles(r, Filtros(predefinido="Imágenes"))) == [3, 4]
    assert _grupos(visibles(r, Filtros(predefinido="Audio / Música"))) == [1]
    assert _grupos(visibles(r, Filtros(predefinido="Documentos"))) == [2, 5]
    assert len(visibles(r, Filtros(predefinido="Todo"))) == 15


def test_por_seleccion():
    r = _muestra()
    elegidos = [r.grupos[0][1], r.grupos[4][0]]
    assert visibles(r, Filtros(seleccion=frozenset(id(a) for a in elegidos))) == elegidos


def test_por_ruta_y_por_arbol():
    r = _muestra()
    assert len(visibles(r, Filtros(ruta=(M + "a", False)))) == 5     # sin a\sub
    assert len(visibles(r, Filtros(ruta=(M + "a", True)))) == 6


def test_por_grupo():
    r = _muestra()
    assert _nombres(visibles(r, Filtros(grupo=4))) == ["a\\imagen.jpg", "c\\imagen.jpg"]


def test_por_tipo():
    r = _muestra()
    r.grupos[2][0].ruta = M + "a\\FOTO.PNG"
    assert _grupos(visibles(r, Filtros(tipo=".png"))) == [3]
    assert len(visibles(r, Filtros(tipo=".png"))) == 2


def test_varios_filtros_se_suman():
    """"Marcado" + "Grupos 3 a 100" dejo 4 filas; "Ruta b" + "Tipo .png", 1 (12.15)."""
    r = _marcada(_muestra())
    assert len(visibles(r, Filtros(marcas=f.MARCADO, grupos_archivos=(3, 100)))) == 4
    assert _nombres(visibles(r, Filtros(ruta=(M + "b", False), tipo=".png"))) == ["b\\foto.png"]


def test_mostrar_el_grupo_entero():
    r = _marcada(_muestra())
    filtros = Filtros(marcas=f.MARCADO, grupos_archivos=(3, 100), grupos_enteros=True)
    assert len(visibles(r, filtros)) == 7


def test_sin_filtros_pasa_todo():
    r = _muestra()
    assert visibles(r, Filtros()) == [a for g in r.grupos for a in g]
    assert Filtros().activos() == 0 and Filtros(grupos_enteros=True).activos() == 0
    assert Filtros(marcas=f.MARCADO, tipo=".png").activos() == 2


def test_vista_no_renumera_los_grupos():
    r = _muestra()
    v = vista(r, visibles(r, Filtros(grupo=4)))
    assert [[a.grupo for a in g] for g in v.grupos] == [[4, 4]]
    assert [a.grupo for g in r.grupos for a in g][-1] == 6
    assert v.grupos[0][0] is r.grupos[3][0]                       # los mismos archivos


def test_rango_con_extremos_incluidos():
    r = _muestra()
    assert _grupos(visibles(r, Filtros(grupos_archivos=(2, 3)))) == [2, 3, 4, 5, 6]
    assert _grupos(visibles(r, Filtros(tamano_archivo=(2 * KB, 2 * KB)))) == [3]


# ---- texto: "Usar como filtro" (REQ-011, SPEC 12.16) ----

def test_coincide_dentro_sin_mayusculas():
    assert f.coincide("rojo.png", "Rojo") and f.coincide("Rojo.png", "OJO")
    assert not f.coincide("azul.png", "rojo")


def test_coincide_distingue_mayusculas():
    assert f.coincide("Rojo.png", "Rojo", mayusculas=True)
    assert not f.coincide("rojo.png", "Rojo", mayusculas=True)


def test_coincide_columna_completa():
    assert not f.coincide("notas.txt", "notas", completa=True)
    assert f.coincide("notas.txt", "notas.txt", completa=True)


def test_coincide_completa_sin_mayusculas():
    assert f.coincide("notas.txt", "NOTAS.TXT", completa=True)
    assert not f.coincide("notas.txt", "NOTAS.TXT", mayusculas=True, completa=True)


def test_filtro_de_texto_se_suma_a_los_demas():
    r = _muestra()
    txt = frozenset(id(a) for g in r.grupos for a in g if a.ruta.endswith(".txt"))
    filas = visibles(r, Filtros(texto=("txt", txt), ruta=(M + "a", False)))
    assert _nombres(filas) == ["a\\doc.txt", "a\\nota.txt"]
    assert Filtros(texto=("txt", txt)).activos() == 1
