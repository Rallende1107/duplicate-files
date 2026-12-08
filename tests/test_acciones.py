"""Eliminar archivos (REQ-014): reglas de seguridad sobre una carpeta temporal.

Ningun test usa la Papelera real (D-06): o se borra directo, sin Papelera ni shell, o la
llamada a Windows se cambia por un doble que anota que se le pidio y borra directo.
"""

import os
from types import SimpleNamespace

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


# ---- mover y copiar (REQ-015) ----

def _traslado(**cambios):
    """Las casillas de 10b, sin el shell para ir directo."""
    return dict(acciones.traslado_de_ajustes(None), shell=False, **cambios)


def _destino(tmp_path):
    destino = tmp_path / "destino"
    destino.mkdir()
    return destino


def test_traslado_por_defecto_como_10b():
    assert acciones.traslado_de_ajustes(None) == {
        "sobrescribir": False, "shell": True, "saltar": True, "carpetas_vacias": True,
        "proteccion": True, "destino": "", "subcarpetas": acciones.PLANO}
    raro = acciones.traslado_de_ajustes({"sobrescribir": "si", "destino": 3, "subcarpetas": "x",
                                         "shell": False})
    assert not raro["sobrescribir"] and raro["destino"] == "" and not raro["shell"]
    assert raro["subcarpetas"] == acciones.PLANO


def test_mover_lleva_los_marcados_y_los_quita_del_resultado(tmp_path):
    r = _resultado(tmp_path)
    destino = _destino(tmp_path)
    archivos, conservados = acciones.preparar(r)
    lineas = []
    informe = acciones.trasladar(archivos, str(destino), _traslado(carpetas_vacias=False),
                                 True, [str(tmp_path)], lineas.append, conservados=conservados)
    assert informe.hechos == [r.grupos[0][1], r.grupos[1][1]]
    assert sorted(os.listdir(destino)) == ["dos.txt", "uno.txt"]
    assert not (tmp_path / "b" / "uno.txt").exists()
    assert (tmp_path / "a" / "uno.txt").exists()
    assert lineas[0] == "Movido: %s a %s" % (r.grupos[0][1].ruta, destino / "uno.txt")
    assert lineas[-1] == "2 archivo(s) movido(s) (300 Bytes)"


def test_copiar_no_toca_el_origen_ni_el_resultado(tmp_path):
    r = _resultado(tmp_path)
    destino = _destino(tmp_path)
    archivos, _ = acciones.preparar(r, proteccion=False)
    lineas = []
    informe = acciones.trasladar(archivos, str(destino), _traslado(), False, [str(tmp_path)],
                                 lineas.append)
    assert len(informe.hechos) == 2 and not informe.carpetas
    assert (tmp_path / "b" / "uno.txt").exists() and (destino / "uno.txt").exists()
    assert (destino / "uno.txt").read_bytes() == (tmp_path / "b" / "uno.txt").read_bytes()
    assert [a.marcado for g in r.grupos for a in g] == [False, True, False, True]
    assert lineas[-1] == "2 archivo(s) copiado(s) (300 Bytes)"


def test_no_sobrescribe_si_no_se_pide(tmp_path):
    r = _resultado(tmp_path)
    destino = _destino(tmp_path)
    (destino / "uno.txt").write_bytes(b"ya estaba")
    archivos, _ = acciones.preparar(r)
    informe = acciones.trasladar(archivos, str(destino), _traslado(), True, [str(tmp_path)])
    assert (destino / "uno.txt").read_bytes() == b"ya estaba"
    assert (tmp_path / "b" / "uno.txt").exists()
    assert informe.saltados == [(r.grupos[0][1].ruta, "ya existe en el destino")]
    assert informe.hechos == [r.grupos[1][1]]


def test_choque_sin_saltar_detiene(tmp_path):
    r = _resultado(tmp_path)
    destino = _destino(tmp_path)
    (destino / "uno.txt").write_bytes(b"ya estaba")
    archivos, _ = acciones.preparar(r)
    informe = acciones.trasladar(archivos, str(destino), _traslado(saltar=False), False)
    assert informe.detenido == "ya existe en el destino" and not informe.hechos
    assert not (destino / "dos.txt").exists()


def test_sobrescribe_si_se_pide(tmp_path):
    r = _resultado(tmp_path)
    destino = _destino(tmp_path)
    (destino / "uno.txt").write_bytes(b"ya estaba")
    archivos, _ = acciones.preparar(r)
    informe = acciones.trasladar(archivos, str(destino), _traslado(sobrescribir=True), True)
    assert len(informe.hechos) == 2
    assert (destino / "uno.txt").read_bytes() == b"uno" * 50


def test_nombres_repetidos_entre_marcados_son_problema(tmp_path):
    """Dos marcados de grupos distintos con el mismo nombre: el segundo no pisa al primero."""
    r = Resultado(grupos=[[_archivo(tmp_path / "a" / "f.txt", b"1" * 10),
                           _archivo(tmp_path / "b" / "f.txt", b"1" * 10, marcado=True)],
                          [_archivo(tmp_path / "c" / "f.txt", b"2" * 20),
                           _archivo(tmp_path / "d" / "f.txt", b"2" * 20, marcado=True)]])
    destino = _destino(tmp_path)
    archivos, _ = acciones.preparar(r)
    informe = acciones.trasladar(archivos, str(destino), _traslado(sobrescribir=True), False)
    assert (destino / "f.txt").read_bytes() == b"1" * 10
    assert informe.saltados == [(r.grupos[1][1].ruta, "nombre repetido entre los marcados")]


def test_destino_inexistente_detiene_sin_tocar_nada(tmp_path):
    r = _resultado(tmp_path)
    archivos, _ = acciones.preparar(r)
    informe = acciones.trasladar(archivos, str(tmp_path / "no_esta"), _traslado(), True)
    assert informe.detenido == "la carpeta de destino no existe" and not informe.hechos
    assert (tmp_path / "b" / "uno.txt").exists()


def _foto(carpeta):
    return sorted((str(p), p.read_bytes()) for p in carpeta.rglob("*") if p.is_file())


def test_comprobar_no_modifica_nada(tmp_path):
    r = _resultado(tmp_path)
    _destino(tmp_path)
    antes = _foto(tmp_path)
    lineas = []
    n = acciones.comprobar(r, str(tmp_path / "destino"), _traslado(), [str(tmp_path)],
                           lineas.append)
    assert n == 0 and lineas == ["Sin problemas"]
    assert _foto(tmp_path) == antes


def test_comprobar_informa_los_choques(tmp_path):
    r = _resultado(tmp_path)
    destino = _destino(tmp_path)
    (destino / "uno.txt").write_bytes(b"ya estaba")
    os.remove(r.grupos[1][1].ruta)
    for a in r.grupos[0]:
        a.marcado = True        # grupo entero: "Proteccion" conserva a/uno.txt
    lineas = []
    n = acciones.comprobar(r, str(destino), _traslado(), [str(tmp_path)], lineas.append)
    assert n == 2
    assert lineas == [
        "Se conservará al mover por Protección: %s" % r.grupos[0][0].ruta,
        "Problema: %s (ya existe en el destino: %s)" % (r.grupos[0][1].ruta,
                                                       destino / "uno.txt"),
        "Problema: %s (ya no existe)" % r.grupos[1][1].ruta,
        "2 problema(s)"]


def test_comprobar_sin_destino_y_sin_espacio(tmp_path, monkeypatch):
    r = _resultado(tmp_path)
    assert acciones.comprobar(r, "", _traslado()) == 1
    destino = _destino(tmp_path)
    monkeypatch.setattr(acciones.shutil, "disk_usage", lambda ruta: SimpleNamespace(free=10))
    lineas = []
    assert acciones.comprobar(r, str(destino), _traslado(), (), lineas.append) == 1
    assert lineas[0].startswith("Problema: espacio insuficiente en la unidad de destino")


def test_protegido_no_se_mueve_ni_se_copia(tmp_path):
    r = _resultado(tmp_path)
    r.grupos[0][1].protegido = True         # marcado a mano por error
    destino = _destino(tmp_path)
    lineas = []
    acciones.comprobar(r, str(destino), _traslado(), (), lineas.append)
    assert lineas[0] == "Protegido, se saltará: %s" % r.grupos[0][1].ruta
    for mover in (False, True):
        archivos, _ = acciones.preparar(r, proteccion=False)
        acciones.trasladar(archivos, str(destino), _traslado(sobrescribir=True), mover)
    assert os.listdir(destino) == ["dos.txt"]
    assert (tmp_path / "b" / "uno.txt").exists()


def test_estructura_desde_la_ruta_de_busqueda(tmp_path):
    fotos = tmp_path / "Fotos"
    r = Resultado(grupos=[[_archivo(tmp_path / "otra" / "a.jpg"),
                           _archivo(fotos / "2020" / "a.jpg", marcado=True)],
                          [_archivo(tmp_path / "otra" / "b.jpg", b"b" * 9),
                           _archivo(fotos / "b.jpg", b"b" * 9, marcado=True)]])
    destino = _destino(tmp_path)
    archivos, _ = acciones.preparar(r)
    opciones = _traslado(subcarpetas=acciones.ESTRUCTURA)
    acciones.trasladar(archivos, str(destino), opciones, False, [str(tmp_path), str(fotos)])
    assert (destino / "2020" / "a.jpg").exists() and (destino / "b.jpg").exists()
    fuera = r.grupos[0][0]                  # fuera de toda ruta de busqueda: va plano
    assert acciones.destino_de(fuera, "D:\\x", acciones.ESTRUCTURA, [str(fotos)]) == "D:\\x\\a.jpg"


def test_mover_elimina_carpetas_que_quedaron_vacias(tmp_path):
    r = Resultado(grupos=[[_archivo(tmp_path / "a" / "f.txt"),
                           _archivo(tmp_path / "b" / "c" / "f.txt", marcado=True)]])
    destino = _destino(tmp_path)
    informe = acciones.trasladar(acciones.preparar(r)[0], str(destino), _traslado(), True,
                                 [str(tmp_path)])
    assert informe.carpetas == [str(tmp_path / "b" / "c"), str(tmp_path / "b")]
    assert not (tmp_path / "b").exists() and tmp_path.exists()


def test_copiar_no_elimina_carpetas(tmp_path):
    r = _resultado(tmp_path)
    destino = _destino(tmp_path)
    acciones.trasladar(acciones.preparar(r, False)[0], str(destino), _traslado(), False,
                       [str(tmp_path)])
    assert (tmp_path / "b").is_dir()


def test_cancelar_detiene_el_traslado(tmp_path):
    r = _resultado(tmp_path)
    archivos, _ = acciones.preparar(r)
    control = Control()

    def copiar_y_cancelar(origen, destino, mover, shell):
        acciones.trasladar_en_windows(origen, destino, mover, False)
        control.cancelar()

    informe = acciones.trasladar(archivos, str(_destino(tmp_path)), _traslado(), False,
                                 control=control, operar=copiar_y_cancelar)
    assert informe.cancelado and len(informe.hechos) == 1


def test_shell_mueve_y_copia(tmp_path):
    """El shell de Windows, sobre la carpeta temporal: crea la subcarpeta y no pregunta."""
    origen = tmp_path / "f.txt"
    origen.write_bytes(b"datos")
    copia = tmp_path / "d" / "sub" / "f.txt"
    acciones.trasladar_en_windows(str(origen), str(copia), mover=False, shell=True)
    assert origen.exists() and copia.read_bytes() == b"datos"
    movido = tmp_path / "e" / "f.txt"
    acciones.trasladar_en_windows(str(origen), str(movido), mover=True, shell=True)
    assert not origen.exists() and movido.read_bytes() == b"datos"


# ---- renombrar (REQ-016) ----

def _nombres(carpeta):
    return sorted(os.listdir(carpeta))


def test_renombrado_por_defecto_de_10c():
    assert acciones.renombrado_de_ajustes(None) == {"prefijo": "", "sufijo": "_DUPLICATE"}
    assert acciones.renombrado_de_ajustes({"prefijo": "x_", "sufijo": 3}) == {
        "prefijo": "x_", "sufijo": "_DUPLICATE"}


def test_prefijo_y_sufijo(tmp_path):
    r = _resultado(tmp_path)
    archivos, _ = acciones.preparar(r)
    lineas = []
    informe = acciones.renombrar(archivos, "old_", "_DUP", True, lineas.append)
    assert _nombres(tmp_path / "b") == ["old_dos_DUP.txt", "old_uno_DUP.txt"]
    assert _nombres(tmp_path / "a") == ["dos.txt", "uno.txt"]
    assert [n for _, n in informe.renombrados] == [
        str(tmp_path / "b" / "old_uno_DUP.txt"), str(tmp_path / "b" / "old_dos_DUP.txt")]
    assert r.grupos[0][1].ruta == str(tmp_path / "b" / "uno.txt")     # lo cambia la interfaz
    assert lineas[-1] == "2 archivo(s) renombrado(s)"


def test_sufijo_antes_de_la_extension(tmp_path):
    a = _archivo(tmp_path / "foto.png", marcado=True)
    assert acciones.nombre_nuevo(a, "", "_DUPLICATE") == "foto_DUPLICATE.png"
    assert acciones.nombre_nuevo(_archivo(tmp_path / "sin"), "", "_D") == "sin_D"
    assert acciones.nombre_nuevo(_archivo(tmp_path / "a.tar.gz"), "", "_D") == "a.tar_D.gz"


def test_comodines_de_grupo_y_hash(tmp_path):
    r = _resultado(tmp_path)
    r.grupos[1][1].hash = "abc123"
    archivos, _ = acciones.preparar(r)
    acciones.renombrar(archivos, "g/g_", "_/h", True)
    assert _nombres(tmp_path / "b") == ["g1_uno_.txt", "g2_dos_abc123.txt"]


def test_hash_vacio_si_el_metodo_no_lo_da(tmp_path):
    r = _resultado(tmp_path)            # sin hash, como Byte-to-Byte
    archivos, _ = acciones.preparar(r)
    lineas = []
    acciones.renombrar(archivos[:1], "", "_/h", True, lineas.append)
    assert (tmp_path / "b" / "uno_.txt").exists()
    assert lineas[0].startswith("Sin hash para /h")


def test_nombre_existente_es_problema(tmp_path):
    r = _resultado(tmp_path)
    (tmp_path / "b" / "uno_D.txt").write_bytes(b"otro")
    archivos, _ = acciones.preparar(r)
    informe = acciones.renombrar(archivos, "", "_D", True)
    assert informe.saltados == [(str(tmp_path / "b" / "uno.txt"),
                                 "ya existe un archivo con ese nombre")]
    assert (tmp_path / "b" / "uno_D.txt").read_bytes() == b"otro"     # nunca se sobrescribe
    assert _nombres(tmp_path / "b") == ["dos_D.txt", "uno.txt", "uno_D.txt"]
    informe = acciones.renombrar(archivos[:1], "", "_D", False)        # sin saltar, se detiene
    assert informe.detenido == "ya existe un archivo con ese nombre" and not informe.renombrados


def test_protegido_no_se_renombra(tmp_path):
    r = _resultado(tmp_path)
    r.grupos[0][1].protegido = True
    for a in r.grupos[1]:
        a.marcado = True
    archivos, conservados = acciones.preparar(r)
    lineas = []
    acciones.renombrar(archivos, "", "_D", True, lineas.append, conservados=conservados)
    assert _nombres(tmp_path / "b") == ["dos_D.txt", "uno.txt"]
    assert _nombres(tmp_path / "a") == ["dos.txt", "uno.txt"]          # Proteccion: el primero
    assert lineas[0] == "Conservado por Protección: %s" % r.grupos[1][0].ruta


def test_renombrar_se_cancela_entre_archivos(tmp_path):
    r = _resultado(tmp_path)
    archivos, _ = acciones.preparar(r)
    control = Control()
    control.cancelar()
    informe = acciones.renombrar(archivos, "", "_D", True, control=control)
    assert informe.cancelado and not informe.renombrados
    assert _nombres(tmp_path / "b") == ["dos.txt", "uno.txt"]


def test_renombrar_uno_nombre_invalido_no_cambia_nada(tmp_path):
    a = _archivo(tmp_path / "foto.png", protegido=True)
    _archivo(tmp_path / "otra.png")
    for nombre, motivo in (("", "nombre vacío"), ("  ", "nombre vacío"),
                           ("a?b.png", "el nombre tiene caracteres no válidos"),
                           ("sub\\x.png", "el nombre tiene caracteres no válidos"),
                           ("otra.png", "ya existe un archivo con ese nombre"),
                           ("OTRA.png", "ya existe un archivo con ese nombre")):
        try:
            acciones.renombrar_uno(a, nombre)
            assert False, nombre
        except OSError as e:
            assert e.args[0] == motivo
    assert _nombres(tmp_path) == ["foto.png", "otra.png"]
    # un protegido si se renombra desde aqui; y se puede cambiar solo mayusculas
    assert acciones.renombrar_uno(a, "nueva.png") == str(tmp_path / "nueva.png")
    a.ruta = str(tmp_path / "nueva.png")
    assert acciones.renombrar_uno(a, "Nueva.png") == str(tmp_path / "Nueva.png")
    assert _nombres(tmp_path) == ["Nueva.png", "otra.png"]


# ---- vincular (REQ-017) ----

def _borrar_directo(ruta, papelera, shell):
    os.remove(ruta)


def _vincular(r, tipo=acciones.DURO, **kw):
    archivos, conservados = acciones.preparar(r)
    return acciones.vincular(r, archivos, tipo, _opciones(), conservados=conservados,
                             borrar=kw.pop("borrar", _borrar_directo), **kw)


def test_enlace_duro_sustituye_y_conserva_el_contenido(tmp_path):
    r = _resultado(tmp_path)
    pedidos = []

    def doble(ruta, papelera, shell):
        pedidos.append((os.path.basename(ruta), papelera, shell))
        os.remove(ruta)

    archivos, _ = acciones.preparar(r)
    informe = acciones.vincular(r, archivos, acciones.DURO, acciones.opciones_de_ajustes(None),
                                borrar=doble)
    assert len(informe.hechos) == 2 and not informe.saltados
    assert pedidos == [("uno.txt.vinculando", True, True), ("dos.txt.vinculando", True, True)]
    for nombre in ("uno", "dos"):
        copia, original = tmp_path / "b" / (nombre + ".txt"), tmp_path / "a" / (nombre + ".txt")
        assert copia.read_bytes() == original.read_bytes()
        assert os.path.samefile(copia, original)
    assert _nombres(tmp_path / "b") == ["dos.txt", "uno.txt"]


def test_vincula_al_primero_no_marcado(tmp_path):
    contenido = b"z" * 100
    grupo = [_archivo(tmp_path / "x" / "f.txt", contenido, marcado=True),
             _archivo(tmp_path / "y" / "f.txt", contenido),
             _archivo(tmp_path / "z" / "f.txt", contenido)]
    r = Resultado(grupos=[grupo])
    lineas = []
    informe = _vincular(r, registro=lineas.append)
    assert informe.hechos == [grupo[0]]
    assert os.path.samefile(tmp_path / "x" / "f.txt", tmp_path / "y" / "f.txt")
    assert not os.path.samefile(tmp_path / "x" / "f.txt", tmp_path / "z" / "f.txt")
    assert lineas[-1] == "1 archivo(s) sustituido(s) por enlaces"


def test_grupo_sin_destino_adecuado_se_salta(tmp_path):
    r = _resultado(tmp_path)
    os.remove(r.grupos[0][0].ruta)              # el que se conserva ya no esta
    informe = _vincular(r)
    assert [os.path.basename(a.ruta) for a in informe.hechos] == ["dos.txt"]
    assert informe.saltados == [(r.grupos[0][1].ruta, "sin archivo adecuado al que vincular")]
    assert (tmp_path / "b" / "uno.txt").exists() and not informe.detenido


def test_otro_volumen_no_admite_enlace_duro(tmp_path, monkeypatch):
    r = _resultado(tmp_path)
    monkeypatch.setattr(acciones, "_mismo_volumen", lambda a, b: False)
    assert acciones.destino_de_vinculo(r.grupos[0][1], [r.grupos[0][0]], acciones.DURO) is None
    assert acciones.destino_de_vinculo(r.grupos[0][1], [r.grupos[0][0]],
                                       acciones.SIMBOLICO) == r.grupos[0][0].ruta
    informe = _vincular(r)
    assert not informe.hechos and len(informe.saltados) == 2


def test_si_falla_el_vinculo_el_original_vuelve(tmp_path):
    r = _resultado(tmp_path)

    def falla(tipo, destino, vinculo):
        raise OSError("sin permiso")

    informe = _vincular(r, crear=falla)
    assert not informe.hechos
    assert [m for _, m in informe.saltados] == ["sin permiso", "sin permiso"]
    assert _nombres(tmp_path / "b") == ["dos.txt", "uno.txt"]
    archivos, _ = acciones.preparar(r)
    informe = acciones.vincular(r, archivos, acciones.DURO, _opciones(saltar=False),
                                crear=falla, borrar=_borrar_directo)
    assert informe.detenido == "sin permiso" and not informe.saltados
    assert _nombres(tmp_path / "b") == ["dos.txt", "uno.txt"]


def test_acceso_directo_conserva_la_extension_en_el_nombre(tmp_path):
    a = _archivo(tmp_path / "a" / "foto.png", marcado=False)
    b = _archivo(tmp_path / "b" / "foto.png", marcado=True)
    r = Resultado(grupos=[[a, b]])
    assert acciones.nombre_de_vinculo(b.ruta, acciones.ATAJO) == b.ruta + ".lnk"
    informe = _vincular(r, acciones.ATAJO)
    assert informe.hechos == [b]
    assert _nombres(tmp_path / "b") == ["foto.png.lnk"]
    assert (tmp_path / "a" / "foto.png").exists()


def test_sin_permiso_de_enlace_simbolico_no_toca_nada(tmp_path):
    r = _resultado(tmp_path)
    lineas = []
    informe = _vincular(r, acciones.SIMBOLICO, probar=lambda: False, registro=lineas.append)
    assert informe.detenido == acciones.SIN_SIMBOLICOS and not informe.hechos
    assert lineas == ["Error: %s" % acciones.SIN_SIMBOLICOS]
    assert _nombres(tmp_path / "b") == ["dos.txt", "uno.txt"]


def test_enlace_simbolico_apunta_al_conservado(tmp_path):
    if not acciones.simbolicos_permitidos():
        import pytest
        pytest.skip("este Windows no deja crear enlaces simbólicos")
    r = _resultado(tmp_path)
    informe = _vincular(r, acciones.SIMBOLICO)
    assert len(informe.hechos) == 2
    assert os.path.islink(tmp_path / "b" / "uno.txt")
    assert os.readlink(tmp_path / "b" / "uno.txt").endswith(os.path.join("a", "uno.txt"))


def test_vinculados_salen_del_resultado(tmp_path):
    """El nucleo no toca el resultado: devuelve lo hecho para que la lista lo quite."""
    r = _resultado(tmp_path)
    archivos, _ = acciones.preparar(r)
    informe = _vincular(r)
    assert informe.hechos == archivos
    assert sum(len(g) for g in r.grupos) == 4


def test_vincular_protegido_y_cancelar(tmp_path):
    r = _resultado(tmp_path)
    r.grupos[0][1].protegido = True
    control = Control()
    informe = _vincular(r)
    assert [os.path.basename(a.ruta) for a in informe.hechos] == ["dos.txt"]
    r = _resultado(tmp_path / "otra")
    control.cancelar()
    informe = _vincular(r, control=control)
    assert informe.cancelado and not informe.hechos