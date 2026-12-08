"""Eliminar archivos (REQ-014): reglas de seguridad sobre una carpeta temporal.

Ningun test usa la Papelera real (D-06): o se borra directo, sin Papelera ni shell, o la
llamada a Windows se cambia por un doble que anota que se le pidio y borra directo.
"""

import os

from core import acciones
from core.analisis import Archivo, Control, Resultado

DIRECTO = {"papelera": False, "shell": False, "saltar": True, "carpetas_vacias": True,
           "proteccion": True}


def _archivo(ruta, contenido=b"x" * 100, protegido=False, marcado=False):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(contenido)
    info = os.stat(ruta)
    return Archivo(str(ruta), info.st_size, info.st_mtime, info.st_mtime, protegido, marcado)


def _resultado(tmp_path):
    """Dos grupos: a/uno-b/uno y a/dos-b/dos; las copias de b, marcadas."""
    grupos = []
    for nombre in ("uno", "dos"):
        contenido = nombre.encode() * 50
        grupos.append([_archivo(tmp_path / "a" / (nombre + ".txt"), contenido),
                       _archivo(tmp_path / "b" / (nombre + ".txt"), contenido, marcado=True)])
    return Resultado(grupos=grupos)


def _opciones(**cambios):
    return dict(DIRECTO, **cambios)


def test_opciones_por_defecto_todas_marcadas():
    assert acciones.opciones_de_ajustes(None) == dict.fromkeys(acciones.OPCIONES, True)
    assert acciones.opciones_de_ajustes({"papelera": False, "otra": 1, "saltar": "x"}) == {
        "papelera": False, "shell": True, "saltar": True, "carpetas_vacias": True,
        "proteccion": True}


def test_elimina_solo_los_marcados(tmp_path):
    r = _resultado(tmp_path)
    archivos, conservados = acciones.preparar(r)
    informe = acciones.eliminar(archivos, _opciones(), [str(tmp_path)])
    assert not conservados
    assert sorted(os.path.basename(a.ruta) for a in informe.eliminados) == ["dos.txt", "uno.txt"]
    assert (tmp_path / "a" / "uno.txt").exists() and (tmp_path / "a" / "dos.txt").exists()
    assert not (tmp_path / "b" / "uno.txt").exists()
    assert informe.bytes == sum(a.tamano for a in informe.eliminados)


def test_protegido_no_se_elimina(tmp_path):
    r = _resultado(tmp_path)
    r.grupos[0][1].protegido = True         # marcado a mano por error: igual no se toca
    archivos, _ = acciones.preparar(r, proteccion=False)
    acciones.eliminar(archivos, _opciones(proteccion=False), [str(tmp_path)])
    assert (tmp_path / "b" / "uno.txt").exists()
    assert not (tmp_path / "b" / "dos.txt").exists()


def test_proteccion_conserva_el_primero_del_grupo(tmp_path):
    r = _resultado(tmp_path)
    for a in r.grupos[0]:
        a.marcado = True
    archivos, conservados = acciones.preparar(r)
    lineas = []
    acciones.eliminar(archivos, _opciones(), [str(tmp_path)], lineas.append,
                      conservados=conservados)
    assert conservados == [r.grupos[0][0]]
    assert (tmp_path / "a" / "uno.txt").exists()
    assert not (tmp_path / "b" / "uno.txt").exists()
    assert lineas[0] == "Conservado por Protección: %s" % r.grupos[0][0].ruta


def test_sin_proteccion_puede_vaciar_un_grupo(tmp_path):
    r = _resultado(tmp_path)
    for a in r.grupos[0]:
        a.marcado = True
    archivos, conservados = acciones.preparar(r, proteccion=False)
    acciones.eliminar(archivos, _opciones(proteccion=False), [str(tmp_path)])
    assert not conservados
    assert not (tmp_path / "a" / "uno.txt").exists()


def test_archivo_cambiado_desde_el_analisis_no_se_elimina(tmp_path):
    r = _resultado(tmp_path)
    cambiado = r.grupos[0][1]
    (tmp_path / "b" / "uno.txt").write_bytes(b"otro contenido mas largo" * 20)
    archivos, _ = acciones.preparar(r)
    informe = acciones.eliminar(archivos, _opciones(), [str(tmp_path)])
    assert (tmp_path / "b" / "uno.txt").exists()
    assert informe.saltados == [(cambiado.ruta, "cambió desde el análisis")]
    assert cambiado not in informe.eliminados


def test_error_detiene_y_se_informa(tmp_path):
    r = _resultado(tmp_path)
    os.remove(r.grupos[0][1].ruta)          # el primero ya no existe
    archivos, _ = acciones.preparar(r)
    lineas = []
    informe = acciones.eliminar(archivos, _opciones(saltar=False), [str(tmp_path)],
                                lineas.append)
    assert informe.detenido == "ya no existe"
    assert not informe.eliminados
    assert (tmp_path / "b" / "dos.txt").exists()        # no se siguio
    assert lineas[0] == "Error: %s (ya no existe). Operación detenida." % r.grupos[0][1].ruta


def test_saltar_problematicos_sigue_y_lo_anota(tmp_path):
    r = _resultado(tmp_path)
    os.remove(r.grupos[0][1].ruta)
    archivos, _ = acciones.preparar(r)
    lineas = []
    informe = acciones.eliminar(archivos, _opciones(), [str(tmp_path)], lineas.append)
    assert informe.saltados == [(r.grupos[0][1].ruta, "ya no existe")]
    assert informe.eliminados == [r.grupos[1][1]]
    assert lineas[0].startswith("Saltado: ")
    assert lineas[-1] == "1 archivo(s) eliminado(s) (150 Bytes)"     # "dos" * 50


def test_cancelar_detiene_entre_archivos(tmp_path):
    r = _resultado(tmp_path)
    archivos, _ = acciones.preparar(r)
    control = Control()

    def borrar_y_cancelar(ruta, papelera, shell):
        os.remove(ruta)
        control.cancelar()

    informe = acciones.eliminar(archivos, _opciones(), [str(tmp_path)], control=control,
                                borrar=borrar_y_cancelar)
    assert informe.cancelado and len(informe.eliminados) == 1
    assert os.path.exists(archivos[1].ruta)


def test_elimina_las_carpetas_que_quedaron_vacias(tmp_path):
    r = Resultado(grupos=[[_archivo(tmp_path / "a" / "f.txt"),
                           _archivo(tmp_path / "b" / "c" / "d" / "f.txt", marcado=True)]])
    informe = acciones.eliminar(acciones.preparar(r)[0], _opciones(), [str(tmp_path)])
    assert not (tmp_path / "b").exists()
    assert informe.carpetas == [str(tmp_path / "b" / "c" / "d"), str(tmp_path / "b" / "c"),
                                str(tmp_path / "b")]
    assert tmp_path.exists()                # la ruta de busqueda nunca


def test_no_toca_carpetas_que_ya_estaban_vacias(tmp_path):
    (tmp_path / "b" / "vacia").mkdir(parents=True)
    (tmp_path / "otra_vacia").mkdir()
    r = Resultado(grupos=[[_archivo(tmp_path / "a" / "f.txt"),
                           _archivo(tmp_path / "b" / "f.txt", marcado=True)]])
    informe = acciones.eliminar(acciones.preparar(r)[0], _opciones(), [str(tmp_path)])
    assert (tmp_path / "b" / "vacia").exists() and (tmp_path / "otra_vacia").exists()
    assert not informe.carpetas             # b no quedo vacia: tiene su subcarpeta


def test_no_sube_mas_alla_de_la_ruta_de_busqueda(tmp_path):
    raiz = tmp_path / "raiz"
    r = Resultado(grupos=[[_archivo(tmp_path / "fuera" / "f.txt"),
                           _archivo(raiz / "f.txt", marcado=True)]])
    acciones.eliminar(acciones.preparar(r)[0], _opciones(), [str(raiz)])
    assert raiz.exists()


def test_sin_carpetas_vacias_no_borra_carpetas(tmp_path):
    r = _resultado(tmp_path)
    acciones.eliminar(acciones.preparar(r)[0], _opciones(carpetas_vacias=False),
                      [str(tmp_path)])
    assert (tmp_path / "b").is_dir()


def test_por_defecto_va_a_la_papelera(tmp_path):
    r = _resultado(tmp_path)
    pedidos = []

    def doble(ruta, papelera, shell):
        pedidos.append((os.path.basename(ruta), papelera, shell))
        (os.rmdir if os.path.isdir(ruta) else os.remove)(ruta)

    lineas = []
    opciones = acciones.opciones_de_ajustes(None)
    acciones.eliminar(acciones.preparar(r)[0], opciones, [str(tmp_path)], lineas.append,
                      borrar=doble)
    assert pedidos == [("uno.txt", True, True), ("dos.txt", True, True), ("b", True, True)]
    assert lineas[0].startswith("Enviado a la Papelera: ")


def test_sin_papelera_ni_shell_borra_directo(tmp_path):
    ruta = tmp_path / "f.txt"
    ruta.write_text("x")
    acciones.borrar_en_windows(str(ruta), papelera=False, shell=False)
    assert not ruta.exists()
    (tmp_path / "c").mkdir()
    acciones.borrar_en_windows(str(tmp_path / "c"), papelera=False, shell=False)
    assert not (tmp_path / "c").exists()


def test_shell_permanente_borra_sin_papelera(tmp_path):
    """El shell sin FOF_ALLOWUNDO borra para siempre: no deja nada en la Papelera."""
    ruta = tmp_path / "f.txt"
    ruta.write_text("x")
    acciones.borrar_en_windows(str(ruta), papelera=False, shell=True)
    assert not ruta.exists()
