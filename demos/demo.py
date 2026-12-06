"""Demos reales: abre la app de verdad en una pantalla concreta, con
resultados ya cargados, para mirarla y compararla con Duplicate Cleaner Pro.

    demos\\ver.bat 0                    panel acoplado (asistente / vista previa)
    demos\\ver.bat 1                    vista previa lateral: "Imagen" y "Comparar grupo"
    demos\\ver.bat 3                    asistente: reglas de "Seleccionar por grupo"
    demos\\ver.bat 1 --carpeta "G:\\x"   lo mismo con una carpeta tuya
    demos\\ver.bat 1 --foto             guarda capturas en demos\\capturas

Sin --carpeta se analiza un set de muestra generado en demos\\muestras.
La demo guarda su estado (ancho del panel, reglas) en demos\\_estado para no
tocar el de la app real.
"""
import argparse
import os
import random
import shutil
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
PROYECTO = os.path.dirname(AQUI)
MUESTRAS = os.path.join(AQUI, "muestras")
CAPTURAS = os.path.join(AQUI, "capturas")

DEMOS = {
    0: ("panel", "Panel acoplado: arrastra el divisor, cierralo con la X o con "
                 "los iconos de la tira izquierda, pliega las secciones."),
    1: ("vista-previa", "Vista previa lateral: prueba los botones 'Imagen' y "
                        "'Comparar grupo', agranda el panel, cambia de archivo."),
    3: ("reglas", "Asistente: activa reglas, cambia su orden con las flechas y "
                  "pulsa 'Seleccionar por grupo' para ver que queda marcado."),
}


def generar_muestras():
    """Imagenes sinteticas con duplicados exactos, recomprimidos, reducidos y
    variantes sutiles, en carpetas con nombres largos."""
    if os.path.isdir(MUESTRAS):
        return
    from PIL import Image, ImageDraw, ImageFilter
    a = os.path.join(MUESTRAS, "Juego de ejemplo [Estudio] v0.4.5", "imagenes", "escenas")
    b = os.path.join(MUESTRAS, "Juego de ejemplo [Estudio] v0.5.0", "imagenes", "escenas")
    c = os.path.join(MUESTRAS, "Respaldo antiguo", "copias sueltas")
    for d in (a, b, c):
        os.makedirs(d)
    dia = 86400
    ahora = time.time()

    def fechar(ruta, dias):
        t = ahora - dias * dia
        os.utime(ruta, (t, t))

    for i in range(8):
        rnd = random.Random(1000 + i)
        im = Image.new("RGB", (960, 540))
        px = im.load()
        c1 = [rnd.randrange(40, 220) for _ in range(3)]
        c2 = [rnd.randrange(20, 160) for _ in range(3)]
        for y in range(540):
            for x in range(0, 960):
                t = (x / 960 + y / 540) / 2
                px[x, y] = tuple(int(c1[k] * (1 - t) + c2[k] * t) for k in range(3))
        dr = ImageDraw.Draw(im)
        for _ in range(14):
            x, y = rnd.randrange(0, 900), rnd.randrange(0, 480)
            w, h = rnd.randrange(40, 260), rnd.randrange(40, 220)
            color = tuple(rnd.randrange(0, 255) for _ in range(3))
            if rnd.random() < 0.5:
                dr.ellipse((x, y, x + w, y + h), fill=color)
            else:
                dr.rectangle((x, y, x + w, y + h), fill=color)
        im = im.filter(ImageFilter.GaussianBlur(1.2))
        nombre = "escena_dia%02d_toma_%02d" % (i // 2 + 1, i + 1)

        p = os.path.join(a, nombre + ".png")
        im.save(p)
        fechar(p, 200 - i)
        q = os.path.join(b, nombre + ".png")
        shutil.copyfile(p, q)                           # duplicado exacto
        fechar(q, 20 - i)
        if i % 2 == 0:                                  # recomprimido
            q = os.path.join(c, nombre + " (copia).jpg")
            im.save(q, quality=85)
            fechar(q, 90)
        if i % 3 == 0:                                  # reducido
            q = os.path.join(c, nombre + "_chica.png")
            im.resize((640, 360), Image.LANCZOS).save(q)
            fechar(q, 60)
        if i in (1, 4):                                 # variante sutil
            v = im.copy()
            ImageDraw.Draw(v).ellipse((430, 240, 520, 300), fill=(250, 40, 60))
            q = os.path.join(b, nombre + "b.png")
            v.save(q)
            fechar(q, 10)


def main():
    ap = argparse.ArgumentParser(description="Demos reales de la interfaz")
    ap.add_argument("n", nargs="?", type=int, default=0, choices=sorted(DEMOS))
    ap.add_argument("--carpeta", help="carpeta real a analizar (modo Imagen)")
    ap.add_argument("--foto", action="store_true", help="guardar capturas")
    ap.add_argument("--cerrar", action="store_true",
                    help="cerrar al terminar (para pruebas automaticas)")
    a = ap.parse_args()

    # estado propio de la demo: no tocar el ui.json de la app real
    os.environ["APPDATA"] = os.path.join(AQUI, "_estado")
    sys.path.insert(0, PROYECTO)
    os.chdir(PROYECTO)

    carpeta = a.carpeta
    if carpeta:
        carpeta = os.path.abspath(carpeta)
        if not os.path.isdir(carpeta):
            sys.exit("No existe la carpeta: %s" % carpeta)
    else:
        generar_muestras()
        carpeta = MUESTRAS

    from gui import app as A
    w = A.App()
    nombre, ayuda = DEMOS[a.n]
    w.title("%s  —  DEMO %d: %s" % (A.APP_TITLE, a.n, nombre))
    errores = []

    def al_error(*exc):
        import traceback
        traceback.print_exception(*exc)
        errores.append(exc[1])
    w.report_callback_exception = al_error

    def foto(sufijo=""):
        if not a.foto:
            return
        from PIL import ImageGrab
        os.makedirs(CAPTURAS, exist_ok=True)
        w.attributes("-topmost", True)
        w.lift()
        for _ in range(3):
            w.update_idletasks()
            w.update()
            time.sleep(0.15)
        x, y = w.winfo_rootx(), w.winfo_rooty()
        ruta = os.path.join(CAPTURAS, "%d-%s%s.png" % (a.n, nombre, sufijo))
        ImageGrab.grab((x, y, x + w.winfo_width(), y + w.winfo_height())).save(ruta)
        w.attributes("-topmost", False)
        print("captura:", ruta)

    def primer_archivo(grupo=0, k=0):
        hijos = w._tree.get_children("g%d" % grupo)
        if hijos:
            iid = hijos[min(k, len(hijos) - 1)]
            w._tree.see(iid)
            w._tree.selection_set(iid)
            w._tree.focus(iid)
        w.update_idletasks()
        w.update()

    def mostrar(panel):
        if not (w._dock_visible() and w._dock_activo == panel):
            w._dock_mostrar(panel)
        w.update_idletasks()
        w.update()

    def preparar():
        res = w._resultado
        if not res or not res["groups"]:
            print("El analisis no encontro duplicados en", carpeta)
            if a.cerrar:
                w.destroy()
            return
        print("%d grupos de duplicados en %s" % (len(res["groups"]), carpeta))
        w._ir("Duplicados")
        # grupo con mas archivos: es donde mejor se ve la comparacion
        gmax = max(range(len(res["groups"])), key=lambda i: len(res["groups"][i]))
        w._tree.item("g%d" % gmax, open=True)
        if a.n == 0:
            mostrar("asistente")
            primer_archivo(gmax)
            foto()
        elif a.n == 1:
            mostrar("preview")
            if w._ui["ancho"] < 420:           # la vista previa pide mas ancho
                w._paned.sash_place(0, round(420 * w._esc), 0)
                w.update_idletasks()
                w.update()
                w._dock_al_soltar()
            w._preview_modo("imagen")
            primer_archivo(gmax)
            foto("-A-imagen")
            w._preview_modo("grupo")
            primer_archivo(gmax, 1)
            foto("-B-comparar")
            if not a.foto:
                w._preview_modo("imagen")
        elif a.n == 3:
            mostrar("asistente")
            if not w._ui["secciones"]["grupo"]:
                w._ui["secciones"]["grupo"] = True
            if w._ui["ancho"] < 360:
                w._paned.sash_place(0, round(360 * w._esc), 0)
                w.update_idletasks()
                w.update()
                w._dock_al_soltar()
            w._reglas["mod"]["on"].set(True)    # marcar los mas antiguos
            w._marcar_por_grupo()
            primer_archivo(gmax)
            foto()
        print()
        print("DEMO %d — %s" % (a.n, ayuda))
        if a.cerrar:
            w.after(300, w.destroy)

    def esperar():
        if w._busy:
            w.after(200, esperar)
        else:
            w.after(300, preparar)

    def arrancar():
        w._insertar_ruta(carpeta)
        w._analizar()
        w.after(300, esperar)

    w.after(600, arrancar)
    w.mainloop()
    if errores:
        sys.exit("La demo tuvo %d error(es)." % len(errores))


if __name__ == "__main__":
    main()
