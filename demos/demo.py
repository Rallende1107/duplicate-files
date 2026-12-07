"""Demos reales: abren la aplicacion en un estado concreto para mirarla.

    python demos/demo.py N [--foto] [--cerrar]

--foto    guarda demos/capturas/N-nombre.png (solo la ventana propia)
--cerrar  cierra sola al terminar (humo: codigo 0 si no hubo errores)
"""

import argparse
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from PySide6.QtCore import QTimer                      # noqa: E402
from PySide6.QtWidgets import QApplication              # noqa: E402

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


# N -> (nombre, funcion que prepara la ventana)
DEMOS = {
    10: ("ventana-vacia", lambda ventana: None),
    11: ("galeria-de-componentes", galeria),
    12: ("banda-sin-resultados", lambda ventana: None),
    13: ("banda-con-resultados", lambda ventana: ventana.fijar_recuentos(576, 11)),
    14: ("criterios", criterios),
    15: ("ubicacion", ubicacion),
}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("n", type=int, choices=sorted(DEMOS))
    ap.add_argument("--foto", action="store_true")
    ap.add_argument("--cerrar", action="store_true")
    a = ap.parse_args()
    nombre, preparar = DEMOS[a.n]

    app = QApplication(sys.argv)
    tema.aplicar(app)
    temporal = tempfile.TemporaryDirectory()     # los ajustes de la demo no tocan los reales
    ventana = Ventana(temporal.name)
    ventana.showMaximized()

    def listo():
        preparar(ventana)
        app.processEvents()             # que lo recien armado se acomode antes de la foto
        if a.foto:
            destino = RAIZ / "demos" / "capturas"
            destino.mkdir(exist_ok=True)
            archivo = destino / ("%d-%s.png" % (a.n, nombre))
            if not ventana.grab().save(str(archivo)):
                sys.exit("No se pudo guardar " + str(archivo))
            print("captura:", archivo)
        if a.cerrar:
            app.quit()

    QTimer.singleShot(500, listo)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
