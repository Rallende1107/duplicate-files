"""Demos reales: abren la aplicacion en un estado concreto para mirarla.

    python demos/demo.py N [--foto] [--cerrar] [--lento]

--foto    guarda demos/capturas/N-nombre.png (solo la ventana propia; si hay un menu
          abierto, se pega encima en su sitio)
--cerrar  cierra sola al terminar (humo: codigo 0 si no hubo errores)
--lento   solo la 16: no analiza sola y cada hash tarda, para probar pausa y cancelar
"""

import argparse
import sys
import tempfile
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from PySide6.QtCore import QTimer                      # noqa: E402
from PySide6.QtGui import QPainter                      # noqa: E402
from PySide6.QtWidgets import QApplication, QMenu       # noqa: E402

from core import hashes                                 # noqa: E402
from gui import tema                                    # noqa: E402
from gui.ventana import Ventana                         # noqa: E402

from galeria import galeria                             # noqa: E402

def criterios(ventana):
    ventana.pestanas["criterios"].click()
    ventana.criterios.avanzada.setChecked(True)


def ubicacion(ventana):
    """Cuatro carpetas temporales: normal, excluida, protegida y una que ya no existe."""
    ventana._temporal = tempfile.TemporaryDirectory()      # vive lo que la ventana
    pagina = ventana.ubicacion
    creadas = {}
    for nombre in ("normal", "excluida", "protegida", "borrada"):
        carpeta = Path(ventana._temporal.name) / nombre
        carpeta.mkdir()
        creadas[nombre] = pagina.anadir(carpeta)
    (Path(ventana._temporal.name) / "borrada").rmdir()
    pagina.conmutar(creadas["excluida"], "incluida")
    pagina.conmutar(creadas["protegida"], "protegida")
    ventana.pestanas["ubicacion"].click()


def buscando(ventana, lento=False):
    """Dos carpetas gemelas con varios tipos de archivo, mas archivos sin duplicado."""
    ventana._temporal = tempfile.TemporaryDirectory()
    raiz = Path(ventana._temporal.name)
    tipos = (".png", ".rpy", ".txt", ".ogg", ".json", ".ttf")
    for carpeta in ("gui", "gui - copia"):
        for sub in ("", "overlay", "phone/overlay"):
            destino = raiz / "game" / carpeta / sub
            destino.mkdir(parents=True)
            for i, tipo in enumerate(tipos):
                (destino / ("archivo%d%s" % (i, tipo))).write_bytes(
                    (sub + tipo).encode() * 400 * (i + 1))
    for i in range(5):
        (raiz / "game" / ("suelto%d.dat" % i)).write_bytes(bytes([i]) * 3000 * (i + 1))
    ventana.ubicacion.anadir(raiz / "game")
    ventana.pestanas["analizar"].click()
    pagina = ventana.buscando
    if lento:
        real = hashes.hash_de_archivo

        def despacio(*args):
            time.sleep(0.4)
            return real(*args)
        hashes.hash_de_archivo = despacio
        return
    pagina.analizar()
    while pagina.estado:
        QApplication.processEvents()

def _gemelas(ventana):
    """Como SPEC 12: dos carpetas gemelas de 14 archivos, una de ellas protegida."""
    ventana._temporal = tempfile.TemporaryDirectory()
    raiz = Path(ventana._temporal.name) / "game"
    nombres = ("backgroundhovermouse_idle", "gallery_ground_rectangles", "keyboard",
               "keyboard2", "main_menu_title", "mousehovermainmenu_idle", "yesno_are_you_sure",
               "yesno_delete_save", "yesno_loading", "yesno_main_menu", "yesno_overwrite_save",
               "yesno_quit")
    for carpeta in ("gui", "gui - copia"):
        for i, nombre in enumerate(nombres):
            (raiz / carpeta).mkdir(parents=True, exist_ok=True)
            (raiz / carpeta / (nombre + ".png")).write_bytes(bytes([i]) * 9000 * (i + 3))
        for i, sub in enumerate(("overlay", "phone/overlay")):
            (raiz / carpeta / sub).mkdir(parents=True)
            (raiz / carpeta / sub / "main_menu.png").write_bytes(bytes([50 + i]) * 39000)
    ventana.ubicacion.anadir(raiz)
    ventana.ubicacion.conmutar(ventana.ubicacion.anadir(raiz / "gui"), "protegida")
    ventana.buscando.analizar()
    while ventana.buscando.estado:
        QApplication.processEvents()
    return ventana.duplicados


def duplicados(ventana):
    """La otra carpeta, marcada a mano."""
    pagina = _gemelas(ventana)
    for fila in range(pagina.modelo.rowCount()):
        if not pagina.modelo.archivo(fila).protegido:
            pagina.modelo.conmutar(fila)
    pagina.lista.selectRow(1)
    ventana.pestanas["archivos"].click()


def asistente(ventana):
    """Como 13d: panel abierto y "Seleccionar por grupo" pulsado."""
    pagina = _gemelas(ventana)
    pagina.panel.seleccionar.click()
    pagina.lista.selectRow(1)
    ventana.pestanas["archivos"].click()


def menu_de_fila(ventana):
    """Como 08d: el menu abierto sobre una fila de la carpeta sin proteger."""
    pagina = _gemelas(ventana)
    ventana.pestanas["archivos"].click()
    QApplication.processEvents()                # la lista ya tiene su sitio
    fila = next(f for f in range(pagina.modelo.rowCount())
                if not pagina.modelo.archivo(f).protegido)
    celda = pagina.lista.visualRect(pagina.modelo.index(fila, 1))
    pagina.menu_de(fila).popup(pagina.lista.viewport().mapToGlobal(celda.center()))


def filtros(ventana):
    """Como 19a: marcados por el Asistente, "Marcado" + "Imágenes" y el menu Filtros abierto."""
    pagina = _gemelas(ventana)
    pagina.panel.seleccionar.click()
    pagina.poner_filtro("marcas", "marcado")
    pagina.poner_filtro("predefinido", "Imágenes")
    ventana.pestanas["archivos"].click()
    QApplication.processEvents()
    boton = pagina.filtros
    boton.menu().popup(boton.mapToGlobal(boton.rect().bottomLeft()))


def _muestra_f3(ventana):
    """Como la muestra de SPEC 12.16: imagenes, textos y un audio en dos carpetas."""
    from PySide6.QtGui import QColor, QImage, QPainter as Pintor
    ventana._temporal = tempfile.TemporaryDirectory()
    raiz = Path(ventana._temporal.name) / "muestra"
    rojo = QImage(320, 200, QImage.Format.Format_RGB32)
    rojo.fill(QColor("white"))
    p = Pintor(rojo)
    p.fillRect(0, 0, 320, 90, QColor("red"))
    p.fillRect(0, 110, 320, 90, QColor("red"))
    p.end()
    azul = QImage(320, 200, QImage.Format.Format_RGB32)
    azul.fill(QColor("steelblue"))
    for carpeta in ("a", "b", "b/nivel2"):
        (raiz / carpeta).mkdir(parents=True)
        (raiz / carpeta / "notas.txt").write_text("notas de la muestra\n" * 20)
        rojo.save(str(raiz / carpeta / "rojo.png"))
    for carpeta in ("a", "b"):
        azul.save(str(raiz / carpeta / "azul.jpg"))
        (raiz / carpeta / "informe.txt").write_text("informe\n" * 80)
        (raiz / carpeta / "tono.wav").write_bytes(b"RIFF" + bytes(16000))
    ventana.ubicacion.anadir(raiz)
    ventana.buscando.analizar()
    while ventana.buscando.estado:
        QApplication.processEvents()
    ventana.pestanas["archivos"].click()
    QApplication.processEvents()
    return ventana.duplicados


def busqueda(ventana):
    """Como 20b: "notas" buscado hasta el final, con el aviso en rojo."""
    pagina = _muestra_f3(ventana)
    pagina.laterales[3].click()
    pagina.busqueda.campo.setEditText("notas")
    pagina.busqueda.buscar.click()
    for _ in range(3):
        pagina.busqueda.siguiente.click()


def previsualizar_(ventana):
    """Como 17g y 20o: Previsualizar sobre rojo.png, con etiquetas."""
    pagina = _muestra_f3(ventana)
    fila = next(f for f in range(pagina.modelo.rowCount())
                if pagina.modelo.archivo(f).ruta.endswith("rojo.png"))
    pagina.lista.selectRow(fila)
    pagina.laterales[1].click()
    pagina.previa.casillas["etiquetas"].setChecked(True)


def reproductor(ventana):
    """Como 17k: la franja bajo la lista con un audio seleccionado."""
    pagina = _muestra_f3(ventana)
    fila = next(f for f in range(pagina.modelo.rowCount())
                if pagina.modelo.archivo(f).ruta.endswith(".wav"))
    pagina.lista.selectRow(fila)
    pagina.laterales[2].click()


def vista_previa(ventana):
    """Como 17a: la lista con la columna "Vista previa"."""
    pagina = _muestra_f3(ventana)
    pagina.modos[1].click()


def miniaturas(ventana):
    """Como 17b y 20n: el mosaico por grupos, con una ficha marcada y otra seleccionada."""
    pagina = _muestra_f3(ventana)
    pagina.modos[2].click()
    fichas = pagina.mosaico.fichas
    marcada = next(f for f in fichas if f.archivo.ruta.endswith("rojo.png"))
    marcada.casilla.click()
    pagina.seleccionar_archivo(fichas[1].archivo)


def patron_y_ubicacion(ventana):
    """Como 15a: "por grupo" plegada y las otras dos secciones desplegadas, con la carpeta
    de la fila seleccionada copiada al campo."""
    pagina = _muestra_f3(ventana)
    panel = pagina.panel
    for seccion in (panel.por_grupo, panel.por_texto, panel.por_ubicacion):
        seccion.click()
    pagina.seleccionar_fila(1)
    panel.carpeta_de_fila.click()


def eliminar_archivo(ventana):
    """Como 13f: la copia sin proteger marcada y la pagina Eliminar archivo; no se elimina."""
    pagina = _gemelas(ventana)
    for fila in range(pagina.modelo.rowCount()):
        if not pagina.modelo.archivo(fila).protegido:
            pagina.modelo.conmutar(fila)
    ventana.pestanas["eliminar"].click()


def mover_copiar(ventana):
    """Como 10b, con la copia sin proteger marcada, una carpeta de destino temporal y
    "Comprobar primero" pulsado; no se mueve ni se copia nada."""
    eliminar_archivo(ventana)
    pagina = ventana.eliminar
    pagina.subpestanas[1].click()
    destino = Path(ventana._temporal.name) / "destino"
    destino.mkdir()
    pagina.destino.setText(str(destino))
    pagina.comprobar.click()


def renombrar(ventana):
    """Como 10c, con la copia sin proteger marcada; no se renombra nada (el boton y F2 en la
    lista trabajan sobre la carpeta temporal de la demo)."""
    eliminar_archivo(ventana)
    ventana.eliminar.subpestanas[2].click()


def vincular(ventana):
    """Como 10d, con la copia sin proteger marcada; no se vincula nada (los botones trabajan
    sobre la carpeta temporal de la demo)."""
    eliminar_archivo(ventana)
    ventana.eliminar.subpestanas[3].click()


def exportar(ventana):
    """Como 10e, con la copia sin proteger marcada; no se exporta nada."""
    eliminar_archivo(ventana)
    ventana.eliminar.subpestanas[4].click()


def carpetas_duplicadas(ventana):
    """Como 09: dos juegos con las mismas subcarpetas de gui y un tercero con overlay
    repetido; el grupo de scrollbar lleva dos carpetas en cursiva (dentro de phone)."""
    ventana._temporal = tempfile.TemporaryDirectory()
    raiz = Path(ventana._temporal.name) / "juegos"

    def escribir(relativa, contenido):
        ruta = raiz / relativa
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_bytes(contenido)

    for juego in ("The Beach House", "Unbound Resort"):
        escribir("%s/game/gui/%s.txt" % (juego, juego), juego.encode() * 50)
        escribir("%s/game/gui/phone/textbox.png" % juego, b"t" * 150000)
        escribir("%s/game/gui/phone/scrollbar/bar.png" % juego, b"s" * 5000)
        escribir("%s/game/gui/scrollbar/bar.png" % juego, b"s" * 5000)
        escribir("%s/game/gui/overlay/menu.png" % juego, b"o" * 115000)
        escribir("%s/game/gui/button/idle.png" % juego, b"b" * 11200)
    for sub in ("overlay", "phone/overlay"):
        escribir("The Nighrest/game/gui/%s/menu.png" % sub, b"n" * 125000)
    ventana.ubicacion.anadir(raiz)
    ventana.buscando.analizar()
    while ventana.buscando.estado:
        QApplication.processEvents()
    ventana.pestanas["carpetas"].click()


# N -> (nombre, funcion que prepara la ventana)
DEMOS = {
    10: ("ventana-vacia", lambda ventana: None),
    11: ("galeria-de-componentes", galeria),
    12: ("banda-sin-resultados", lambda ventana: None),
    13: ("banda-con-resultados", lambda ventana: ventana.fijar_recuentos(576, 11)),
    14: ("criterios", criterios),
    15: ("ubicacion", ubicacion),
    16: ("buscando", buscando),
    17: ("archivos-duplicados", duplicados),
    18: ("asistente-de-seleccion", asistente),
    19: ("menu-de-fila", menu_de_fila),
    20: ("filtros", filtros),
    21: ("busqueda", busqueda),
    22: ("previsualizar", previsualizar_),
    23: ("reproductor", reproductor),
    24: ("lista-con-vista-previa", vista_previa),
    25: ("miniaturas", miniaturas),
    26: ("asistente-patron-y-ubicacion", patron_y_ubicacion),
    27: ("eliminar-archivo", eliminar_archivo),
    28: ("mover-copiar-archivos", mover_copiar),
    29: ("renombrar-archivos", renombrar),
    30: ("vincular-archivos", vincular),
    31: ("exportar", exportar),
    32: ("carpetas-duplicadas", carpetas_duplicadas),
}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("n", type=int, choices=sorted(DEMOS))
    ap.add_argument("--foto", action="store_true")
    ap.add_argument("--cerrar", action="store_true")
    ap.add_argument("--lento", action="store_true")
    a = ap.parse_args()
    nombre, preparar = DEMOS[a.n]

    app = QApplication(sys.argv)
    tema.aplicar(app)
    temporal = tempfile.TemporaryDirectory()     # los ajustes de la demo no tocan los reales
    ventana = Ventana(temporal.name)
    ventana.showMaximized()

    def listo():
        if a.lento and a.n == 16:
            buscando(ventana, lento=True)
        else:
            preparar(ventana)
        app.processEvents()             # que lo recien armado se acomode antes de la foto
        if a.foto:
            destino = RAIZ / "demos" / "capturas"
            destino.mkdir(exist_ok=True)
            archivo = destino / ("%d-%s.png" % (a.n, nombre))
            foto = ventana.grab()
            for menu in app.topLevelWidgets():         # menus y ventanas propias (Previsualizar)
                if menu is not ventana and menu.isVisible() and (
                        isinstance(menu, QMenu) or menu.parent() is not None):
                    pintor = QPainter(foto)
                    pintor.drawPixmap(ventana.mapFromGlobal(menu.geometry().topLeft()),
                                      menu.grab())
                    pintor.end()
            if not foto.save(str(archivo)):
                sys.exit("No se pudo guardar " + str(archivo))
            print("captura:", archivo)
        if a.cerrar:
            app.quit()

    QTimer.singleShot(500, listo)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
