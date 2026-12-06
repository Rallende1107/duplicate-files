"""
Duplicate Files v2 - copia mejorada de Duplicate Cleaner Pro.

Flujo DCP: Criterios -> Ubicacion -> Analizar -> Resultados.

4 modos de busqueda:
  * Regular : cualquier archivo. Contenido exacto (SHA-256 con prefiltro
              por tamano) o rapido por atributos (nombre + tamano).
  * Imagen  : duplicados VISUALES (dHash+pHash+SSIM). Niveles DCP:
              Exacta / Casi / Buena / Pobre. Detecta recodificados,
              recomprimidos y reescalados que al hash binario se le escapan.
  * Audio   : compara el audio DECODIFICADO via FFmpeg -> el mismo tema
              re-etiquetado o remuxeado es duplicado aunque los bytes cambien.
  * Video   : hash de streams (mismo video en otro contenedor) o
              miniaturas perceptuales (recodificados).

Resultados con MARCADO estilo DCP: Asistente de Seleccion (todos menos
uno por grupo con regla de preferencia, por texto, por carpeta, invertir),
proteccion automatica (nunca deja un grupo completamente marcado) y
acciones sobre los marcados: Papelera, mover con undo, renombrar con undo,
CSV, informe HTML y Deshacer.
"""

import collections
import json
import os
import sys
import threading
import time
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox, ttk

import customtkinter as ctk
from PIL import Image

import imgdupe
from core import engine, media
from gui.theme import (
    BG_BASE, BG_SURFACE, BG_MANTLE, BG_OVERLAY, BG_INPUT,
    ACCENT, ACCENT_HOV, SUCCESS, WARNING, ERROR, TEXT, SUBTEXT,
    FONT_BODY, FONT_SMALL, FONT_TITLE, FONT_MONO,
)

from main import __app_name__ as APP_TITLE    # definidos solo en main.py
from main import __version__ as APP_VERSION

# assets/app.ico: junto al proyecto, o dentro del .exe (PyInstaller lo
# descomprime en sys._MEIPASS)
APP_ICON = os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(
    os.path.dirname(os.path.abspath(__file__)))), "assets", "app.ico")


def poner_icono(ventana):
    """Icono de la ventana (esquina y barra de tareas). Hay que llamarlo en
    cada CTk/CTkToplevel: si no, customtkinter pone el suyo a los 200 ms."""
    try:
        ventana.iconbitmap(APP_ICON)
    except Exception:
        pass                        # sin icono no es motivo para no abrir

# estado de la interfaz que se recuerda entre usos (ancho del panel, etc.)
_UI_JSON = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"),
                        APP_TITLE, "ui.json")
_DOCK_MIN = 150                     # ancho minimo del panel acoplado

# Asistente > Seleccionar por grupo (como DCP)
_ALCANCES = ["Todos menos un archivo en cada grupo",
             "Todos los archivos de cada grupo"]
# reglas de preferencia: (id, [opcion que marca primero..., la contraria])
_REGLAS = [
    ("mod", ["Fechas de modificacion mas antiguas",
             "Fechas de modificacion mas recientes"]),
    ("crea", ["Fechas de creacion mas antiguas",
              "Fechas de creacion mas recientes"]),
    ("tam", ["Los archivos mas pequeños de cada grupo",
             "Los archivos mas grandes de cada grupo"]),
    ("nombre", ["Nombre de archivo mas largo en cada grupo",
                "Nombre de archivo mas corto en cada grupo"]),
    ("ruta", ["Nombre de ruta mas larga de cada grupo",
              "Nombre de ruta mas corta de cada grupo"]),
    ("alfa", ["Menor/vacio", "Mayor"]),             # + campo
    ("texto", ["Contiene", "No contiene"]),         # + campo + texto
]
_REGLA_CAMPOS = ["Nombre de archivo", "Ruta"]

_MODOS = ["Regular", "Imagen", "Audio", "Video"]

_NIVEL_IMAGEN = {
    "Coincidencia exacta": "exacto",
    "Exactitud visual": "visual",
    "Casi coincidente": "estricto",
    "Coincidencia buena": "normal",
    "Coincidencia pobre": "amplio",
}

_ALCANCE_AUDIO = {
    "Concordancia rapida (primeros 15 s)": 15,
    "Comparar los primeros 2 minutos": 120,
    "Comparar archivo completo (mas lento)": None,
}

_METODO_VIDEO = {
    "Hash - Video + Audio": "va",
    "Hash - solo Video": "v",
    "Miniaturas (frames similares)": "thumbs",
}

_PREFERENCIAS = {
    "El mejor (mas pixeles y peso)": "mejor",
    "El mas pesado": "mayor",
    "El mas liviano": "menor",
    "El mas antiguo": "antiguo",
    "El mas reciente": "reciente",
    "Nombre mas largo": "nombre-largo",
    "Nombre mas corto": "nombre-corto",
}


class App(ctk.CTk):
    def __init__(self):
        super().__init__(fg_color=BG_MANTLE)
        ctk.set_appearance_mode("dark")
        self.title(APP_TITLE)
        poner_icono(self)
        # con escalado de Windows alto (175 %) 1280x860 no cabe en pantalla:
        # se acota al espacio disponible para que nada quede fuera
        esc = ctk.ScalingTracker.get_window_scaling(self)
        w = min(1280, int(self.winfo_screenwidth() / esc) - 20)
        h = min(860, int(self.winfo_screenheight() / esc) - 90)
        self.minsize(min(1150, w), min(740, h))
        self._center(w, h, esc)

        self._busy = False
        self._cancel = threading.Event()
        self._resultado = None
        self._marcas = set()            # rutas marcadas para accion
        self._dirs_protegidos = []      # carpetas cuyo contenido NUNCA se marca
        self._iid_info = {}
        self._modo = "Imagen"
        self._lockable = []

        self._build()

    def _center(self, w, h, esc=1.0):
        # geometry() escala el tamano pero no la posicion: se centra con
        # el tamano real en pixeles
        self.update_idletasks()
        x = max(0, int(self.winfo_screenwidth() - w * esc) // 2)
        y = max(0, int(self.winfo_screenheight() - h * esc - 80) // 2)
        self.geometry(f"{w}x{h}+{x}+{y}")

    # ==================================================================
    #  Esqueleto
    # ==================================================================
    def _build(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        # ── barra superior estilo Duplicate Cleaner Pro ───────────────
        barra = ctk.CTkFrame(self, fg_color=BG_SURFACE, corner_radius=0)
        barra.grid(row=0, column=0, sticky="ew")
        self._nav_botones = {}
        nav_def = [
            ("Inicio", "🏠", "", 70, TEXT),
            ("Criterios", "🔍  Criterios de Busqueda", "Que encontrar", 195, TEXT),
            ("Ubicacion", "📁  Ubicacion de busqueda", "Donde mirar", 195, TEXT),
            ("Analizar", "▶  Analizar ahora", "Modo de imagen", 160, TEXT),
            ("Duplicados", "📄  Archivos duplicados", "0 archivos", 180, TEXT),
            ("Eliminar", "🗑  Eliminar archivo", "sobre los marcados", 160, ERROR),
            ("Herramientas", "🧰  Herramientas", "utilidades", 140, TEXT),
            ("Opciones", "⚙  Opciones", "ajustes", 110, TEXT),
        ]
        for nombre, titulo, sub, ancho, color in nav_def:
            texto = titulo if not sub else "%s\n%s" % (titulo, sub)
            b = ctk.CTkButton(barra, text=texto, font=FONT_SMALL, width=ancho,
                              height=46, corner_radius=6,
                              fg_color="transparent", text_color=color,
                              hover_color=BG_OVERLAY,
                              command=lambda n=nombre: self._ir(n))
            b.pack(side="left", padx=2, pady=4)
            self._nav_botones[nombre] = b
        ctk.CTkLabel(barra, text="v%s " % APP_VERSION, font=("Segoe UI", 10),
                     text_color=SUBTEXT).pack(side="right", padx=8)

        self._contenedor = ctk.CTkFrame(self, fg_color=BG_BASE, corner_radius=0)
        self._contenedor.grid(row=2, column=0, sticky="nsew")
        self._contenedor.columnconfigure(0, weight=1)
        self._contenedor.rowconfigure(0, weight=1)

        self._secciones = {}
        for nombre, armar in (("Inicio", self._armar_inicio),
                              ("Criterios", self._armar_criterios),
                              ("Ubicacion", self._armar_ubicacion),
                              ("Analizar", self._armar_analizar),
                              ("Duplicados", self._armar_resultados),
                              ("Eliminar", self._armar_eliminar),
                              ("Herramientas", self._armar_herramientas),
                              ("Opciones", self._armar_opciones)):
            f = ctk.CTkFrame(self._contenedor, fg_color=BG_BASE, corner_radius=0)
            f.grid(row=0, column=0, sticky="nsew")
            armar(f)
            self._secciones[nombre] = f
        self._ir("Inicio")
        self._habilitar_dnd()

    def _ir(self, nombre):
        self._secciones[nombre].tkraise()
        for n, b in self._nav_botones.items():
            activo = n == nombre
            base_color = ERROR if n == "Eliminar" else TEXT
            b.configure(fg_color=ACCENT if activo else "transparent",
                        text_color=BG_BASE if activo else base_color)
        if nombre == "Analizar":
            self._refrescar_resumen()
        if nombre == "Eliminar":
            self._refrescar_badges()

    def _actualizar_nav(self):
        """Subtitulos dinamicos como DCP: modo actual y n de duplicados."""
        self._nav_botones["Analizar"].configure(
            text="▶  Analizar ahora\nModo %s" % self._modo.lower())
        n = 0
        if self._resultado and self._resultado.get("groups"):
            n = sum(len(g) for g in self._resultado["groups"])
        self._nav_botones["Duplicados"].configure(
            text="📄  Archivos duplicados\n%d archivos" % n)

    def _habilitar_dnd(self):
        """Arrastrar carpetas del Explorador a las listas de Ubicacion."""
        try:
            from tkinterdnd2 import DND_FILES, TkinterDnD
            TkinterDnD._require(self)
            self._tabla_rutas.drop_target_register(DND_FILES)
            self._tabla_rutas.dnd_bind("<<Drop>>", self._soltar)
        except Exception:
            pass

    def _soltar(self, event):
        for ruta in self.tk.splitlist(event.data):
            if os.path.isdir(ruta):
                self._insertar_ruta(os.path.normpath(ruta))

    # ==================================================================
    #  INICIO (el home de DCP con el asistente de perfiles)
    # ==================================================================
    _PERFILES = {
        "Buscar archivos duplicados exactos": ("Regular", None),
        "Concordancia rapida (solo atributos)": ("Regular", "atributos"),
        "Busqueda rapida de imagenes similares": ("Imagen", "Coincidencia buena"),
        "Coincidencia exacta de imagenes": ("Imagen", "Coincidencia exacta"),
        "Duplicados de musica (audio decodificado)": ("Audio", None),
        "Duplicados de video (mismo stream)": ("Video", "Hash - Video + Audio"),
        "Duplicados de video por frames similares": ("Video", "Miniaturas (frames similares)"),
    }

    def _armar_inicio(self, raiz):
        raiz.columnconfigure(1, weight=1)
        izq = ctk.CTkFrame(raiz, fg_color="transparent", width=300)
        izq.grid(row=0, column=0, sticky="ns", padx=(30, 10), pady=30)
        ctk.CTkLabel(izq, text="🌀", font=("Segoe UI", 64)).pack(pady=(20, 0))
        ctk.CTkLabel(izq, text="Duplicate", font=("Segoe UI Semibold", 30),
                     text_color=ERROR).pack()
        ctk.CTkLabel(izq, text="Files", font=("Segoe UI Semibold", 30),
                     text_color=TEXT).pack()
        ctk.CTkLabel(izq, text="Version %s\ncopia mejorada de Duplicate Cleaner Pro"
                     % APP_VERSION, font=FONT_SMALL, text_color=SUBTEXT,
                     justify="center").pack(pady=8)

        der = ctk.CTkFrame(raiz, fg_color="transparent")
        der.grid(row=0, column=1, sticky="new", padx=(10, 30), pady=30)
        der.columnconfigure(0, weight=1)

        def seccion(titulo):
            m = ctk.CTkFrame(der, fg_color=BG_SURFACE, corner_radius=8)
            m.pack(fill="x", pady=(0, 10))
            ctk.CTkLabel(m, text=titulo, font=FONT_TITLE, text_color=ACCENT,
                         anchor="w").pack(fill="x", padx=14, pady=(8, 4))
            return m

        m = seccion("Nueva busqueda")
        fila = ctk.CTkFrame(m, fg_color="transparent")
        fila.pack(fill="x", padx=14, pady=(0, 10))
        ctk.CTkButton(fila, text="⭐ Nueva busqueda", font=FONT_SMALL,
                      fg_color=BG_OVERLAY, text_color=TEXT, hover_color=BG_INPUT,
                      command=self._nueva_busqueda).pack(side="left")
        ctk.CTkLabel(fila, text="  Cierra el analisis actual y limpia las rutas.",
                     font=("Segoe UI", 10), text_color=SUBTEXT).pack(side="left")

        m = seccion("Asistente")
        fila = ctk.CTkFrame(m, fg_color="transparent")
        fila.pack(fill="x", padx=14, pady=(0, 4))
        self._perfil_var = tk.StringVar(value=list(self._PERFILES)[0])
        ctk.CTkOptionMenu(fila, values=list(self._PERFILES),
                          variable=self._perfil_var, font=FONT_SMALL, width=330,
                          fg_color=BG_INPUT, button_color=BG_OVERLAY,
                          button_hover_color=ACCENT, dropdown_fg_color=BG_INPUT,
                          text_color=TEXT).pack(side="left", padx=(0, 8))
        ctk.CTkButton(fila, text="→ OK", font=FONT_SMALL, width=70,
                      fg_color=ACCENT, text_color=BG_BASE, hover_color=ACCENT_HOV,
                      command=self._aplicar_perfil).pack(side="left")
        ctk.CTkLabel(m, text="  Configura los criterios por ti y te lleva a elegir "
                             "las carpetas.",
                     font=("Segoe UI", 10), text_color=SUBTEXT,
                     anchor="w").pack(fill="x", padx=14, pady=(0, 10))

    def _nueva_busqueda(self):
        self._resultado = None
        self._marcas = set()
        self._rutas = []
        self._pintar_rutas()
        self._tree.delete(*self._tree.get_children())
        self._iid_info = {}
        self._stats.configure(text="")
        self._barra.set(0)
        self._actualizar_nav()
        self._ir("Criterios")

    def _aplicar_perfil(self):
        modo, extra = self._PERFILES[self._perfil_var.get()]
        self._elegir_modo(modo)
        if modo == "Regular":
            self._metodo_regular.set("atributos" if extra == "atributos" else "sha")
        elif modo == "Imagen" and extra:
            self._nivel_imagen.set(extra)
        elif modo == "Video" and extra:
            self._metodo_video.set(extra)
        self._ir("Ubicacion")

    # ==================================================================
    #  1) CRITERIOS
    # ==================================================================
    def _armar_criterios(self, raiz):
        raiz.columnconfigure(1, weight=1)
        raiz.rowconfigure(0, weight=1)

        lateral = ctk.CTkFrame(raiz, fg_color=BG_SURFACE, corner_radius=8, width=170)
        lateral.grid(row=0, column=0, sticky="nsw", padx=(12, 6), pady=10)
        lateral.grid_propagate(False)
        ctk.CTkLabel(lateral, text="Modo", font=FONT_SMALL,
                     text_color=SUBTEXT).pack(anchor="w", padx=12, pady=(10, 4))
        self._botones_modo = {}
        for m in _MODOS:
            b = ctk.CTkButton(lateral, text=m, font=FONT_BODY, anchor="w",
                              fg_color="transparent", text_color=TEXT,
                              hover_color=BG_OVERLAY,
                              command=lambda m=m: self._elegir_modo(m))
            b.pack(fill="x", padx=8, pady=2)
            self._botones_modo[m] = b
            self._lockable.append(b)

        derecha = ctk.CTkFrame(raiz, fg_color="transparent")
        derecha.grid(row=0, column=1, sticky="nsew", padx=(0, 12), pady=10)
        derecha.columnconfigure(0, weight=1)

        self._paneles_modo = {}
        marco = ctk.CTkFrame(derecha, fg_color=BG_SURFACE, corner_radius=8)
        marco.grid(row=0, column=0, sticky="new")
        marco.columnconfigure(0, weight=1)

        # --- Regular ---
        p = ctk.CTkFrame(marco, fg_color="transparent")
        self._paneles_modo["Regular"] = p
        ctk.CTkLabel(p, text="Modo Regular  ·  cualquier tipo de archivo",
                     font=FONT_TITLE, text_color=ACCENT,
                     anchor="w").pack(fill="x", padx=14, pady=(10, 6))
        self._metodo_regular = tk.StringVar(value="sha")
        fila_ex = ctk.CTkFrame(p, fg_color="transparent")
        fila_ex.pack(fill="x", padx=16, pady=4)
        rb = ctk.CTkRadioButton(fila_ex, text="Contenido exacto  ·  Metodo de analisis:",
                                variable=self._metodo_regular, value="sha",
                                font=FONT_SMALL, text_color=TEXT, fg_color=ACCENT)
        rb.pack(side="left", padx=(0, 6))
        self._lockable.append(rb)
        self._hash_metodo = tk.StringVar(value="SHA-256")
        m = ctk.CTkOptionMenu(
            fila_ex, values=["Byte-a-Byte", "SHA-256", "MD5", "SHA-1",
                             "SHA-512", "Blake2b", "CRC32"],
            variable=self._hash_metodo, font=FONT_SMALL, width=130,
            fg_color=BG_INPUT, button_color=BG_OVERLAY,
            button_hover_color=ACCENT, dropdown_fg_color=BG_INPUT,
            text_color=TEXT)
        m.pack(side="left")
        self._lockable.append(m)
        ctk.CTkLabel(fila_ex, text="  (prefiltro por tamano: solo se analiza lo que coincide)",
                     font=("Segoe UI", 10), text_color=SUBTEXT).pack(side="left")
        rb = ctk.CTkRadioButton(p, text="Rapido, solo atributos  ·  mismo nombre y "
                                        "mismo tamano (no lee el contenido)",
                                variable=self._metodo_regular, value="atributos",
                                font=FONT_SMALL, text_color=TEXT, fg_color=ACCENT)
        rb.pack(anchor="w", padx=16, pady=4)
        self._lockable.append(rb)
        ctk.CTkLabel(
            p, text="  Los mismos metodos de Duplicate Cleaner Pro. Byte-a-Byte ademas\n"
                    "  VERIFICA cada grupo comparando los bytes reales, no solo el hash.",
            font=("Consolas", 10), text_color=SUBTEXT, anchor="w",
            justify="left").pack(fill="x", padx=14, pady=(4, 10))

        # --- Imagen ---
        p = ctk.CTkFrame(marco, fg_color="transparent")
        self._paneles_modo["Imagen"] = p
        ctk.CTkLabel(p, text="Modo de imagen  ·  NUESTRO metodo VISUAL (esto no lo tiene DCP)",
                     font=FONT_TITLE, text_color=ACCENT,
                     anchor="w").pack(fill="x", padx=14, pady=(10, 6))
        fila = ctk.CTkFrame(p, fg_color="transparent")
        fila.pack(fill="x", padx=14, pady=2)
        ctk.CTkLabel(fila, text="Fotografia similar:", font=FONT_SMALL,
                     text_color=TEXT).pack(side="left", padx=(0, 6))
        self._nivel_imagen = tk.StringVar(value="Coincidencia buena")
        m = ctk.CTkOptionMenu(fila, values=list(_NIVEL_IMAGEN),
                              variable=self._nivel_imagen, font=FONT_SMALL,
                              width=200, fg_color=BG_INPUT, button_color=BG_OVERLAY,
                              button_hover_color=ACCENT, dropdown_fg_color=BG_INPUT,
                              text_color=TEXT)
        m.pack(side="left", padx=(0, 14))
        self._lockable.append(m)
        self._rotaciones = tk.BooleanVar(value=False)
        c = ctk.CTkCheckBox(fila, text="Buscar girado / volteado",
                            variable=self._rotaciones, font=FONT_SMALL,
                            text_color=TEXT, fg_color=ACCENT, hover_color=ACCENT,
                            checkmark_color=BG_BASE)
        c.pack(side="left")
        self._lockable.append(c)
        ctk.CTkLabel(
            p, text="  Exacta: identicos byte a byte\n"
                    "  Exactitud visual: la MISMA imagen en cualquier formato (png/jpg/webp/avif) y\n"
                    "    recomprimida; las VARIANTES (tatuaje, otra expresion, un objeto, B/N) quedan FUERA\n"
                    "  Casi: recodificados y recomprimidos (acepta variantes muy parecidas)\n"
                    "  Buena: ademas reescalados y retoques  ·  Pobre: ademas recortes (mas falsos positivos)\n"
                    "  Cada candidato se VERIFICA con SSIM + color + diferencia local por zonas.",
            font=("Consolas", 10), text_color=SUBTEXT, anchor="w",
            justify="left").pack(fill="x", padx=14, pady=(4, 10))

        # --- Audio ---
        p = ctk.CTkFrame(marco, fg_color="transparent")
        self._paneles_modo["Audio"] = p
        ctk.CTkLabel(p, text="Modo de audio  ·  compara el SONIDO, no el archivo",
                     font=FONT_TITLE, text_color=ACCENT,
                     anchor="w").pack(fill="x", padx=14, pady=(10, 6))
        self._alcance_audio = tk.StringVar(value="Comparar los primeros 2 minutos")
        m = ctk.CTkOptionMenu(p, values=list(_ALCANCE_AUDIO),
                              variable=self._alcance_audio, font=FONT_SMALL,
                              width=280, fg_color=BG_INPUT, button_color=BG_OVERLAY,
                              button_hover_color=ACCENT, dropdown_fg_color=BG_INPUT,
                              text_color=TEXT)
        m.pack(anchor="w", padx=16, pady=4)
        self._lockable.append(m)
        ctk.CTkLabel(
            p, text="  Se decodifica el audio con FFmpeg y se compara la senal:\n"
                    "  el mismo mp3 con OTROS TAGS u otra caratula, o remuxeado a otro\n"
                    "  contenedor, ES duplicado aunque los bytes del archivo cambien.",
            font=("Consolas", 10), text_color=SUBTEXT, anchor="w",
            justify="left").pack(fill="x", padx=14, pady=(4, 10))

        # --- Video ---
        p = ctk.CTkFrame(marco, fg_color="transparent")
        self._paneles_modo["Video"] = p
        ctk.CTkLabel(p, text="Modo de video",
                     font=FONT_TITLE, text_color=ACCENT,
                     anchor="w").pack(fill="x", padx=14, pady=(10, 6))
        self._metodo_video = tk.StringVar(value="Hash - Video + Audio")
        m = ctk.CTkOptionMenu(p, values=list(_METODO_VIDEO),
                              variable=self._metodo_video, font=FONT_SMALL,
                              width=280, fg_color=BG_INPUT, button_color=BG_OVERLAY,
                              button_hover_color=ACCENT, dropdown_fg_color=BG_INPUT,
                              text_color=TEXT)
        m.pack(anchor="w", padx=16, pady=4)
        self._lockable.append(m)
        ctk.CTkLabel(
            p, text="  Hash V+A / solo Video: el mismo stream en OTRO contenedor (mp4 vs mkv)\n"
                    "  es duplicado sin recodificar nada (rapido).\n"
                    "  Miniaturas: pHash de 3 fotogramas -> detecta el mismo video RECODIFICADO.",
            font=("Consolas", 10), text_color=SUBTEXT, anchor="w",
            justify="left").pack(fill="x", padx=14, pady=(4, 10))

        # comun: preferencia de conservacion
        comun = ctk.CTkFrame(derecha, fg_color=BG_SURFACE, corner_radius=8)
        comun.grid(row=1, column=0, sticky="new", pady=(8, 0))
        fila = ctk.CTkFrame(comun, fg_color="transparent")
        fila.pack(fill="x", padx=14, pady=8)
        ctk.CTkLabel(fila, text="Al marcar duplicados, preferir conservar:",
                     font=FONT_SMALL, text_color=TEXT).pack(side="left", padx=(0, 6))
        self._preferencia = tk.StringVar(value="El mejor (mas pixeles y peso)")
        m = ctk.CTkOptionMenu(fila, values=list(_PREFERENCIAS),
                              variable=self._preferencia, font=FONT_SMALL,
                              width=220, fg_color=BG_INPUT, button_color=BG_OVERLAY,
                              button_hover_color=ACCENT, dropdown_fg_color=BG_INPUT,
                              text_color=TEXT)
        m.pack(side="left")
        self._lockable.append(m)

        # --- Mas opciones de busqueda + Filtros (los bloques de DCP) ---
        extra = ctk.CTkFrame(derecha, fg_color="transparent")
        extra.grid(row=2, column=0, sticky="new", pady=(8, 0))
        extra.columnconfigure(0, weight=3)
        extra.columnconfigure(1, weight=2)

        mas = ctk.CTkFrame(extra, fg_color=BG_SURFACE, corner_radius=8)
        mas.grid(row=0, column=0, sticky="nsew", padx=(0, 4))
        ctk.CTkLabel(mas, text="Mas opciones de busqueda  ·  condiciones extra "
                               "para que dos archivos sean duplicados",
                     font=FONT_SMALL, text_color=ACCENT,
                     anchor="w").pack(fill="x", padx=12, pady=(8, 4))
        self._op_nombre = tk.BooleanVar(value=False)
        self._op_ext = tk.BooleanVar(value=False)
        self._op_fecha = tk.BooleanVar(value=False)
        self._op_carpeta = tk.BooleanVar(value=False)
        for texto, var in (
                ('Mismo nombre de archivo  (ignora " - copia" y "(2)")', self._op_nombre),
                ("Misma extension", self._op_ext),
                ("Misma fecha de modificacion (solo dia)", self._op_fecha),
                ("Ignorar grupos duplicados dentro de la misma carpeta", self._op_carpeta)):
            c = ctk.CTkCheckBox(mas, text=texto, variable=var, font=FONT_SMALL,
                                text_color=TEXT, fg_color=ACCENT,
                                hover_color=ACCENT, checkmark_color=BG_BASE)
            c.pack(anchor="w", padx=14, pady=3)
            self._lockable.append(c)
        ctk.CTkLabel(mas, text="", font=("Segoe UI", 2)).pack()

        filtros = ctk.CTkFrame(extra, fg_color=BG_SURFACE, corner_radius=8)
        filtros.grid(row=0, column=1, sticky="nsew", padx=(4, 0))
        ctk.CTkLabel(filtros, text="Filtros de busqueda", font=FONT_SMALL,
                     text_color=ACCENT, anchor="w").pack(fill="x", padx=12,
                                                         pady=(8, 4))
        fila = ctk.CTkFrame(filtros, fg_color="transparent")
        fila.pack(fill="x", padx=12, pady=2)
        ctk.CTkLabel(fila, text="Extensiones:", font=FONT_SMALL,
                     text_color=TEXT).pack(side="left", padx=(0, 6))
        self._f_exts = tk.StringVar(value="")
        e = ctk.CTkEntry(fila, textvariable=self._f_exts, font=FONT_SMALL,
                         fg_color=BG_INPUT, border_color=BG_OVERLAY,
                         placeholder_text="vacio = todas (ej: webp,png)",
                         text_color=TEXT)
        e.pack(side="left", fill="x", expand=True)
        self._lockable.append(e)
        fila2 = ctk.CTkFrame(filtros, fg_color="transparent")
        fila2.pack(fill="x", padx=12, pady=(4, 8))
        ctk.CTkLabel(fila2, text="Tamano entre", font=FONT_SMALL,
                     text_color=TEXT).pack(side="left", padx=(0, 4))
        self._f_min = tk.StringVar(value="0")
        e = ctk.CTkEntry(fila2, textvariable=self._f_min, width=70,
                         font=FONT_SMALL, fg_color=BG_INPUT,
                         border_color=BG_OVERLAY, text_color=TEXT)
        e.pack(side="left")
        self._lockable.append(e)
        ctk.CTkLabel(fila2, text=" y ", font=FONT_SMALL,
                     text_color=TEXT).pack(side="left")
        self._f_max = tk.StringVar(value="0")
        e = ctk.CTkEntry(fila2, textvariable=self._f_max, width=70,
                         font=FONT_SMALL, fg_color=BG_INPUT,
                         border_color=BG_OVERLAY, text_color=TEXT)
        e.pack(side="left")
        self._lockable.append(e)
        ctk.CTkLabel(fila2, text=" KB   (0 = sin limite)", font=FONT_SMALL,
                     text_color=SUBTEXT).pack(side="left")

        if not media.HAY_FFMPEG:
            for modo in ("Audio", "Video"):
                self._botones_modo[modo].configure(
                    state="disabled", text=modo + " (falta imageio-ffmpeg)")

        self._elegir_modo("Imagen")

    def _elegir_modo(self, modo):
        self._modo = modo
        for m, b in self._botones_modo.items():
            b.configure(fg_color=ACCENT if m == modo else "transparent",
                        text_color=BG_BASE if m == modo else TEXT)
        for m, p in self._paneles_modo.items():
            p.pack_forget()
        self._paneles_modo[modo].pack(fill="x")
        try:
            self._actualizar_nav()
        except (AttributeError, KeyError):
            pass    # aun construyendo la ventana

    # ==================================================================
    #  2) UBICACION
    # ==================================================================
    def _armar_ubicacion(self, raiz):
        raiz.columnconfigure(0, weight=1)
        raiz.rowconfigure(0, weight=1)

        # self._rutas: [{ruta, incluido, protegido, sub}] — como la tabla de DCP
        self._rutas = []

        marco = ctk.CTkFrame(raiz, fg_color=BG_SURFACE, corner_radius=8)
        marco.grid(row=0, column=0, sticky="nsew", padx=12, pady=10)
        marco.columnconfigure(0, weight=1)
        marco.rowconfigure(1, weight=1)
        ctk.CTkLabel(marco, text="Rutas de busqueda  ·  arrastra carpetas aqui  ·  "
                                 "clic en una celda para alternarla",
                     font=FONT_SMALL, text_color=ACCENT,
                     anchor="w").grid(row=0, column=0, sticky="ew", padx=12,
                                      pady=(8, 4))

        self._tabla_rutas = ttk.Treeview(
            marco, columns=("estado", "protegido", "sub"),
            show="tree headings", selectmode="extended", style="Dup.Treeview")
        self._tabla_rutas.heading("#0", text="Ruta de busqueda")
        self._tabla_rutas.heading("estado", text="Estado")
        self._tabla_rutas.heading("protegido", text="Protegido")
        self._tabla_rutas.heading("sub", text="Subcarpetas")
        self._tabla_rutas.column("#0", width=560, anchor="w", stretch=True)
        for c in ("estado", "protegido", "sub"):
            self._tabla_rutas.column(c, width=110, anchor="center", stretch=False)
        self._tabla_rutas.grid(row=1, column=0, sticky="nsew", padx=(4, 0), pady=2)
        vs = ttk.Scrollbar(marco, orient="vertical",
                           command=self._tabla_rutas.yview)
        self._tabla_rutas.configure(yscrollcommand=vs.set)
        vs.grid(row=1, column=1, sticky="ns")
        self._tabla_rutas.tag_configure("inc", foreground=TEXT)
        self._tabla_rutas.tag_configure("exc", foreground=ERROR)
        self._tabla_rutas.tag_configure("prot", foreground=WARNING)
        self._tabla_rutas.bind("<Button-1>", self._click_ruta)
        self._tabla_rutas.bind("<Delete>", lambda e: self._quitar_ruta())
        self._tabla_rutas.bind("<Control-a>", self._sel_todas_rutas)
        # menu contextual y atajos como DCP
        self._tabla_rutas.bind("<Button-3>", self._menu_rutas)
        for tecla in ("<plus>", "<KP_Add>"):
            self._tabla_rutas.bind(tecla, lambda e: self._set_rutas("incluido", True))
        for tecla in ("<minus>", "<KP_Subtract>"):
            self._tabla_rutas.bind(tecla, lambda e: self._set_rutas("incluido", False))
        self._tabla_rutas.bind("<Control-v>", self._pegar_rutas)
        self._tabla_rutas.bind("<Control-V>", self._pegar_rutas)
        self._tabla_rutas.bind("<Control-n>", self._escribir_ruta)
        self._tabla_rutas.bind("<Control-Return>", self._explorar_ruta)

        fila = ctk.CTkFrame(marco, fg_color="transparent")
        fila.grid(row=2, column=0, sticky="ew", padx=12, pady=(6, 10))
        for texto, cmd, fg, tcol in (
                ("Agregar carpeta…", self._agregar_ruta, ACCENT, BG_BASE),
                ("Agregar varias…", self._agregar_varias, ACCENT, BG_BASE),
                ("Quitar seleccionadas", self._quitar_ruta, BG_OVERLAY, TEXT),
                ("Quitar todo", self._quitar_rutas, BG_OVERLAY, TEXT)):
            b = ctk.CTkButton(fila, text=texto, font=FONT_SMALL,
                              fg_color=fg, text_color=tcol,
                              hover_color=ACCENT_HOV if fg == ACCENT else BG_INPUT,
                              command=cmd)
            b.pack(side="left", padx=(0, 6))
            self._lockable.append(b)
        ctk.CTkLabel(fila, text="Estado: Incluido = se analiza, Excluido = ni se mira   ·   "
                                "Protegido: sus archivos NUNCA se marcan",
                     font=("Segoe UI", 10), text_color=SUBTEXT).pack(side="left", padx=8)

    def _agregar_ruta(self):
        c = filedialog.askdirectory(title="Elegir carpeta")
        if c and not self._insertar_ruta(os.path.normpath(c)):
            messagebox.showinfo(APP_TITLE, "%s\n\nEsta carpeta ya esta en la lista."
                                % os.path.normpath(c))

    def _insertar_ruta(self, ruta):
        """True si se agrego; False si ya estaba en la lista."""
        clave = os.path.normcase(ruta)
        if any(os.path.normcase(r["ruta"]) == clave for r in self._rutas):
            return False
        self._rutas.append({"ruta": ruta, "incluido": True,
                            "protegido": False, "sub": True})
        self._pintar_rutas()
        return True

    def _insertar_varias(self, rutas):
        """-> (agregadas, ya_estaban)"""
        agregadas = ya = 0
        for ruta in rutas:
            if self._insertar_ruta(os.path.normpath(ruta)):
                agregadas += 1
            else:
                ya += 1
        return agregadas, ya

    def _agregar_varias(self):
        """Como DCP: elegir una carpeta MADRE y marcar cuales de sus
        subcarpetas agregar (Ctrl/Shift; vienen todas preseleccionadas)."""
        madre = filedialog.askdirectory(
            title="Elegir la carpeta MADRE (despues marcas sus subcarpetas)")
        if not madre:
            return
        madre = os.path.normpath(madre)
        try:
            subs = sorted((d for d in os.listdir(madre)
                           if os.path.isdir(os.path.join(madre, d))),
                          key=str.lower)
        except OSError:
            subs = []
        if not subs:
            if not self._insertar_ruta(madre):
                messagebox.showinfo(APP_TITLE, "%s\n\nEsta carpeta ya esta en la lista." % madre)
            return

        top = ctk.CTkToplevel(self)
        top.title("Agregar varias carpetas")
        poner_icono(top)
        top.configure(fg_color=BG_BASE)
        top.geometry("560x480")
        top.transient(self)
        top.grab_set()
        ctk.CTkLabel(top, text="Subcarpetas de:  %s" % madre, font=FONT_SMALL,
                     text_color=SUBTEXT, anchor="w").pack(fill="x", padx=14, pady=(12, 4))
        lista = tk.Listbox(top, selectmode="extended", activestyle="none",
                           bg=BG_INPUT, fg=TEXT, font=("Segoe UI", 11),
                           selectbackground=ACCENT, selectforeground=BG_BASE,
                           highlightthickness=0, borderwidth=0)
        lista.pack(fill="both", expand=True, padx=14, pady=4)
        for d in subs:
            lista.insert("end", " " + d)
        lista.selection_set(0, "end")     # el caso tipico: agregarlas todas

        fila_sel = ctk.CTkFrame(top, fg_color="transparent")
        fila_sel.pack(fill="x", padx=14)
        ctk.CTkButton(fila_sel, text="Todas", width=70, font=FONT_SMALL,
                      fg_color=BG_OVERLAY, text_color=TEXT, hover_color=BG_INPUT,
                      command=lambda: lista.selection_set(0, "end")).pack(side="left", padx=(0, 6))
        ctk.CTkButton(fila_sel, text="Ninguna", width=70, font=FONT_SMALL,
                      fg_color=BG_OVERLAY, text_color=TEXT, hover_color=BG_INPUT,
                      command=lambda: lista.selection_clear(0, "end")).pack(side="left")
        var_madre = tk.BooleanVar(value=False)
        ctk.CTkCheckBox(fila_sel, text="Agregar tambien la carpeta madre",
                        variable=var_madre, font=FONT_SMALL, text_color=TEXT,
                        fg_color=ACCENT, hover_color=ACCENT,
                        checkmark_color=BG_BASE).pack(side="right")

        def aceptar():
            rutas = [os.path.join(madre, subs[i]) for i in lista.curselection()]
            if var_madre.get():
                rutas.insert(0, madre)
            top.destroy()
            if not rutas:
                return
            agregadas, ya = self._insertar_varias(rutas)
            if ya:
                messagebox.showinfo(APP_TITLE,
                                    "%d carpeta(s) agregadas.\n%d ya estaban en la lista."
                                    % (agregadas, ya))

        fila_btn = ctk.CTkFrame(top, fg_color="transparent")
        fila_btn.pack(fill="x", padx=14, pady=12)
        ctk.CTkButton(fila_btn, text="Agregar seleccionadas", font=FONT_BODY,
                      fg_color=ACCENT, text_color=BG_BASE, hover_color=ACCENT_HOV,
                      command=aceptar).pack(side="right")
        ctk.CTkButton(fila_btn, text="Cancelar", font=FONT_BODY,
                      fg_color=BG_OVERLAY, text_color=TEXT, hover_color=BG_INPUT,
                      command=top.destroy).pack(side="right", padx=8)

    def _quitar_ruta(self):
        """Quita TODAS las filas seleccionadas (Ctrl/Shift para elegir
        varias, Ctrl+A todas, Supr tambien quita)."""
        sel = self._tabla_rutas.selection()
        if not sel:
            return
        for idx in sorted((int(i) for i in sel), reverse=True):
            del self._rutas[idx]
        self._pintar_rutas()

    def _sel_todas_rutas(self, _ev=None):
        self._tabla_rutas.selection_set(self._tabla_rutas.get_children())
        return "break"

    def _quitar_rutas(self):
        self._rutas = []
        self._pintar_rutas()

    def _pintar_rutas(self):
        t = self._tabla_rutas
        t.delete(*t.get_children())
        for i, r in enumerate(self._rutas):
            tag = "exc" if not r["incluido"] else ("prot" if r["protegido"] else "inc")
            t.insert("", "end", iid=str(i), tags=(tag,),
                     text=("🛡 " if r["protegido"] and r["incluido"] else "  ") + r["ruta"],
                     values=("✓ Incluido" if r["incluido"] else "✕ Excluido",
                             "Si 🛡" if r["protegido"] else "No",
                             "Si" if r["sub"] else "No"))

    def _click_ruta(self, ev):
        iid = self._tabla_rutas.identify_row(ev.y)
        col = self._tabla_rutas.identify_column(ev.x)
        if not iid:
            return
        campo = {"#1": "incluido", "#2": "protegido", "#3": "sub"}.get(col)
        if not campo:
            return
        # si la fila clickeada es parte de una seleccion multiple, el
        # toggle se aplica a TODAS las seleccionadas (cambiar 90 de 100
        # de a una es un castigo)
        sel = self._tabla_rutas.selection()
        objetivo = [int(i) for i in sel] if (iid in sel and len(sel) > 1) \
            else [int(iid)]
        nuevo = not self._rutas[int(iid)][campo]
        for i in objetivo:
            self._rutas[i][campo] = nuevo
        self._pintar_rutas()
        self._tabla_rutas.selection_set([str(i) for i in objetivo])
        return "break"

    # ---- menu contextual de Ubicacion (como DCP) -----------------------
    def _rutas_sel(self):
        """Indices de las filas seleccionadas, en orden."""
        return sorted(int(i) for i in self._tabla_rutas.selection())

    def _menu_rutas(self, ev):
        if self._busy:
            return "break"
        t = self._tabla_rutas
        iid = t.identify_row(ev.y)
        # clic derecho fuera de la seleccion: esa fila pasa a ser la seleccion;
        # dentro de una seleccion multiple: el menu actua sobre todas
        if iid and iid not in t.selection():
            t.selection_set(iid)
        elif not iid:
            t.selection_remove(*t.selection())
        t.focus_set()
        sel = self._rutas_sel()
        filas = [self._rutas[i] for i in sel]
        hay = "normal" if sel else "disabled"
        n = " (%d)" % len(sel) if len(sel) > 1 else ""

        def estado(campo, valor):
            # deshabilitado si TODAS las seleccionadas ya estan en ese valor
            return "normal" if any(r[campo] != valor for r in filas) else "disabled"

        m = tk.Menu(self, tearoff=0, bg=BG_INPUT, fg=TEXT, bd=0,
                    activebackground=ACCENT, activeforeground=BG_BASE,
                    disabledforeground=SUBTEXT, font=FONT_SMALL)
        m.add_command(label="✓  Incluir ruta(s) seleccionada(s)%s\t+" % n,
                      command=lambda: self._set_rutas("incluido", True),
                      state=estado("incluido", True))
        m.add_command(label="✕  Excluir ruta(s) seleccionada(s)%s\t-" % n,
                      command=lambda: self._set_rutas("incluido", False),
                      state=estado("incluido", False))
        m.add_separator()
        m.add_command(label="🛡  Proteger carpeta%s" % n,
                      command=lambda: self._set_rutas("protegido", True),
                      state=estado("protegido", True))
        m.add_command(label="     Desproteger carpeta%s" % n,
                      command=lambda: self._set_rutas("protegido", False),
                      state=estado("protegido", False))
        m.add_separator()
        m.add_command(label="     Analizar subcarpetas%s" % n,
                      command=lambda: self._set_rutas("sub", True),
                      state=estado("sub", True))
        m.add_command(label="     No analizar subcarpetas%s" % n,
                      command=lambda: self._set_rutas("sub", False),
                      state=estado("sub", False))
        m.add_separator()
        m.add_command(label="     Escribir la ruta de una carpeta…\tCtrl+N",
                      command=self._escribir_ruta)
        m.add_command(label="     Seleccionar carpeta…", command=self._agregar_ruta)
        m.add_command(label="     Agregar varias (subcarpetas)…",
                      command=self._agregar_varias)
        m.add_command(label="     Pegar ruta(s)\tCtrl+V", command=self._pegar_rutas)
        m.add_separator()
        m.add_command(label="     Copiar ruta%s" % ("s" if len(sel) > 1 else ""),
                      command=lambda: self._copiar("\n".join(r["ruta"] for r in filas)),
                      state=hay)
        m.add_command(label="     Mostrar en el Explorador\tCtrl+Enter",
                      command=self._explorar_ruta, state=hay)
        m.add_separator()
        m.add_command(label="     Quitar de la lista%s\tSupr" % n,
                      command=self._quitar_ruta, state=hay)
        m.add_command(label="     Quitar todo de la lista", command=self._quitar_rutas,
                      state="normal" if self._rutas else "disabled")
        try:
            m.tk_popup(ev.x_root, ev.y_root)
        finally:
            m.grab_release()
        return "break"

    def _set_rutas(self, campo, valor):
        """Pone campo=valor en todas las filas seleccionadas (+ / - y menu)."""
        sel = self._rutas_sel()
        if not sel or self._busy:
            return "break"
        for i in sel:
            self._rutas[i][campo] = valor
        self._pintar_rutas()
        self._tabla_rutas.selection_set([str(i) for i in sel])
        return "break"

    def _agregar_rutas_texto(self, texto, origen):
        """Agrega las carpetas de un texto (una por linea, con o sin comillas)
        y avisa las que no existen o ya estaban."""
        rutas = [l.strip().strip('"').strip() for l in texto.splitlines()]
        rutas = [os.path.normpath(r) for r in rutas if r]
        if not rutas:
            return
        validas = [r for r in rutas if os.path.isdir(r)]
        malas = [r for r in rutas if not os.path.isdir(r)]
        agregadas, ya = self._insertar_varias(validas)
        if malas or ya or (len(rutas) > 1 and agregadas):
            partes = []
            if agregadas:
                partes.append("%d carpeta(s) agregadas." % agregadas)
            if ya:
                partes.append("%d ya estaban en la lista." % ya)
            if malas:
                partes.append("%d no son carpetas existentes:\n  %s"
                              % (len(malas), "\n  ".join(malas[:8])
                                 + ("\n  …" if len(malas) > 8 else "")))
            (messagebox.showwarning if malas else messagebox.showinfo)(
                origen, "\n".join(partes))

    def _pegar_rutas(self, _ev=None):
        if self._busy:
            return "break"
        try:
            texto = self.clipboard_get()
        except tk.TclError:
            texto = ""
        if not texto.strip():
            messagebox.showinfo("Pegar", "El portapapeles no tiene rutas de carpetas.")
        else:
            self._agregar_rutas_texto(texto, "Pegar")
        return "break"

    def _escribir_ruta(self, _ev=None):
        if self._busy:
            return "break"
        d = ctk.CTkInputDialog(text="Ruta de la carpeta (podes pegarla):",
                               title="Escribir ruta")
        texto = d.get_input()
        if texto and texto.strip():
            self._agregar_rutas_texto(texto, "Escribir ruta")
        return "break"

    def _explorar_ruta(self, _ev=None):
        sel = self._rutas_sel()
        if sel:
            import subprocess
            p = self._rutas[sel[0]]["ruta"]
            if os.path.isdir(p):
                subprocess.Popen(["explorer", os.path.normpath(p)])
            else:
                messagebox.showwarning(APP_TITLE, "%s\n\nLa carpeta ya no existe." % p)
        return "break"

    # ==================================================================
    #  3) ANALIZAR
    # ==================================================================
    def _armar_analizar(self, raiz):
        raiz.columnconfigure(0, weight=1)
        marco = ctk.CTkFrame(raiz, fg_color=BG_SURFACE, corner_radius=8)
        marco.grid(row=0, column=0, sticky="ew", padx=12, pady=10)
        self._resumen = ctk.CTkLabel(marco, text="", font=("Consolas", 11),
                                     text_color=TEXT, anchor="w", justify="left")
        self._resumen.pack(fill="x", padx=14, pady=10)

        fila = ctk.CTkFrame(raiz, fg_color="transparent")
        fila.grid(row=1, column=0, pady=4)
        self._btn_analizar = ctk.CTkButton(
            fila, text="▶  Analizar ahora", font=("Segoe UI Semibold", 15),
            height=44, width=220, fg_color=SUCCESS, text_color=BG_BASE,
            hover_color="#8CCE87", command=self._analizar)
        self._btn_analizar.pack(side="left", padx=6)
        self._btn_cancelar = ctk.CTkButton(
            fila, text="Cancelar", font=FONT_BODY, height=44, width=120,
            fg_color=BG_OVERLAY, text_color=ERROR, hover_color="#3A2040",
            command=self._cancelar, state="disabled")
        self._btn_cancelar.pack(side="left", padx=6)
        # como DCP: "Ir a la pestaña de resultados al finalizar"
        self._auto_resultados = tk.BooleanVar(value=True)
        ctk.CTkCheckBox(fila, text="Ir a resultados al finalizar",
                        variable=self._auto_resultados, font=FONT_SMALL,
                        text_color=SUBTEXT, checkbox_width=18,
                        checkbox_height=18).pack(side="left", padx=14)

        self._armar_progreso(raiz)

        self._panel_fin = ctk.CTkFrame(raiz, fg_color="transparent")
        self._panel_fin.grid(row=4, column=0, pady=14)
        self._stats = ctk.CTkLabel(self._panel_fin, text="", font=("Consolas", 12),
                                   text_color=SUCCESS, justify="left")
        self._stats.pack()
        self._btn_ver = ctk.CTkButton(raiz, text="Ir a resultados  →", font=FONT_BODY,
                                      fg_color=ACCENT, text_color=BG_BASE,
                                      hover_color=ACCENT_HOV, state="disabled",
                                      command=lambda: self._ir("Duplicados"))
        self._btn_ver.grid(row=5, column=0)

    # ------------------------------------------------------------------
    #  panel de progreso (estilo Duplicate Cleaner): que etapa corre,
    #  porcentaje, velocidad, tiempos y archivo en curso. El hilo de
    #  trabajo solo PUBLICA su ultimo estado; un temporizador lo pinta,
    #  asi el reloj avanza aunque una etapa tarde en informar y nunca
    #  parece colgado.
    # ------------------------------------------------------------------
    def _armar_progreso(self, raiz):
        p = ctk.CTkFrame(raiz, fg_color=BG_SURFACE, corner_radius=8)
        p.grid(row=2, column=0, sticky="ew", padx=12, pady=(10, 4))
        p.columnconfigure(0, weight=1)

        cab = ctk.CTkFrame(p, fg_color="transparent")
        cab.grid(row=0, column=0, sticky="ew", padx=14, pady=(10, 2))
        cab.columnconfigure(0, weight=1)
        self._etapa = ctk.CTkLabel(cab, text="Listo para analizar.",
                                   font=FONT_TITLE, text_color=SUBTEXT, anchor="w")
        self._etapa.grid(row=0, column=0, sticky="ew")
        self._pct = ctk.CTkLabel(cab, text="", font=("Segoe UI Semibold", 20),
                                 text_color=ACCENT, anchor="e")
        self._pct.grid(row=0, column=1, sticky="e")

        self._barra = ctk.CTkProgressBar(p, height=12, corner_radius=6,
                                         progress_color=ACCENT, fg_color=BG_OVERLAY)
        self._barra.set(0)
        self._barra.grid(row=1, column=0, sticky="ew", padx=14, pady=(2, 4))

        det = ctk.CTkFrame(p, fg_color="transparent")
        det.grid(row=2, column=0, sticky="ew", padx=14)
        det.columnconfigure(0, weight=1)
        self._lbl_cuenta = ctk.CTkLabel(det, text="", font=FONT_SMALL,
                                        text_color=TEXT, anchor="w")
        self._lbl_cuenta.grid(row=0, column=0, sticky="ew")
        self._lbl_tiempo = ctk.CTkLabel(det, text="", font=FONT_MONO,
                                        text_color=SUBTEXT, anchor="e")
        self._lbl_tiempo.grid(row=0, column=1, sticky="e")

        self._lbl_archivo = ctk.CTkLabel(p, text="", font=("Consolas", 10),
                                         text_color=SUBTEXT, anchor="w")
        self._lbl_archivo.grid(row=3, column=0, sticky="ew", padx=14)

        tot = ctk.CTkFrame(p, fg_color="transparent")
        tot.grid(row=4, column=0, sticky="ew", padx=14, pady=(8, 2))
        tot.columnconfigure(1, weight=1)
        ctk.CTkLabel(tot, text="Progreso total", font=FONT_SMALL,
                     text_color=SUBTEXT).grid(row=0, column=0, padx=(0, 10))
        self._barra_total = ctk.CTkProgressBar(tot, height=6, corner_radius=3,
                                               progress_color=SUCCESS,
                                               fg_color=BG_OVERLAY)
        self._barra_total.set(0)
        self._barra_total.grid(row=0, column=1, sticky="ew")
        self._lbl_total = ctk.CTkLabel(tot, text="", font=FONT_MONO, width=52,
                                       text_color=SUBTEXT, anchor="e")
        self._lbl_total.grid(row=0, column=2, padx=(10, 0))

        self._marco_pasos = ctk.CTkFrame(p, fg_color="transparent")
        self._marco_pasos.grid(row=5, column=0, sticky="ew", padx=14, pady=(4, 2))
        self._paso_lbls = []

        self._lbl_msg = ctk.CTkLabel(p, text="", font=FONT_SMALL,
                                     text_color=SUBTEXT, anchor="w", justify="left")
        self._lbl_msg.grid(row=6, column=0, sticky="ew", padx=14, pady=(2, 10))

        self._prog_job = None
        self._prog_indet = False
        self._prog_reset()

    def _prog_reset(self):
        self._prog = None                 # ultimo estado publicado por el hilo
        self._prog_msgs = collections.deque(maxlen=3)
        self._prog_t0 = time.time()
        self._prog_clave = None           # (paso, etapa) que se esta pintando
        self._prog_paso_t0 = self._prog_t0
        self._prog_muestras = collections.deque()   # (t, hecho) ultimos 30 s
        self._prog_duracion = {}          # paso terminado -> segundos
        self._prog_cuentas = {}           # paso -> (hecho, total) ultimo visto

    @staticmethod
    def _cfg(w, **kw):
        """configure() solo si algo cambio (evita parpadeo al repintar)."""
        previo = getattr(w, "_ultimo_cfg", None)
        if previo != kw:
            w._ultimo_cfg = kw
            w.configure(**kw)

    @staticmethod
    def _hms(seg):
        seg = int(max(0, seg))
        return "%02d:%02d:%02d" % (seg // 3600, seg % 3600 // 60, seg % 60)

    @staticmethod
    def _miles(n):
        return ("%d" % n) if n < 1000 else "{:,}".format(int(n)).replace(",", ".")

    def _prog_set_indet(self, indet):
        if indet == self._prog_indet:
            return
        self._prog_indet = indet
        if indet:
            self._barra.configure(mode="indeterminate")
            self._barra.start()
        else:
            self._barra.stop()
            self._barra.configure(mode="determinate")

    def _prog_pintar_pasos(self, pasos, actual, frac, todos_listos=False):
        """Una fila por etapa, como la lista de Duplicate Cleaner:
        nombre · barra propia · 'hechos / total' (y lo que tardo)."""
        if len(self._paso_lbls) != len(pasos or ()):
            for w in self._marco_pasos.winfo_children():
                w.destroy()
            self._paso_lbls = []
            self._marco_pasos.columnconfigure(1, weight=1)
            for i in range(len(pasos or ())):
                nom = ctk.CTkLabel(self._marco_pasos, text="", font=FONT_SMALL,
                                   anchor="w", height=20, width=300)
                nom.grid(row=i, column=0, sticky="w")
                bar = ctk.CTkProgressBar(self._marco_pasos, height=5,
                                         corner_radius=2, fg_color=BG_OVERLAY,
                                         progress_color=ACCENT)
                bar.set(0)
                bar.grid(row=i, column=1, sticky="ew", padx=10)
                cnt = ctk.CTkLabel(self._marco_pasos, text="", font=FONT_MONO,
                                   anchor="e", height=20, width=250)
                cnt.grid(row=i, column=2, sticky="e")
                self._paso_lbls.append((nom, bar, cnt))
        for i, nombre in enumerate(pasos or ()):
            nom, bar, cnt = self._paso_lbls[i]
            hecho, total = self._prog_cuentas.get(i, (0, 0))
            if todos_listos or i < actual:
                dur = self._prog_duracion.get(i)
                n = total or hecho
                txt = ("%s   " % self._miles(n) if n else "") + \
                      (self._hms(dur) if dur is not None else "")
                marca, color, valor, cbar = "✓", SUCCESS, 1.0, "#5E8F6B"
            elif i == actual:
                txt = ("%s / %s" % (self._miles(hecho), self._miles(total))) \
                    if total else (self._miles(hecho) if hecho else "en curso…")
                marca, color, valor, cbar = "▶", ACCENT, frac or 0.0, ACCENT
            else:
                txt, marca, color, valor, cbar = "", "·", SUBTEXT, 0.0, ACCENT
            self._cfg(nom, text=" %s  %s" % (marca, nombre), text_color=color)
            self._cfg(cnt, text=txt, text_color=color)
            if getattr(bar, "_ultimo_valor", None) != (valor, cbar):
                bar._ultimo_valor = (valor, cbar)
                bar.configure(progress_color=cbar)
                bar.set(valor)

    def _prog_pintar_msgs(self):
        colores = {"info": SUBTEXT, "success": SUCCESS, "warning": WARNING,
                   "error": ERROR, "debug": SUBTEXT}
        msgs = list(self._prog_msgs)
        if msgs:
            self._cfg(self._lbl_msg, text="\n".join(m for _n, m in msgs),
                      text_color=colores.get(msgs[-1][0], SUBTEXT))

    def _prog_pintar(self):
        ahora = time.time()
        self._prog_pintar_msgs()
        st = self._prog
        self._cfg(self._lbl_tiempo,
                  text="Transcurrido %s" % self._hms(ahora - self._prog_t0))
        if st is None:
            self._cfg(self._etapa, text="Iniciando…", text_color=TEXT)
            self._cfg(self._pct, text="")
            self._prog_set_indet(True)
            return
        hecho, total, etapa, paso, pasos, detalle, dups = st

        clave = (paso, etapa)
        if clave != self._prog_clave:       # cambio de etapa
            if self._prog_clave is not None and self._prog_clave[0] is not None:
                self._prog_duracion[self._prog_clave[0]] = ahora - self._prog_paso_t0
            self._prog_clave = clave
            self._prog_paso_t0 = ahora
            self._prog_muestras.clear()
        if paso is not None and (hecho or total):
            self._prog_cuentas[paso] = (hecho, total)
        m = self._prog_muestras
        m.append((ahora, hecho))
        while len(m) > 2 and ahora - m[0][0] > 30:
            m.popleft()

        titulo = etapa if not pasos else \
            "Etapa %d de %d  ·  %s" % (paso + 1, len(pasos), etapa)
        self._cfg(self._etapa, text=titulo, text_color=TEXT)

        frac = None
        restante = ""
        if total:
            frac = min(1.0, hecho / total)
            self._prog_set_indet(False)
            self._barra.set(frac)
            self._cfg(self._pct, text="%.1f %%" % (frac * 100))
            cuenta = "%s de %s" % (self._miles(hecho), self._miles(total))
            dt = m[-1][0] - m[0][0]
            vel = (m[-1][1] - m[0][1]) / dt if dt >= 2 else 0
            if vel > 0:
                cuenta += "   ·   %s /s" % (self._miles(vel) if vel >= 10
                                            else "%.1f" % vel)
                restante = "   ·   Restante ~%s" % self._hms((total - hecho) / vel)
            elif hecho < total:
                restante = "   ·   Restante: calculando…"
        else:
            self._prog_set_indet(True)
            self._cfg(self._pct, text="")
            cuenta = ("%s encontrados" % self._miles(hecho)) if hecho \
                else "Trabajando…"
        if dups is not None:
            cuenta += "   ·   Coincidencias confirmadas: %s" % self._miles(dups)
        self._cfg(self._lbl_cuenta, text=cuenta)
        self._cfg(self._lbl_tiempo, text="Transcurrido %s%s"
                  % (self._hms(ahora - self._prog_t0), restante))

        if detalle and len(detalle) > 140:
            detalle = detalle[:60] + " … " + detalle[-76:]
        self._cfg(self._lbl_archivo, text=detalle or "")

        if pasos:
            ft = (paso + (frac or 0.0)) / len(pasos)
            self._barra_total.set(ft)
            self._cfg(self._lbl_total, text="%d %%" % (ft * 100))
        self._prog_pintar_pasos(pasos, paso, frac)

    def _prog_tick(self):
        self._prog_job = None
        if not self._busy:
            return
        self._prog_pintar()
        self._prog_job = self.after(150, self._prog_tick)

    def _prog_fin(self, texto, color, completo):
        """Deja el panel en su estado final tras un analisis."""
        ahora = time.time()
        self._prog_set_indet(False)
        st = self._prog
        if completo:
            pasos = st[4] if st else None
            if self._prog_clave is not None and self._prog_clave[0] is not None:
                self._prog_duracion.setdefault(self._prog_clave[0],
                                               ahora - self._prog_paso_t0)
            self._barra.set(1)
            self._barra_total.set(1)
            self._cfg(self._pct, text="100 %")
            self._cfg(self._lbl_total, text="100 %")
            self._cfg(self._lbl_archivo, text="")
            self._cfg(self._lbl_cuenta, text="")
            self._prog_pintar_pasos(pasos, len(pasos or ()), None, True)
        self._cfg(self._etapa, text=texto, text_color=color)
        self._cfg(self._lbl_tiempo,
                  text="Tiempo total %s" % self._hms(ahora - self._prog_t0))

    def _pintar_resumen_final(self, res, segundos):
        for w in self._panel_fin.winfo_children():
            w.destroy()
        ndup = sum(len(g) - 1 for g in res["groups"])
        waste = sum(sum(r.size for r in g if r is not k)
                    for g, k in zip(res["groups"], res["keepers"]))
        total_bytes = res.get("total_bytes", 0)

        # mini-log por tipo de archivo: "webp: 980 (95.2 MB)  jpg: 15 ..."
        desglose = ""
        orden = sorted((res.get("ext_stats") or {}).items(),
                       key=lambda kv: -kv[1][0])
        if orden:
            partes = ["%s: %d (%s)" % (ext, n, imgdupe.human(peso))
                      for ext, (n, peso) in orden]
            lineas = ["   ".join(partes[i:i + 4]) for i in range(0, len(partes), 4)]
            desglose = "\n" + "\n".join("      " + l for l in lineas)

        self._stats = ctk.CTkLabel(
            self._panel_fin, font=("Consolas", 12), text_color=SUCCESS,
            justify="left",
            text=("Analisis terminado en %.1f s\n\n"
                  "  %d archivos analizados  (%s)%s\n"
                  "  %d grupos de duplicados\n"
                  "  %d archivos duplicados\n"
                  "  %s recuperables\n"
                  "  %d ilegibles"
                  % (segundos, res["total"], imgdupe.human(total_bytes),
                     desglose, len(res["groups"]), ndup,
                     imgdupe.human(waste), len(res["bad"]))))
        self._stats.pack(pady=4)

    def _refrescar_resumen(self):
        roots = [r["ruta"] for r in self._rutas if r["incluido"]]
        detalle = {
            "Regular": ("contenido exacto, %s" % self._hash_metodo.get())
                       if self._metodo_regular.get() == "sha"
                       else "rapido por atributos",
            "Imagen": "%s%s" % (self._nivel_imagen.get(),
                                "  + girado/volteado" if self._rotaciones.get() else ""),
            "Audio": self._alcance_audio.get(),
            "Video": self._metodo_video.get(),
        }[self._modo]
        n_exc = sum(1 for r in self._rutas if not r["incluido"])
        n_prot = sum(1 for r in self._rutas if r["incluido"] and r["protegido"])
        # con muchas carpetas el resumen empujaba todo hacia abajo:
        # se listan las primeras y el resto se resume en una linea
        MAX_RUTAS = 4
        visibles = roots[:MAX_RUTAS]
        if len(roots) > MAX_RUTAS:
            visibles.append("... y %d carpeta(s) mas (ver 2 · Ubicacion)"
                            % (len(roots) - MAX_RUTAS))
        self._resumen.configure(text=(
            "Modo        : %s  (%s)\n"
            "Incluidas   : %s\n"
            "Excluidas   : %d ruta(s)      Protegidas: %d ruta(s)\n"
            "Conservar   : %s"
            % (self._modo, detalle,
               "\n              ".join(visibles) if visibles
               else "(ninguna: agrega en Ubicacion)",
               n_exc, n_prot, self._preferencia.get())))

    def _cancelar(self):
        self._cancel.set()
        self._btn_cancelar.configure(state="disabled", text="Cancelando…")

    def _set_busy(self, busy):
        self._busy = busy
        estado = "disabled" if busy else "normal"
        for w in self._lockable:
            try:
                w.configure(state=estado)
            except Exception:
                pass
        self._btn_analizar.configure(state=estado)
        self._btn_cancelar.configure(state="normal" if busy else "disabled",
                                     text="Cancelar")
        if self._prog_job is not None:
            self.after_cancel(self._prog_job)
            self._prog_job = None
        if busy:
            self._prog_reset()
            self._prog_tick()
        else:
            if self._prog is not None:
                self._prog_pintar()         # ultimo estado + mensajes
            else:
                self._prog_pintar_msgs()
            self._prog_set_indet(False)

    def _log(self, nivel, msg):
        # puede llamarse desde el hilo de trabajo: solo se encola; lo
        # pinta el temporizador (o de inmediato si no hay nada corriendo)
        self._prog_msgs.append((nivel, msg.strip()))
        if not self._busy:
            self.after(0, self._prog_pintar_msgs)

    def _progreso(self, hecho, total, etapa, paso=None, pasos=None,
                  detalle="", dups=None):
        # llamado desde el hilo de trabajo: publica el estado y nada mas
        self._prog = (hecho, total, etapa, paso, pasos, detalle, dups)

    def _analizar(self):
        incluidas = [r for r in self._rutas if r["incluido"]]
        roots = [r["ruta"] for r in incluidas]
        if not roots:
            messagebox.showinfo(APP_TITLE, "Agrega al menos una ruta Incluida en "
                                           "'2 · Ubicacion'.")
            return
        excludes = [r["ruta"] for r in self._rutas if not r["incluido"]]
        self._dirs_protegidos = [os.path.normcase(r["ruta"])
                                 for r in incluidas if r["protegido"]]
        rutas_rec = [(r["ruta"], r["sub"]) for r in incluidas]

        def kb(var):
            try:
                return max(0, int(float(var.get().replace(",", ".")))) * 1024
            except ValueError:
                return 0

        exts_txt = self._f_exts.get().strip()
        filtros = {
            "exts": {"." + e.strip().lower().lstrip(".")
                     for e in exts_txt.split(",") if e.strip()} or None,
            "min_bytes": kb(self._f_min),
            "max_bytes": kb(self._f_max) or None,
        }
        opciones = {
            "mismo_nombre": self._op_nombre.get(),
            "misma_ext": self._op_ext.get(),
            "misma_fecha": self._op_fecha.get(),
            "ignorar_misma_carpeta": self._op_carpeta.get(),
        }
        cfg = {
            "roots": roots,
            "rutas": rutas_rec,          # (ruta, subcarpetas) por fila
            "recursive": True,
            "keep": _PREFERENCIAS[self._preferencia.get()],
            "prefer": "",
            "excludes": excludes,
            "filtros": filtros,
        }
        modo = self._modo
        if modo == "Imagen":
            import re
            cfg.update(precision=_NIVEL_IMAGEN[self._nivel_imagen.get()],
                       rotations=self._rotaciones.get(), min_bytes=2048,
                       excludes=[re.escape(e) for e in excludes])
            funcion = engine.buscar
        elif modo == "Regular":
            mapa_hash = {"Byte-a-Byte": "byte", "SHA-256": "sha256",
                         "MD5": "md5", "SHA-1": "sha1", "SHA-512": "sha512",
                         "Blake2b": "blake2b", "CRC32": "crc32"}
            cfg.update(metodo_regular=self._metodo_regular.get(),
                       hash_metodo=mapa_hash[self._hash_metodo.get()])
            funcion = engine.buscar_regular
        elif modo == "Audio":
            cfg.update(audio_segundos=_ALCANCE_AUDIO[self._alcance_audio.get()])
            funcion = engine.buscar_audio
        else:
            cfg.update(video_metodo=_METODO_VIDEO[self._metodo_video.get()])
            funcion = engine.buscar_video

        self._cancel.clear()
        self._set_busy(True)
        self._barra.set(0)
        for w in self._panel_fin.winfo_children():
            w.destroy()
        self._stats = ctk.CTkLabel(self._panel_fin, text="",
                                   font=("Consolas", 12), text_color=SUCCESS)
        self._stats.pack()
        self._btn_ver.configure(state="disabled")
        self._resultado = None
        self._marcas = set()

        def trabajo():
            t0 = time.time()
            error = None
            try:
                res = funcion(cfg, self._log, self._progreso, self._cancel)
                if res is not None:
                    res = engine.refinar(res, opciones, cfg["keep"])
            except Exception as e:
                error = "%s: %s" % (type(e).__name__, e)
                res = None
            def fin():
                self._set_busy(False)
                self._resultado = res
                if error:
                    self._prog_fin("Error inesperado: " + error, ERROR, False)
                    return
                if res is None:
                    self._prog_fin("Cancelado.", WARNING, False)
                    return
                self._prog_fin("Analisis terminado.", SUCCESS, True)
                self._pintar_resumen_final(res, time.time() - t0)
                # siempre activo tras un analisis: con 0 duplicados
                # parecia un boton muerto (resultados muestra
                # "Sin resultados" perfectamente)
                self._btn_ver.configure(state="normal")
                self._pintar_resultados()
                self._actualizar_nav()
                # como DCP: con la casilla marcada salta a resultados (donde
                # esta el Asistente de Seleccion); si no, se queda en el
                # resumen y se va con "Ir a resultados"
                if self._auto_resultados.get() and res["groups"]:
                    self._ir("Duplicados")
            self.after(0, fin)

        threading.Thread(target=trabajo, daemon=True).start()

    # ==================================================================
    #  4) RESULTADOS (marcado estilo DCP)
    # ==================================================================
    def _armar_resultados(self, raiz):
        self._ui = self._ui_cargar()
        self._marcas_previas = None     # para "Deshacer la ultima seleccion"
        self._dock_wrap = []            # etiquetas que se re-ajustan al ancho
        self._dock_activo = None
        self._esc = esc = ctk.ScalingTracker.get_window_scaling(self)
        raiz.columnconfigure(1, weight=1)
        raiz.rowconfigure(1, weight=1)

        # --- barra superior (como DCP): titulo + conmutador + contador ---
        barra = ctk.CTkFrame(raiz, fg_color="transparent")
        barra.grid(row=0, column=0, columnspan=2, sticky="ew", padx=12, pady=(6, 0))
        ctk.CTkLabel(barra, text="Archivos duplicados", font=FONT_TITLE,
                     text_color=ACCENT).pack(side="left", padx=(2, 12))
        self._btn_asistente = ctk.CTkButton(
            barra, text="Asistente de Seleccion", font=FONT_SMALL, width=10,
            fg_color=BG_OVERLAY, text_color=TEXT, hover_color=BG_INPUT,
            command=lambda: self._dock_mostrar("asistente"))
        self._btn_asistente.pack(side="left")
        self._contador = ctk.CTkLabel(barra, text="0 archivo(s) marcado(s)",
                                      font=FONT_SMALL, text_color=SUBTEXT,
                                      anchor="w")
        self._contador.pack(side="left", fill="x", expand=True, padx=14)

        # --- tira de iconos: clic muestra el panel, otro clic lo oculta ---
        tira = ctk.CTkFrame(raiz, fg_color=BG_SURFACE, corner_radius=8)
        tira.grid(row=1, column=0, sticky="ns", padx=(12, 4), pady=(6, 4))
        self._dock_btns = {}
        for nombre, icono in (("asistente", "☑"), ("preview", "▣")):
            b = ctk.CTkButton(tira, text=icono, width=34, height=34,
                              font=("Segoe UI Symbol", 16),
                              fg_color="transparent", text_color=TEXT,
                              hover_color=BG_OVERLAY,
                              command=lambda n=nombre: self._dock_mostrar(n))
            b.pack(padx=4, pady=(6, 0))
            self._dock_btns[nombre] = b

        # --- panel acoplado | lista, con divisor arrastrable ---
        self._paned = tk.PanedWindow(raiz, orient="horizontal", bg=BG_BASE, bd=0,
                                     sashwidth=max(4, round(6 * esc)),
                                     sashrelief="flat",
                                     sashcursor="sb_h_double_arrow",
                                     opaqueresize=True)
        self._paned.grid(row=1, column=1, sticky="nsew", padx=(0, 12), pady=(6, 4))
        self._paned.bind("<ButtonRelease-1>", self._dock_al_soltar)

        self._dock = ctk.CTkFrame(self._paned, fg_color=BG_SURFACE, corner_radius=8)
        self._dock.bind("<Configure>", self._dock_al_redimensionar)
        cab = ctk.CTkFrame(self._dock, fg_color="transparent")
        cab.pack(fill="x", padx=8, pady=(8, 2))
        self._dock_titulo = ctk.CTkLabel(cab, text="", font=FONT_TITLE,
                                         text_color=ACCENT, anchor="w")
        self._dock_titulo.pack(side="left", fill="x", expand=True, padx=(4, 0))
        ctk.CTkButton(cab, text="✕", width=26, height=24, font=FONT_SMALL,
                      fg_color="transparent", text_color=SUBTEXT,
                      hover_color=BG_OVERLAY,
                      command=self._dock_ocultar).pack(side="right")

        # --- Asistente de Seleccion (secciones plegables) ---
        asis = ctk.CTkScrollableFrame(self._dock, fg_color="transparent")
        self._dock_cuerpos = {"asistente": asis}

        sec = self._seccion(asis, "grupo", "Seleccionar por grupo")
        self._alcance_grupo = tk.StringVar(value=_ALCANCES[0])
        ctk.CTkOptionMenu(
            sec, values=_ALCANCES, variable=self._alcance_grupo,
            font=FONT_SMALL, fg_color=BG_INPUT, button_color=BG_OVERLAY,
            button_hover_color=ACCENT, dropdown_fg_color=BG_INPUT, text_color=TEXT,
            dynamic_resizing=False).pack(fill="x", padx=8, pady=(4, 6))
        self._dock_nota(sec, "Marcar preferentemente, cuando sea posible "
                             "(por orden de preferencia):")
        self._reglas_caja = ctk.CTkFrame(sec, fg_color="transparent")
        self._reglas_caja.pack(fill="x", padx=4)
        self._reglas_armar()
        ctk.CTkButton(sec, text="Restablecer", font=("Segoe UI", 10), width=10,
                      height=22, fg_color=BG_OVERLAY, text_color=TEXT,
                      hover_color=BG_INPUT,
                      command=self._reglas_restablecer).pack(anchor="e", padx=8,
                                                             pady=(2, 4))
        self._dock_nota(sec, "Sin reglas activas se conserva segun la "
                             "preferencia elegida en Criterios.")
        self._dejar_marcas = tk.BooleanVar(value=False)
        ctk.CTkCheckBox(sec, text="Dejar marcas existentes sin cambios",
                        variable=self._dejar_marcas, font=FONT_SMALL,
                        text_color=TEXT, fg_color=ACCENT, hover_color=ACCENT,
                        checkmark_color=BG_BASE, checkbox_width=18,
                        checkbox_height=18).pack(anchor="w", padx=8, pady=(4, 4))
        ctk.CTkButton(sec, text="Seleccionar por grupo",
                      font=FONT_SMALL, fg_color=ACCENT, text_color=BG_BASE,
                      hover_color=ACCENT_HOV,
                      command=self._marcar_por_grupo).pack(fill="x", padx=8, pady=4)

        sec = self._seccion(asis, "texto", "Seleccionar por patron de texto")
        self._patron = tk.StringVar()
        ctk.CTkEntry(sec, textvariable=self._patron, font=FONT_SMALL,
                     fg_color=BG_INPUT, border_color=BG_OVERLAY,
                     placeholder_text="ej: copia",
                     text_color=TEXT).pack(fill="x", padx=8, pady=(4, 0))
        ctk.CTkButton(sec, text="Marcar los que lo contengan", font=FONT_SMALL,
                      fg_color=BG_OVERLAY, text_color=TEXT, hover_color=BG_INPUT,
                      command=self._marcar_por_texto).pack(fill="x", padx=8, pady=4)

        sec = self._seccion(asis, "ubicacion", "Seleccionar por ubicacion")
        self._carpeta_sel = tk.StringVar(value="")
        self._menu_carpetas = ctk.CTkOptionMenu(
            sec, values=["(sin resultados)"], variable=self._carpeta_sel,
            font=("Segoe UI", 10), fg_color=BG_INPUT, button_color=BG_OVERLAY,
            button_hover_color=ACCENT, dropdown_fg_color=BG_INPUT, text_color=TEXT,
            dynamic_resizing=False)
        self._menu_carpetas.pack(fill="x", padx=8, pady=(4, 0))
        ctk.CTkButton(sec, text="Marcar todo lo de esa carpeta", font=FONT_SMALL,
                      fg_color=BG_OVERLAY, text_color=TEXT, hover_color=BG_INPUT,
                      command=self._marcar_por_carpeta).pack(fill="x", padx=8, pady=4)

        # siempre visibles, debajo de las secciones
        ctk.CTkFrame(asis, fg_color=BG_OVERLAY, height=2).pack(fill="x", padx=6,
                                                               pady=(10, 6))
        for texto, cmd in (
                ("Deshacer la ultima seleccion", self._deshacer_seleccion),
                ("Desmarcar todo", self._desmarcar_todo),
                ("Invertir marcas de seleccion", self._invertir_marcas)):
            ctk.CTkButton(asis, text=texto, font=FONT_SMALL,
                          fg_color=BG_OVERLAY, text_color=TEXT, hover_color=BG_INPUT,
                          command=cmd).pack(fill="x", padx=8, pady=2)
        # proteccion opcional: con ella activa nunca queda un grupo con
        # todos sus archivos marcados; desactivada se puede marcar (y
        # borrar) el grupo completo
        self._proteger_grupo = tk.BooleanVar(value=True)
        ctk.CTkCheckBox(asis, text="Dejar siempre 1 archivo por grupo",
                        variable=self._proteger_grupo, font=FONT_SMALL,
                        text_color=SUCCESS, fg_color=ACCENT, hover_color=ACCENT,
                        checkmark_color=BG_BASE, checkbox_width=18,
                        checkbox_height=18,
                        command=self._al_cambiar_proteccion).pack(
                            anchor="w", padx=8, pady=(10, 2))
        self._dock_nota(asis, "Desmarcalo para poder marcar y eliminar un "
                              "grupo completo.")
        self._dock_nota(asis, "Clic en ☐/☒ marca · Espacio marca · "
                              "Doble clic abre el archivo", pady=(8, 8))

        # --- arbol ---
        st = ttk.Style(self)
        st.theme_use("clam")
        st.configure("Dup.Treeview", background=BG_SURFACE, fieldbackground=BG_SURFACE,
                     foreground=TEXT, rowheight=24, borderwidth=0,
                     font=("Segoe UI", 10))
        st.configure("Dup.Treeview.Heading", background=BG_OVERLAY,
                     foreground=TEXT, borderwidth=0,
                     font=("Segoe UI", 10, "bold"))
        st.map("Dup.Treeview", background=[("selected", BG_OVERLAY)],
               foreground=[("selected", TEXT)])

        cont = ctk.CTkFrame(self._paned, fg_color=BG_SURFACE, corner_radius=8)
        self._paned_lista = cont
        cont.columnconfigure(0, weight=1)
        cont.rowconfigure(0, weight=1)
        cols = ("carpeta", "peso", "fecha", "detalle")
        self._tree = ttk.Treeview(cont, columns=cols, show="tree headings",
                                  selectmode="browse", style="Dup.Treeview")
        for cid, texto, ancho, alin in (
                # anchos base chicos: las columnas elasticas crecen solas, pero
                # ttk no las encoge si la lista nace mas angosta que la suma
                ("#0", "Archivo (☐ = clic para marcar)", 220, "w"),
                ("carpeta", "Carpeta", 150, "w"), ("peso", "Peso", 80, "e"),
                ("fecha", "Fecha", 90, "center"), ("detalle", "Detalle", 100, "center")):
            self._tree.heading(cid, text=texto)
            self._tree.column(cid, width=ancho, anchor=alin,
                              stretch=(cid in ("#0", "carpeta")))
        vs = ttk.Scrollbar(cont, orient="vertical", command=self._tree.yview)
        hs = ttk.Scrollbar(cont, orient="horizontal", command=self._tree.xview)
        self._tree.configure(yscrollcommand=vs.set, xscrollcommand=hs.set)
        self._tree.grid(row=0, column=0, sticky="nsew", padx=(2, 0), pady=2)
        vs.grid(row=0, column=1, sticky="ns")
        hs.grid(row=1, column=0, sticky="ew", padx=(2, 0))
        self._tree.tag_configure("grupo", foreground=ACCENT)
        self._tree.tag_configure("normal", foreground=TEXT)
        self._tree.tag_configure("protegido", foreground=SUCCESS)
        self._tree.tag_configure("marcado", foreground=WARNING,
                                 font=("Segoe UI", 10, "overstrike"))
        self._tree.bind("<Button-1>", self._click_tree)
        self._tree.bind("<space>", self._toggle_seleccion)
        self._tree.bind("<Double-Button-1>", self._abrir_seleccion)
        self._tree.bind("<Return>", self._abrir_seleccion)
        self._tree.bind("<F4>", self._abrir_visor)
        self.bind("<F4>", self._abrir_visor)
        self._tree.bind("<Button-3>", self._menu_resultados)
        self._tree.bind("<Delete>", self._eliminar_seleccionado)
        self._tree.bind("<Shift-Delete>", self._quitar_seleccion)
        self._tree.bind("<Control-Delete>", self._quitar_marcados)
        self._tree.bind("<F2>", self._renombrar_seleccion)
        self._tree.bind("<F5>", self._actualizar_lista)
        self._tree.bind("<Control-Return>", self._mostrar_en_explorador)
        self._tree.bind("<Control-p>", self._propiedades)
        self._tree.bind("<<TreeviewSelect>>", self._al_seleccionar)

        # --- vista previa: segundo contenido del panel acoplado ---
        panel = ctk.CTkFrame(self._dock, fg_color="transparent")
        self._dock_cuerpos["preview"] = panel
        self._prev_rec = None           # (gi, rec) que se esta mostrando
        self._prev_img = None           # PIL del archivo mostrado
        self._prev_foto = None
        self._prev_job = None
        self._prev_tarjetas = []        # [(rec, frame)] del modo comparar
        self._prev_zoom = 1.0
        # dos modos: imagen unica grande / comparar todo el grupo
        modos = ctk.CTkFrame(panel, fg_color="transparent")
        modos.pack(fill="x", padx=8, pady=(0, 4))
        self._prev_btns = {}
        for clave, texto in (("imagen", "Imagen"), ("grupo", "Comparar grupo")):
            b = ctk.CTkButton(modos, text=texto, font=FONT_SMALL, width=10, height=24,
                              fg_color=BG_OVERLAY, text_color=TEXT,
                              hover_color=BG_INPUT,
                              command=lambda c=clave: self._preview_modo(c))
            b.pack(side="left", padx=(0, 4))
            self._prev_btns[clave] = b
        ctk.CTkButton(modos, text="F4", font=FONT_SMALL, width=30, height=24,
                      fg_color=BG_OVERLAY, text_color=ACCENT, hover_color=BG_INPUT,
                      command=self._abrir_visor).pack(side="right")

        # modo "imagen": lienzo que llena el panel + zoom + datos
        self._prev_uno = ctk.CTkFrame(panel, fg_color="transparent")
        self._preview_meta = ctk.CTkLabel(self._prev_uno, text="",
                                          font=("Consolas", 10), text_color=SUBTEXT,
                                          justify="left", anchor="w")
        self._preview_meta.pack(side="bottom", fill="x", padx=10, pady=(2, 6))
        self._dock_wrap.append(self._preview_meta)
        fz = ctk.CTkFrame(self._prev_uno, fg_color="transparent")
        fz.pack(side="bottom", fill="x", padx=8, pady=(4, 0))
        ctk.CTkLabel(fz, text="Zoom", font=("Segoe UI", 10),
                     text_color=SUBTEXT).pack(side="left", padx=(2, 6))
        self._prev_slider = ctk.CTkSlider(fz, from_=1, to=8, number_of_steps=28,
                                          height=14, progress_color=ACCENT,
                                          button_color=ACCENT,
                                          button_hover_color=ACCENT_HOV,
                                          command=self._preview_al_zoom)
        self._prev_slider.set(1)
        self._prev_slider.pack(side="left", fill="x", expand=True)
        self._preview = tk.Canvas(self._prev_uno, bg=BG_MANTLE, highlightthickness=0,
                                  width=10, height=10)
        self._preview.pack(fill="both", expand=True, padx=8)
        self._preview.bind("<Configure>", lambda _e: self._preview_programar())
        self._preview.bind("<Double-Button-1>", self._abrir_visor)

        # modo "grupo": una tarjeta por archivo del grupo
        self._prev_cmp = ctk.CTkScrollableFrame(panel, fg_color="transparent")
        self._preview_modo(self._ui["preview_modo"], guardar=False)

        self._paned.add(cont, minsize=round(300 * esc), stretch="always")
        if self._ui["visible"]:
            self._dock_mostrar(self._ui["panel"])
        else:
            self._dock_pintar_botones()

        # --- barra de acciones ---
        pie = ctk.CTkFrame(raiz, fg_color="transparent")
        pie.grid(row=2, column=0, columnspan=2, sticky="e", padx=12, pady=(0, 8))
        for col, (texto, cmd, fg, tcol) in enumerate((
                ("Previsualizar (F4)", self._abrir_visor, BG_OVERLAY, ACCENT),
                ("Eliminar (Papelera)…", self._eliminar, BG_OVERLAY, ERROR),
                ("Mover…", self._mover, ACCENT, BG_BASE),
                ("Renombrar…", self._renombrar, BG_OVERLAY, TEXT),
                ("CSV…", self._csv, BG_OVERLAY, TEXT),
                ("Informe HTML…", self._html, BG_OVERLAY, TEXT),
                ("Deshacer…", self._deshacer, BG_OVERLAY, TEXT)), start=1):
            ctk.CTkButton(pie, text=texto, font=FONT_SMALL, width=10,
                          fg_color=fg, text_color=tcol,
                          hover_color=ACCENT_HOV if fg == ACCENT else BG_INPUT,
                          command=cmd).grid(row=0, column=col, padx=3)

    # ------------------------------------------------------------------
    #  panel acoplado (Asistente / Vista previa), estilo DCP
    # ------------------------------------------------------------------
    def _ui_cargar(self):
        """Estado del panel (ancho, visible, secciones) guardado entre usos."""
        ui = {"ancho": 300, "visible": True, "panel": "asistente",
              "secciones": {"grupo": True, "texto": False, "ubicacion": False},
              "preview_modo": "imagen", "reglas": []}
        try:
            with open(_UI_JSON, encoding="utf-8") as f:
                d = json.load(f)
            if d.get("preview_modo") in ("imagen", "grupo"):
                ui["preview_modo"] = d["preview_modo"]
            if isinstance(d.get("reglas"), list):
                ui["reglas"] = [x for x in d["reglas"] if isinstance(x, dict)]
            ui["ancho"] = max(_DOCK_MIN, min(900, int(d.get("ancho", 300))))
            ui["visible"] = bool(d.get("visible", True))
            if d.get("panel") in ("asistente", "preview"):
                ui["panel"] = d["panel"]
            for k in ui["secciones"]:
                if k in d.get("secciones", {}):
                    ui["secciones"][k] = bool(d["secciones"][k])
        except Exception:
            pass                        # sin archivo o ilegible: valores base
        return ui

    def _ui_guardar(self):
        try:
            os.makedirs(os.path.dirname(_UI_JSON), exist_ok=True)
            with open(_UI_JSON, "w", encoding="utf-8") as f:
                json.dump(self._ui, f, indent=2)
        except Exception:
            pass                        # no poder guardar no es un error

    def _seccion(self, padre, clave, titulo):
        """Seccion plegable del asistente: devuelve el frame del contenido."""
        cab = ctk.CTkButton(padre, text="", font=FONT_BODY, anchor="w",
                            fg_color="transparent", text_color=TEXT,
                            hover_color=BG_OVERLAY)
        cab.pack(fill="x", padx=2, pady=(6, 0))
        cuerpo = ctk.CTkFrame(padre, fg_color="transparent")

        def pintar():
            abierta = self._ui["secciones"].get(clave, False)
            cab.configure(text=("▾  " if abierta else "▸  ") + titulo)
            if abierta:
                cuerpo.pack(fill="x", after=cab)
            else:
                cuerpo.pack_forget()

        def alternar():
            self._ui["secciones"][clave] = not self._ui["secciones"].get(clave, False)
            pintar()
            self._ui_guardar()

        cab.configure(command=alternar)
        pintar()
        return cuerpo

    def _dock_nota(self, padre, texto, pady=(0, 4)):
        lab = ctk.CTkLabel(padre, text=texto, font=("Segoe UI", 10),
                           text_color=SUBTEXT, justify="left", anchor="w",
                           wraplength=max(80, self._ui["ancho"] - 60))
        lab.pack(fill="x", padx=8, pady=pady)
        self._dock_wrap.append(lab)

    def _dock_visible(self):
        return str(self._dock) in [str(p) for p in self._paned.panes()]

    def _dock_mostrar(self, nombre):
        """Muestra el panel `nombre`; si ya era el visible, lo oculta."""
        if self._dock_visible() and self._dock_activo == nombre:
            self._dock_ocultar()
            return
        for cuerpo in self._dock_cuerpos.values():
            cuerpo.pack_forget()
        self._dock_cuerpos[nombre].pack(fill="both", expand=True, padx=2,
                                        pady=(0, 6))
        self._dock_titulo.configure(
            text="Asistente de Seleccion" if nombre == "asistente" else "Vista previa")
        self._dock_activo = nombre
        if not self._dock_visible():
            self._paned.add(self._dock, before=self._paned_lista,
                            minsize=round(_DOCK_MIN * self._esc),
                            width=round(self._ui["ancho"] * self._esc),
                            stretch="never")
        self._ui["visible"], self._ui["panel"] = True, nombre
        self._ui_guardar()
        self._dock_pintar_botones()
        if nombre == "preview":
            self.after(60, self._al_seleccionar)

    def _dock_ocultar(self):
        if self._dock_visible():
            self._paned.forget(self._dock)
        self._ui["visible"] = False
        self._ui_guardar()
        self._dock_pintar_botones()

    def _dock_pintar_botones(self):
        visible = self._dock_visible()
        for nombre, b in self._dock_btns.items():
            activo = visible and self._dock_activo == nombre
            b.configure(fg_color=ACCENT if activo else "transparent",
                        text_color=BG_BASE if activo else TEXT)
        activo = visible and self._dock_activo == "asistente"
        self._btn_asistente.configure(fg_color=ACCENT if activo else BG_OVERLAY,
                                      text_color=BG_BASE if activo else TEXT)

    def _dock_al_soltar(self, _ev=None):
        """Al soltar el divisor: recordar el ancho y reajustar la miniatura."""
        if not self._dock_visible():
            return
        ancho = round(self._dock.winfo_width() / self._esc)
        if ancho != self._ui["ancho"] and ancho >= 50:
            self._ui["ancho"] = ancho
            self._ui_guardar()
            if (self._dock_activo == "preview" and self._prev_rec
                    and self._ui["preview_modo"] == "grupo"):
                self._preview_pintar_grupo()    # cambian las columnas

    def _dock_al_redimensionar(self, ev):
        ancho = max(80, round(ev.width / self._esc) - 60)
        if abs(ancho - getattr(self, "_dock_wrap_px", 0)) < 6:
            return
        self._dock_wrap_px = ancho
        for lab in self._dock_wrap:
            lab.configure(wraplength=ancho)

    # ---- reglas de "Seleccionar por grupo" -----------------------------
    def _reglas_armar(self):
        """Crea una fila por regla (casilla, opcion, ▲▼) con el orden y los
        valores guardados en ui.json."""
        opciones = dict(_REGLAS)
        guardadas = {x.get("id"): x for x in self._ui["reglas"]}
        orden = [x.get("id") for x in self._ui["reglas"] if x.get("id") in opciones]
        orden += [rid for rid, _o in _REGLAS if rid not in orden]
        self._reglas_orden = orden
        self._reglas = {}
        for rid, ops in _REGLAS:
            g = guardadas.get(rid, {})
            v = {"on": tk.BooleanVar(value=bool(g.get("on", False))),
                 "op": tk.StringVar(value=g.get("op") if g.get("op") in ops else ops[0]),
                 "campo": tk.StringVar(value=g.get("campo")
                                       if g.get("campo") in _REGLA_CAMPOS
                                       else _REGLA_CAMPOS[0]),
                 "texto": tk.StringVar(value=str(g.get("texto", "")))}
            fila = ctk.CTkFrame(self._reglas_caja, fg_color="transparent")
            arriba = ctk.CTkFrame(fila, fg_color="transparent")
            arriba.pack(fill="x")
            ctk.CTkCheckBox(arriba, text="", width=20, variable=v["on"],
                            fg_color=ACCENT, hover_color=ACCENT,
                            checkmark_color=BG_BASE, checkbox_width=18,
                            checkbox_height=18,
                            command=self._reglas_guardar).pack(side="left", padx=(4, 0))
            for paso, flecha in ((1, "▼"), (-1, "▲")):
                ctk.CTkButton(arriba, text=flecha, width=22, height=22,
                              font=("Segoe UI", 9), fg_color=BG_OVERLAY,
                              text_color=TEXT, hover_color=BG_INPUT,
                              command=lambda r=rid, p=paso: self._reglas_mover(r, p)
                              ).pack(side="right", padx=(2, 0))

            def menu(padre, var, valores):
                return ctk.CTkOptionMenu(
                    padre, values=valores, variable=var, font=("Segoe UI", 10),
                    height=24, fg_color=BG_INPUT, button_color=BG_OVERLAY,
                    button_hover_color=ACCENT, dropdown_fg_color=BG_INPUT,
                    text_color=TEXT, dynamic_resizing=False,
                    command=lambda _v: self._reglas_guardar())

            if rid in ("alfa", "texto"):
                menu(arriba, v["campo"], _REGLA_CAMPOS).pack(
                    side="left", fill="x", expand=True, padx=(0, 2))
                abajo = ctk.CTkFrame(fila, fg_color="transparent")
                abajo.pack(fill="x", padx=(28, 50), pady=(2, 0))
                m = menu(abajo, v["op"], ops)
                m.configure(width=96)
                m.pack(side="left")
                if rid == "texto":
                    e = ctk.CTkEntry(abajo, textvariable=v["texto"],
                                     font=("Segoe UI", 10), height=24,
                                     fg_color=BG_INPUT, border_color=BG_OVERLAY,
                                     text_color=TEXT)
                    e.pack(side="left", fill="x", expand=True, padx=(4, 0))
                    e.bind("<FocusOut>", lambda _e: self._reglas_guardar())
            else:
                menu(arriba, v["op"], ops).pack(side="left", fill="x", expand=True,
                                                padx=(0, 2))
            v["fila"] = fila
            self._reglas[rid] = v
        self._reglas_pintar()

    def _reglas_pintar(self):
        for v in self._reglas.values():
            v["fila"].pack_forget()
        for rid in self._reglas_orden:
            self._reglas[rid]["fila"].pack(fill="x", pady=2)

    def _reglas_mover(self, rid, paso):
        i = self._reglas_orden.index(rid)
        j = i + paso
        if 0 <= j < len(self._reglas_orden):
            o = self._reglas_orden
            o[i], o[j] = o[j], o[i]
            self._reglas_pintar()
            self._reglas_guardar()

    def _reglas_guardar(self):
        self._ui["reglas"] = [
            {"id": rid, "on": bool(v["on"].get()), "op": v["op"].get(),
             "campo": v["campo"].get(), "texto": v["texto"].get()}
            for rid, v in ((r, self._reglas[r]) for r in self._reglas_orden)]
        self._ui_guardar()

    def _reglas_restablecer(self):
        self._reglas_orden = [rid for rid, _o in _REGLAS]
        for rid, ops in _REGLAS:
            v = self._reglas[rid]
            v["on"].set(False)
            v["op"].set(ops[0])
            v["campo"].set(_REGLA_CAMPOS[0])
            v["texto"].set("")
        self._reglas_pintar()
        self._reglas_guardar()

    def _regla_claves(self, rid, v, recs):
        """Una clave por archivo: el de clave MENOR es el que la regla
        prefiere marcar. None si la regla no aplica (texto vacio)."""
        ops = dict(_REGLAS)[rid]
        signo = 1 if v["op"].get() == ops[0] else -1
        if rid == "mod":
            base = [r.mtime_ns for r in recs]
        elif rid == "crea":
            base = []
            for r in recs:
                try:
                    base.append(os.path.getctime(r.path))
                except OSError:
                    base.append(0)
        elif rid == "tam":
            base = [r.size for r in recs]
        elif rid == "nombre":
            base = [-len(r.name) for r in recs]
        elif rid == "ruta":
            base = [-len(os.path.dirname(r.path)) for r in recs]
        else:
            campo = v["campo"].get()
            valores = [(r.name if campo == _REGLA_CAMPOS[0]
                        else os.path.dirname(r.path)).lower() for r in recs]
            if rid == "alfa":
                rango = {x: i for i, x in enumerate(sorted(set(valores)))}
                base = [rango[x] for x in valores]
            else:
                t = v["texto"].get().strip().lower()
                if not t:
                    return None
                base = [0 if t in x else 1 for x in valores]
        return [signo * b for b in base]

    def _elegir_por_reglas(self, grupo, keep_mode):
        """Archivo que se conserva: el que las reglas activas, en orden,
        menos prefieren marcar. Los empates (y el caso sin reglas) los
        decide la preferencia de Criterios."""
        cand = list(grupo)
        for rid in self._reglas_orden:
            v = self._reglas[rid]
            if len(cand) < 2:
                break
            if not v["on"].get():
                continue
            claves = self._regla_claves(rid, v, cand)
            if claves is None:
                continue
            ultimo = max(claves)
            cand = [r for r, c in zip(cand, claves) if c == ultimo]
        return imgdupe.pick_keeper(cand, keep_mode, None)

    def _guardar_marcas_previas(self):
        self._marcas_previas = set(self._marcas)

    def _deshacer_seleccion(self):
        """Vuelve a las marcas de antes de la ultima operacion masiva."""
        if self._marcas_previas is None or not self._resultado:
            return
        self._marcas, self._marcas_previas = self._marcas_previas, set(self._marcas)
        self._sanear_marcas()
        self._refrescar_todo()
        self._visor_refrescar()

    # ------------------------------------------------------------------
    #  pintado y marcado
    # ------------------------------------------------------------------
    def _pintar_resultados(self):
        self._tree.delete(*self._tree.get_children())
        self._iid_info = {}
        # la vista previa siempre arranca limpia: si no, queda mostrando
        # un archivo del analisis anterior (parece "cache" pero es UI)
        self._preview_limpiar()
        res = self._resultado
        v = getattr(self, "_visor", None)
        if v is not None and v.winfo_exists():
            if res and res["groups"]:
                self._visor_mostrar(min(self._visor_gi, len(res["groups"]) - 1))
            else:
                v.withdraw()
        if not res or not res["groups"]:
            self._contador.configure(text="Sin resultados.")
            self._menu_carpetas.configure(values=["(sin resultados)"])
            self._carpeta_sel.set("(sin resultados)")
            return
        for gi, g in enumerate(res["groups"]):
            recuperable = sum(r.size for r in g) - max(r.size for r in g)
            gid = "g%d" % gi
            self._tree.insert("", "end", iid=gid, open=(gi < 10), tags=("grupo",),
                              text="  Grupo %d  ·  %d archivos  ·  %s"
                              % (gi + 1, len(g), imgdupe.human(recuperable)))
            for r in g:
                iid = self._tree.insert(gid, "end", text="", values=(
                    os.path.dirname(r.path), imgdupe.human(r.size),
                    time.strftime("%Y-%m-%d", time.localtime(r.mtime)),
                    self._detalle_de(gi, r)))
                self._iid_info[iid] = (gi, r)
                self._refrescar_fila(iid)
        carpetas = sorted({os.path.dirname(r.path)
                           for g in res["groups"] for r in g})
        self._menu_carpetas.configure(values=carpetas or ["(sin resultados)"])
        if carpetas:
            self._carpeta_sel.set(carpetas[0])
        self._refrescar_contador()

    def _detalle_de(self, gi, r):
        res = self._resultado
        keep = res["keepers"][gi]
        s = res["scores"].get(imgdupe.skey(keep, r)) if res["scores"] else None
        if s:
            return "identico" if s[3] else "SSIM %.3f" % s[0]
        if getattr(r, "w", 0):
            return "%dx%d" % (r.w, r.h)
        return getattr(r, "extra", "")

    def _es_protegido(self, path):
        p = os.path.normcase(path)
        return any(p.startswith(d + os.sep) or os.path.dirname(p) == d
                   for d in self._dirs_protegidos)

    def _sanear_marcas(self):
        """Quita marcas de rutas protegidas y garantiza que ningun grupo
        quede con todos sus archivos marcados."""
        self._marcas = {p for p in self._marcas if not self._es_protegido(p)}
        self._proteger()

    def _refrescar_fila(self, iid):
        gi, r = self._iid_info[iid]
        if self._es_protegido(r.path):
            self._tree.item(iid, text="🛡  " + r.name, tags=("protegido",))
            return
        marcado = r.path in self._marcas
        self._tree.item(iid, text=("☒  " if marcado else "☐  ") + r.name,
                        tags=("marcado" if marcado else "normal",))

    def _refrescar_todo(self):
        for iid in self._iid_info:
            self._refrescar_fila(iid)
        self._refrescar_contador()
        self._preview_bordes()

    def _refrescar_contador(self):
        peso = sum(r.size for _gi, r in self._iid_info.values()
                   if r.path in self._marcas)
        if self._marcas:
            texto = "%d archivo(s) marcado(s) para eliminar  (%s)" % (
                len(self._marcas), imgdupe.human(peso))
        else:
            texto = "No hay archivos marcados para eliminar."
        self._contador.configure(text=texto,
                                 text_color=WARNING if self._marcas else SUBTEXT)

    def _proteger(self):
        """Nunca dejar un grupo con todos sus archivos marcados: se
        desmarca el preferido segun la regla elegida."""
        res = self._resultado
        if not res or not self._proteger_grupo.get():
            return
        keep_mode = _PREFERENCIAS[self._preferencia.get()]
        for g in res["groups"]:
            if all(r.path in self._marcas for r in g):
                mantener = imgdupe.pick_keeper(g, keep_mode, None)
                self._marcas.discard(mantener.path)

    def _al_cambiar_proteccion(self):
        """Al reactivar la proteccion se corrigen las marcas existentes."""
        if self._proteger_grupo.get() and self._resultado:
            self._sanear_marcas()
            self._refrescar_todo()

    def _marcar_por_grupo(self):
        if not self._resultado:
            return
        self._guardar_marcas_previas()
        keep_mode = _PREFERENCIAS[self._preferencia.get()]
        respetar = self._dejar_marcas.get()
        todos = self._alcance_grupo.get() == _ALCANCES[1]
        self._reglas_guardar()          # por si quedo texto sin confirmar
        for g in self._resultado["groups"]:
            if respetar and any(r.path in self._marcas for r in g):
                continue                # grupo ya marcado a mano: no tocarlo
            libres = [r for r in g if not self._es_protegido(r.path)]
            if todos or len(libres) < len(g):
                # hay archivos en ruta PROTEGIDA: ellos son los que se
                # conservan (si no, la regla elegia el de fuera y al
                # limpiar marcas protegidas no quedaba nada marcado)
                mantener = None
            else:
                mantener = self._elegir_por_reglas(g, keep_mode)
            for r in g:
                if r is mantener or r not in libres:
                    self._marcas.discard(r.path)
                else:
                    self._marcas.add(r.path)
        self._sanear_marcas()
        self._refrescar_todo()

    def _marcar_por_texto(self):
        t = self._patron.get().strip().lower()
        if not t or not self._resultado:
            return
        self._guardar_marcas_previas()
        for g in self._resultado["groups"]:
            for r in g:
                if t in r.name.lower():
                    self._marcas.add(r.path)
        self._sanear_marcas()
        self._refrescar_todo()

    def _marcar_por_carpeta(self):
        c = self._carpeta_sel.get()
        if not c or not self._resultado:
            return
        self._guardar_marcas_previas()
        for g in self._resultado["groups"]:
            for r in g:
                if os.path.dirname(r.path) == c:
                    self._marcas.add(r.path)
        self._sanear_marcas()
        self._refrescar_todo()

    def _desmarcar_todo(self):
        self._guardar_marcas_previas()
        self._marcas.clear()
        self._refrescar_todo()

    def _invertir_marcas(self):
        if not self._resultado:
            return
        self._guardar_marcas_previas()
        todas = {r.path for g in self._resultado["groups"] for r in g}
        self._marcas = todas - self._marcas
        self._sanear_marcas()
        self._refrescar_todo()

    # ------------------------------------------------------------------
    #  interaccion arbol
    # ------------------------------------------------------------------
    def _click_tree(self, ev):
        iid = self._tree.identify_row(ev.y)
        if iid in self._iid_info and self._tree.identify_column(ev.x) == "#0":
            # zona del checkbox (los primeros ~45 px despues de la sangria)
            bbox = self._tree.bbox(iid, "#0")
            if bbox and ev.x - bbox[0] < 60:
                self._toggle(iid)
                return "break"

    def _toggle_seleccion(self, _ev=None):
        sel = self._tree.selection()
        if sel and sel[0] in self._iid_info:
            self._toggle(sel[0])
        return "break"

    def _toggle(self, iid):
        if not self._resultado:
            return  # analisis en curso: el arbol aun muestra datos viejos
        _gi, r = self._iid_info[iid]
        if self._es_protegido(r.path):
            self._contador.configure(
                text="🛡 Ese archivo esta en una ruta PROTEGIDA: no se puede marcar.",
                text_color=WARNING)
            return
        if r.path in self._marcas:
            self._marcas.discard(r.path)
            self._refrescar_todo()
            self._visor_refrescar()
            return
        antes = len(self._marcas)
        self._marcas.add(r.path)
        self._sanear_marcas()
        self._refrescar_todo()
        self._visor_refrescar()
        if len(self._marcas) <= antes:
            # la proteccion deshizo la marca: avisar en vez de "no pasa nada"
            self._contador.configure(
                text="Proteccion activa: desmarca 'Dejar siempre 1 archivo "
                     "por grupo' para marcar el grupo completo.",
                text_color=WARNING)

    def _al_seleccionar(self, _ev=None):
        sel = self._tree.selection()
        if not sel or sel[0] not in self._iid_info:
            return
        _gi, r = self._iid_info[sel[0]]
        v = getattr(self, "_visor", None)
        if v is not None and v.winfo_exists() and v.winfo_viewable():
            g = self._resultado["groups"][_gi]
            if _gi != self._visor_gi or g[self._visor_k] is not r:
                self._visor_ir(_gi, g.index(r), conservar_zoom=True)
        if self._dock_activo != "preview" or not self._dock_visible():
            return                      # panel de vista previa cerrado
        self._preview_mostrar(_gi, r)

    # ------------------------------------------------------------------
    #  vista previa del panel acoplado (imagen unica / comparar grupo)
    # ------------------------------------------------------------------
    def _preview_modo(self, modo, guardar=True):
        if modo not in ("imagen", "grupo"):
            modo = "imagen"
        self._ui["preview_modo"] = modo
        for clave, b in self._prev_btns.items():
            activo = clave == modo
            b.configure(fg_color=ACCENT if activo else BG_OVERLAY,
                        text_color=BG_BASE if activo else TEXT)
        self._prev_uno.pack_forget()
        self._prev_cmp.pack_forget()
        (self._prev_uno if modo == "imagen" else self._prev_cmp).pack(
            fill="both", expand=True)
        if guardar:
            self._ui_guardar()
            if self._prev_rec:
                if modo == "grupo":
                    self._preview_pintar_grupo()
                else:
                    self._preview_programar()

    def _preview_limpiar(self):
        self._prev_rec = None
        self._prev_img = None
        self._prev_foto = None
        self._preview_meta.configure(text="")
        for w in self._prev_cmp.winfo_children():
            w.destroy()
        self._prev_tarjetas = []
        self._preview_pintar()

    def _preview_mostrar(self, gi, r):
        anterior = self._prev_rec
        self._prev_rec = (gi, r)
        try:
            from PIL import ImageOps
            im = ImageOps.exif_transpose(Image.open(r.path)).convert("RGB")
        except Exception:
            im = None
        self._prev_img = im
        self._prev_zoom = 1.0
        self._prev_slider.set(1)
        dims = "%dx%d" % (im.width, im.height) if im else "sin vista previa"
        self._preview_meta.configure(text="%s\n%s  ·  %s  ·  %s\n%s" % (
            r.name, imgdupe.human(r.size), dims,
            time.strftime("%Y-%m-%d %H:%M", time.localtime(r.mtime)),
            os.path.dirname(r.path)))
        if self._ui["preview_modo"] == "grupo":
            if anterior is None or anterior[0] != gi or not self._prev_tarjetas:
                self._preview_pintar_grupo()
            else:
                self._preview_bordes()
        else:
            self._preview_pintar()

    def _preview_al_zoom(self, valor):
        self._prev_zoom = float(valor)
        self._preview_pintar()

    def _preview_programar(self):
        if self._prev_job:
            self.after_cancel(self._prev_job)
        self._prev_job = self.after(40, self._preview_pintar)

    def _preview_pintar(self):
        """Modo imagen: la imagen ajustada al lienzo (o ampliada desde el
        centro con el deslizador)."""
        self._prev_job = None
        c = self._preview
        c.delete("all")
        W, H = c.winfo_width(), c.winfo_height()
        if W < 20 or H < 20:
            return
        im = self._prev_img
        if im is None:
            texto = "(clic en un archivo)"
            if self._prev_rec:
                texto = "(sin vista previa: %s)" % os.path.splitext(
                    self._prev_rec[1].path)[1]
            c.create_text(W // 2, H // 2, text=texto, fill=SUBTEXT,
                          font=("Segoe UI", 10), width=W - 20)
            return
        escala = min(W / im.width, H / im.height) * self._prev_zoom
        vw, vh = min(im.width, W / escala), min(im.height, H / escala)
        x0, y0 = (im.width - vw) / 2, (im.height - vh) / 2
        recorte = im.crop((int(x0), int(y0), int(x0 + vw), int(y0 + vh)))
        tw, th = max(1, round(vw * escala)), max(1, round(vh * escala))
        metodo = Image.Resampling.LANCZOS if escala < 1 else Image.Resampling.BILINEAR
        from PIL import ImageTk
        self._prev_foto = ImageTk.PhotoImage(recorte.resize((tw, th), metodo),
                                             master=c)
        c.create_image(W // 2, H // 2, image=self._prev_foto)

    def _preview_pintar_grupo(self):
        """Modo comparar: una tarjeta por archivo del grupo, en tantas
        columnas como quepan en el ancho del panel."""
        for w in self._prev_cmp.winfo_children():
            w.destroy()
        self._prev_tarjetas = []
        if not self._prev_rec or not self._resultado:
            return
        gi = self._prev_rec[0]
        if gi >= len(self._resultado["groups"]):
            return
        ancho = max(_DOCK_MIN, self._ui["ancho"]) - 30
        cols = max(1, ancho // 230)
        lado = max(90, ancho // cols - 24)
        for c in range(cols):
            self._prev_cmp.columnconfigure(c, weight=1)
        for k, r in enumerate(self._resultado["groups"][gi]):
            t = ctk.CTkFrame(self._prev_cmp, fg_color=BG_BASE, corner_radius=6,
                             border_width=2, border_color=BG_OVERLAY)
            t.grid(row=k // cols, column=k % cols, sticky="new", padx=3, pady=3)
            try:
                from PIL import ImageOps
                im = ImageOps.exif_transpose(Image.open(r.path)).convert("RGB")
                dims = "%dx%d" % im.size
                im.thumbnail((lado, lado))
                foto = ctk.CTkImage(light_image=im, dark_image=im, size=im.size)
                lab = ctk.CTkLabel(t, image=foto, text="")
            except Exception:
                dims = ""
                lab = ctk.CTkLabel(t, text="(sin vista)", font=("Segoe UI", 10),
                                   text_color=SUBTEXT, height=60)
            lab.pack(padx=6, pady=(6, 2))
            nombre = ctk.CTkLabel(t, text=r.name, font=("Segoe UI", 10, "bold"),
                                  text_color=TEXT, anchor="w", justify="left",
                                  wraplength=lado)
            nombre.pack(fill="x", padx=6)
            datos = ctk.CTkLabel(
                t, text="%s  ·  %s\n%s" % (
                    imgdupe.human(r.size), dims,
                    time.strftime("%Y-%m-%d %H:%M", time.localtime(r.mtime))),
                font=("Consolas", 10), text_color=SUBTEXT, anchor="w",
                justify="left")
            datos.pack(fill="x", padx=6, pady=(0, 6))
            for w in (t, lab, nombre, datos):
                w.bind("<Button-1>", lambda _e, rr=r: self._preview_elegir(rr))
                w.bind("<Double-Button-1>", self._abrir_visor)
            self._prev_tarjetas.append((r, t, nombre))
        self._preview_bordes()

    def _preview_bordes(self):
        """Colores de las tarjetas: elegida, conservada, marcada."""
        if not self._prev_rec or not self._resultado:
            return
        gi, actual = self._prev_rec
        if gi >= len(self._resultado["keepers"]):
            return
        keep = self._resultado["keepers"][gi]
        for r, t, nombre in self._prev_tarjetas:
            if not t.winfo_exists():
                continue
            marcado = r.path in self._marcas
            if r is actual:
                borde = ACCENT
            elif marcado:
                borde = ERROR
            elif r is keep or self._es_protegido(r.path):
                borde = SUCCESS
            else:
                borde = BG_OVERLAY
            t.configure(border_color=borde)
            nombre.configure(text=("☒ " if marcado else "") + r.name,
                             text_color=WARNING if marcado else TEXT)

    def _preview_elegir(self, r):
        iid = next((i for i, (_g, rr) in self._iid_info.items() if rr is r), None)
        if iid:
            self._tree.see(iid)
            self._tree.selection_set(iid)   # dispara _al_seleccionar

    # ------------------------------------------------------------------
    #  visor "Previsualizar" (estilo Duplicate Cleaner Pro)
    # ------------------------------------------------------------------
    def _abrir_visor(self, _ev=None):
        """Abre (o trae al frente) el visor en el archivo seleccionado del
        arbol; sin seleccion, la primera imagen del primer grupo."""
        if not self._resultado or not self._resultado["groups"]:
            messagebox.showinfo(APP_TITLE, "No hay resultados que mostrar.")
            return "break"
        gi, k = 0, 0
        sel = self._tree.selection()
        if sel:
            iid = sel[0]
            if iid in self._iid_info:
                gi, r = self._iid_info[iid]
                k = self._resultado["groups"][gi].index(r)
            elif iid.startswith("g") and iid[1:].isdigit():
                gi = int(iid[1:])
        v = getattr(self, "_visor", None)
        if v is None or not v.winfo_exists():
            self._visor_construir()
        self._visor.deiconify()
        self._visor.lift()
        self._visor_ir(gi, k)
        self._visor_canvas.focus_set()
        return "break"

    def _visor_construir(self):
        v = ctk.CTkToplevel(self)
        v.title("Previsualizar")
        poner_icono(v)
        v.configure(fg_color=BG_BASE)
        v.geometry("1280x820")
        v.minsize(820, 560)
        self._visor = v
        self._visor_gi = 0
        self._visor_k = 0
        self._visor_img = None          # PIL original (orientada)
        self._visor_foto = None         # PhotoImage en pantalla
        self._visor_zoom = 1.0          # relativo al ajuste a ventana
        self._visor_centro = None       # (cx, cy) en coords de imagen
        self._visor_arrastre = None
        self._visor_render_job = None
        self._visor_thumbs = {}         # path -> CTkImage (grupo actual)
        self._visor_difs = {}           # path -> PIL con resaltado
        self._visor_marca = tk.BooleanVar(value=False)
        self._visor_ajustar = tk.BooleanVar(value=True)
        self._visor_etiquetas = tk.BooleanVar(value=False)
        self._visor_minis = tk.BooleanVar(value=True)
        self._visor_diff = tk.BooleanVar(value=False)

        # --- cabecera: marca + nombre + ruta | navegacion de grupo ---
        cab = ctk.CTkFrame(v, fg_color=BG_SURFACE, corner_radius=8)
        cab.pack(fill="x", padx=10, pady=(10, 4))
        self._visor_chk = ctk.CTkCheckBox(
            cab, text="", width=24, variable=self._visor_marca,
            fg_color=ACCENT, hover_color=ACCENT, checkmark_color=BG_BASE,
            command=self._visor_marcar_actual)
        self._visor_chk.pack(side="left", padx=(12, 0), pady=8)
        txt = ctk.CTkFrame(cab, fg_color="transparent")
        txt.pack(side="left", fill="x", expand=True, padx=6)
        self._visor_nombre = ctk.CTkLabel(txt, text="", font=FONT_TITLE,
                                          text_color=TEXT, anchor="w")
        self._visor_nombre.pack(fill="x")
        self._visor_ruta = ctk.CTkLabel(txt, text="", font=("Consolas", 10),
                                        text_color=SUBTEXT, anchor="w")
        self._visor_ruta.pack(fill="x")
        nav = ctk.CTkFrame(cab, fg_color=BG_OVERLAY, corner_radius=6)
        nav.pack(side="right", padx=10, pady=6)
        ctk.CTkButton(nav, text="◀", width=34, font=FONT_BODY, fg_color="transparent",
                      text_color=TEXT, hover_color=BG_INPUT,
                      command=lambda: self._visor_mover_grupo(-1)).pack(side="left")
        self._visor_titulo = ctk.CTkLabel(nav, text="Grupo 1", font=FONT_TITLE,
                                          text_color=ACCENT, width=110)
        self._visor_titulo.pack(side="left", padx=4)
        ctk.CTkButton(nav, text="▶", width=34, font=FONT_BODY, fg_color="transparent",
                      text_color=TEXT, hover_color=BG_INPUT,
                      command=lambda: self._visor_mover_grupo(1)).pack(side="left")

        # --- cuerpo: lienzo grande + tira de miniaturas ---
        cuerpo = ctk.CTkFrame(v, fg_color="transparent")
        cuerpo.pack(fill="both", expand=True, padx=10)
        self._visor_canvas = tk.Canvas(cuerpo, bg=BG_MANTLE, highlightthickness=0,
                                       cursor="fleur")
        self._visor_canvas.pack(side="left", fill="both", expand=True)
        self._visor_tira = ctk.CTkScrollableFrame(cuerpo, fg_color=BG_SURFACE,
                                                  corner_radius=8, width=190)
        self._visor_tira.pack(side="right", fill="y", padx=(6, 0))

        # --- pie: opciones + zoom ---
        pie = ctk.CTkFrame(v, fg_color="transparent")
        pie.pack(fill="x", padx=10, pady=(4, 8))
        for texto, var, cmd in (
                ("Ajustar imagen", self._visor_ajustar, self._visor_al_ajustar),
                ("Mostrar etiquetas", self._visor_etiquetas, self._visor_render),
                ("Mostrar miniaturas", self._visor_minis, self._visor_al_minis),
                ("Resaltar diferencias con la conservada", self._visor_diff,
                 self._visor_al_diff)):
            ctk.CTkCheckBox(pie, text=texto, variable=var, font=FONT_SMALL,
                            text_color=TEXT, fg_color=ACCENT, hover_color=ACCENT,
                            checkmark_color=BG_BASE, command=cmd
                            ).pack(side="left", padx=(4, 14))
        ctk.CTkLabel(pie, text="← → imagen · Re/Av Pág grupo · Espacio marca · "
                               "rueda zoom · doble clic abre · Esc cierra",
                     font=("Segoe UI", 10), text_color=SUBTEXT).pack(side="left", padx=8)
        self._visor_zoom_lbl = ctk.CTkLabel(pie, text="100 %", font=("Consolas", 11),
                                            text_color=SUBTEXT, width=60)
        self._visor_zoom_lbl.pack(side="right", padx=(4, 6))
        self._visor_slider = ctk.CTkSlider(pie, from_=1, to=16, number_of_steps=60,
                                           width=180, progress_color=ACCENT,
                                           button_color=ACCENT, button_hover_color=ACCENT_HOV,
                                           command=self._visor_al_slider)
        self._visor_slider.set(1)
        self._visor_slider.pack(side="right")
        ctk.CTkLabel(pie, text="Zoom", font=FONT_SMALL,
                     text_color=SUBTEXT).pack(side="right", padx=6)

        # --- eventos ---
        c = self._visor_canvas
        c.bind("<Configure>", lambda _e: self._visor_programar_render())
        c.bind("<MouseWheel>", self._visor_rueda)
        c.bind("<ButtonPress-1>", self._visor_arrastre_ini)
        c.bind("<B1-Motion>", self._visor_arrastre_mov)
        c.bind("<Double-Button-1>", lambda _e: self._visor_abrir_archivo())
        v.bind("<Left>", lambda _e: self._visor_mover_imagen(-1))
        v.bind("<Right>", lambda _e: self._visor_mover_imagen(1))
        v.bind("<Prior>", lambda _e: self._visor_mover_grupo(-1))
        v.bind("<Next>", lambda _e: self._visor_mover_grupo(1))
        v.bind("<space>", self._visor_tecla_espacio)
        v.bind("<Escape>", lambda _e: v.withdraw())
        v.protocol("WM_DELETE_WINDOW", v.withdraw)

    # ---- navegacion ----------------------------------------------------
    def _visor_grupo(self):
        return self._resultado["groups"][self._visor_gi]

    def _visor_actual(self):
        return self._visor_grupo()[self._visor_k]

    def _visor_mostrar(self, gi):
        """Compatibilidad: ir a la primera imagen del grupo gi."""
        self._visor_ir(gi, 0)

    def _visor_ir(self, gi, k, conservar_zoom=False):
        if not self._resultado or gi >= len(self._resultado["groups"]):
            return
        cambio_grupo = gi != self._visor_gi or not self._visor_thumbs
        self._visor_gi = gi
        self._visor_k = max(0, min(k, len(self._visor_grupo()) - 1))
        r = self._visor_actual()
        try:
            from PIL import ImageOps
            im = Image.open(r.path)
            im = ImageOps.exif_transpose(im).convert("RGB")
        except Exception as e:
            im = None
            self._visor_canvas.delete("all")
            self._visor_canvas.create_text(20, 20, anchor="nw", fill=SUBTEXT,
                                           font=("Segoe UI", 11),
                                           text="(sin vista previa)\n%s" % e)
        self._visor_img = im
        if not conservar_zoom:
            self._visor_zoom = 1.0
            self._visor_centro = None
            self._visor_ajustar.set(True)
            self._visor_slider.set(1)
        if cambio_grupo:
            self._visor_thumbs = {}
            self._visor_difs = {}
            self._visor_pintar_tira()
        self._visor_refrescar()
        self._visor_render()
        # el arbol sigue al visor
        iid = next((i for i, (_g, rr) in self._iid_info.items() if rr is r), None)
        if iid and self._tree.selection() != (iid,):
            self._tree.see(iid)
            self._tree.selection_set(iid)

    def _visor_mover_imagen(self, paso):
        if not self._resultado:
            return
        n = len(self._visor_grupo())
        # el zoom se conserva para comparar el MISMO detalle entre archivos
        self._visor_ir(self._visor_gi, (self._visor_k + paso) % n, conservar_zoom=True)

    def _visor_mover_grupo(self, paso):
        if not self._resultado:
            return
        n = len(self._resultado["groups"])
        self._visor_ir((self._visor_gi + paso) % n, 0)

    def _visor_refrescar(self):
        """Actualiza cabecera, titulo y bordes de la tira (marcas, keeper)
        sin tocar la imagen ni el zoom."""
        v = getattr(self, "_visor", None)
        if v is None or not v.winfo_exists() or not self._resultado:
            return
        if self._visor_gi >= len(self._resultado["groups"]):
            return
        g = self._visor_grupo()
        if self._visor_k >= len(g):
            self._visor_k = 0
        r = self._visor_actual()
        keep = self._resultado["keepers"][self._visor_gi]
        protegido = self._es_protegido(r.path)
        marcado = r.path in self._marcas
        self._visor_marca.set(marcado)
        self._visor_chk.configure(state="disabled" if protegido else "normal")
        estado = (" 🛡 protegido" if protegido else
                  " ✔ se conserva" if r is keep else
                  " ☒ marcado para eliminar" if marcado else "")
        self._visor_nombre.configure(
            text=r.name + estado,
            text_color=SUCCESS if (protegido or r is keep) else
            (ERROR if marcado else TEXT))
        self._visor_ruta.configure(text="%s   ·   %s   ·   %dx%d   ·   %s" % (
            os.path.dirname(r.path), imgdupe.human(r.size), r.w, r.h,
            time.strftime("%Y-%m-%d %H:%M", time.localtime(r.mtime))))
        self._visor_titulo.configure(
            text="Grupo %d / %d" % (self._visor_gi + 1, len(self._resultado["groups"])))
        for k, tarjeta in enumerate(getattr(self, "_visor_tarjetas", [])):
            if k >= len(g):
                break
            rr = g[k]
            if k == self._visor_k:
                borde = ACCENT
            elif rr is keep or self._es_protegido(rr.path):
                borde = SUCCESS
            elif rr.path in self._marcas:
                borde = ERROR
            else:
                borde = BG_OVERLAY
            tarjeta.configure(border_color=borde)
            var = getattr(tarjeta, "_var_marca", None)
            if var is not None:
                var.set(rr.path in self._marcas)

    # ---- tira de miniaturas -------------------------------------------
    def _visor_pintar_tira(self):
        for w in self._visor_tira.winfo_children():
            w.destroy()
        self._visor_tarjetas = []
        for k, r in enumerate(self._visor_grupo()):
            t = ctk.CTkFrame(self._visor_tira, fg_color=BG_BASE, corner_radius=6,
                             border_width=2, border_color=BG_OVERLAY)
            t.pack(fill="x", padx=4, pady=4)
            ext = os.path.splitext(r.path)[1].lstrip(".").upper() or "?"
            ctk.CTkLabel(t, text="%s   %s" % (imgdupe.human(r.size), ext),
                         font=("Consolas", 10), text_color=SUBTEXT,
                         anchor="w").pack(fill="x", padx=6, pady=(4, 0))
            foto = self._visor_thumbs.get(r.path)
            if foto is None:
                try:
                    im = Image.open(r.path).convert("RGB")
                    im.thumbnail((150, 90))
                    foto = ctk.CTkImage(light_image=im, dark_image=im, size=im.size)
                except Exception:
                    foto = None
                self._visor_thumbs[r.path] = foto
            if foto is not None:
                lab = ctk.CTkLabel(t, image=foto, text="")
            else:
                lab = ctk.CTkLabel(t, text="(sin vista)", font=("Segoe UI", 10),
                                   text_color=SUBTEXT, width=150, height=60)
            lab.pack(padx=6, pady=2)
            lab.bind("<Button-1>", lambda _e, kk=k: self._visor_ir(
                self._visor_gi, kk, conservar_zoom=True))
            if self._es_protegido(r.path):
                ctk.CTkLabel(t, text="🛡 protegido", font=("Segoe UI", 10),
                             text_color=SUCCESS, anchor="w").pack(fill="x", padx=6, pady=(0, 4))
            else:
                var = tk.BooleanVar(value=r.path in self._marcas)
                t._var_marca = var
                ctk.CTkCheckBox(t, text="marcar", variable=var, font=("Segoe UI", 10),
                                text_color=TEXT, fg_color=ACCENT, hover_color=ACCENT,
                                checkmark_color=BG_BASE, checkbox_width=18,
                                checkbox_height=18,
                                command=lambda p=r.path: self._visor_toggle(p)
                                ).pack(anchor="w", padx=6, pady=(0, 4))
            self._visor_tarjetas.append(t)

    def _visor_al_minis(self):
        if self._visor_minis.get():
            self._visor_tira.pack(side="right", fill="y", padx=(6, 0))
        else:
            self._visor_tira.pack_forget()

    # ---- marcado --------------------------------------------------------
    def _visor_toggle(self, path):
        iid = next((i for i, (_g, r) in self._iid_info.items() if r.path == path), None)
        if iid is not None:
            self._toggle(iid)          # _toggle llama a _visor_refrescar
        self._visor_canvas.focus_set()

    def _visor_marcar_actual(self):
        if self._resultado:
            self._visor_toggle(self._visor_actual().path)

    def _visor_tecla_espacio(self, ev):
        # solo cuando el foco esta en el lienzo: si esta en una casilla,
        # la casilla ya se encarga (evita el doble toggle)
        if ev.widget is self._visor_canvas:
            self._visor_marcar_actual()
            return "break"

    def _visor_abrir_archivo(self):
        if self._resultado:
            p = self._visor_actual().path
            if os.path.exists(p):
                os.startfile(p)

    # ---- resaltado de diferencias --------------------------------------
    def _visor_imagen_fuente(self):
        """Imagen a dibujar: la original o, con la opcion activa, la
        original con las zonas que difieren de la conservada en rojo."""
        im = self._visor_img
        if im is None or not self._visor_diff.get():
            return im
        r = self._visor_actual()
        keep = self._resultado["keepers"][self._visor_gi]
        if r is keep:
            return im
        if r.path in self._visor_difs:
            return self._visor_difs[r.path]
        try:
            import numpy as np
            from PIL import ImageFilter, ImageOps
            T = (imgdupe.VERIF_XFINA, imgdupe.VERIF_XFINA)
            base = ImageOps.exif_transpose(Image.open(keep.path)).convert("RGB")
            a = base.resize(T, Image.LANCZOS).filter(ImageFilter.GaussianBlur(1))
            b = im.resize(T, Image.LANCZOS).filter(ImageFilter.GaussianBlur(1))
            d = np.abs(np.asarray(a, np.int16) - np.asarray(b, np.int16)).max(axis=2)
            mask = Image.fromarray((d > 20).astype(np.uint8) * 255)
            mask = mask.filter(ImageFilter.MaxFilter(15)).resize(im.size, Image.BILINEAR)
            rojo = Image.new("RGB", im.size, (255, 60, 60))
            out = Image.composite(Image.blend(im, rojo, 0.6), im, mask)
        except Exception:
            out = im
        self._visor_difs[r.path] = out
        return out

    def _visor_al_diff(self):
        self._visor_render()

    # ---- zoom / desplazamiento -----------------------------------------
    def _visor_escala(self, im):
        """Escala imagen->pantalla: ajuste a ventana por el zoom relativo."""
        c = self._visor_canvas
        W, H = max(c.winfo_width(), 1), max(c.winfo_height(), 1)
        fit = min(W / im.width, H / im.height)
        return fit * self._visor_zoom, W, H

    def _visor_al_ajustar(self):
        if self._visor_ajustar.get():
            self._visor_zoom = 1.0
            self._visor_centro = None
            self._visor_slider.set(1)
        self._visor_render()

    def _visor_al_slider(self, valor):
        self._visor_zoom = float(valor)
        self._visor_ajustar.set(self._visor_zoom <= 1.0)
        self._visor_render()

    def _visor_rueda(self, ev):
        if self._visor_img is None:
            return
        im = self._visor_img
        escala, W, H = self._visor_escala(im)
        x0, y0 = self._visor_origen(im, escala, W, H)
        # punto de la imagen bajo el cursor: debe quedarse quieto
        ix, iy = x0 + ev.x / escala, y0 + ev.y / escala
        factor = 1.25 if ev.delta > 0 else 1 / 1.25
        self._visor_zoom = max(1.0, min(16.0, self._visor_zoom * factor))
        escala2, _W, _H = self._visor_escala(im)
        nx0, ny0 = ix - ev.x / escala2, iy - ev.y / escala2
        self._visor_centro = (nx0 + W / escala2 / 2, ny0 + H / escala2 / 2)
        self._visor_ajustar.set(self._visor_zoom <= 1.0)
        self._visor_slider.set(self._visor_zoom)
        self._visor_render()

    def _visor_arrastre_ini(self, ev):
        self._visor_canvas.focus_set()
        self._visor_arrastre = (ev.x, ev.y)

    def _visor_arrastre_mov(self, ev):
        if self._visor_arrastre is None or self._visor_img is None:
            return
        im = self._visor_img
        escala, W, H = self._visor_escala(im)
        dx, dy = ev.x - self._visor_arrastre[0], ev.y - self._visor_arrastre[1]
        self._visor_arrastre = (ev.x, ev.y)
        x0, y0 = self._visor_origen(im, escala, W, H)
        cx, cy = x0 + W / escala / 2 - dx / escala, y0 + H / escala / 2 - dy / escala
        self._visor_centro = (cx, cy)
        self._visor_render()

    def _visor_origen(self, im, escala, W, H):
        """Esquina superior izquierda de la vista en coords de imagen,
        acotada para no salirse (o centrada si la imagen es mas chica)."""
        vw, vh = W / escala, H / escala
        cx, cy = self._visor_centro or (im.width / 2, im.height / 2)
        x0, y0 = cx - vw / 2, cy - vh / 2
        if im.width <= vw:
            x0 = (im.width - vw) / 2
        else:
            x0 = max(0, min(x0, im.width - vw))
        if im.height <= vh:
            y0 = (im.height - vh) / 2
        else:
            y0 = max(0, min(y0, im.height - vh))
        self._visor_centro = (x0 + vw / 2, y0 + vh / 2)
        return x0, y0

    def _visor_programar_render(self):
        if self._visor_render_job:
            self._visor.after_cancel(self._visor_render_job)
        self._visor_render_job = self._visor.after(40, self._visor_render)

    def _visor_render(self):
        self._visor_render_job = None
        v = getattr(self, "_visor", None)
        if v is None or not v.winfo_exists() or self._visor_img is None:
            return
        im = self._visor_imagen_fuente()
        c = self._visor_canvas
        escala, W, H = self._visor_escala(im)
        if W < 10 or H < 10:
            return
        x0, y0 = self._visor_origen(im, escala, W, H)
        # recorte de lo visible (solo eso se reescala: zoom fluido)
        ix0, iy0 = max(0, int(x0)), max(0, int(y0))
        ix1 = min(im.width, int(x0 + W / escala) + 1)
        iy1 = min(im.height, int(y0 + H / escala) + 1)
        if ix1 <= ix0 or iy1 <= iy0:
            return
        recorte = im.crop((ix0, iy0, ix1, iy1))
        tw, th = max(1, round((ix1 - ix0) * escala)), max(1, round((iy1 - iy0) * escala))
        metodo = Image.Resampling.LANCZOS if escala < 1 else Image.Resampling.BILINEAR
        recorte = recorte.resize((tw, th), metodo)
        from PIL import ImageTk
        self._visor_foto = ImageTk.PhotoImage(recorte, master=c)
        sx, sy = round((ix0 - x0) * escala), round((iy0 - y0) * escala)
        c.delete("all")
        c.create_image(sx, sy, anchor="nw", image=self._visor_foto)
        if self._visor_etiquetas.get():
            r = self._visor_actual()
            texto = "%s   %s   %dx%d" % (r.name, imgdupe.human(r.size), r.w, r.h)
            t = c.create_text(14, 12, anchor="nw", text=texto, fill=TEXT,
                              font=("Segoe UI", 11, "bold"))
            b = c.bbox(t)
            c.create_rectangle(b[0] - 6, b[1] - 4, b[2] + 6, b[3] + 4,
                               fill=BG_SURFACE, outline="")
            c.tag_raise(t)
        self._visor_zoom_lbl.configure(text="%d %%" % round(escala * 100))

    # ------------------------------------------------------------------
    #  menu contextual y atajos (estilo Duplicate Cleaner Pro)
    # ------------------------------------------------------------------
    def _sel_archivo(self):
        """(iid, gi, rec) del archivo seleccionado en el arbol, o None."""
        sel = self._tree.selection()
        if sel and sel[0] in self._iid_info:
            gi, r = self._iid_info[sel[0]]
            return sel[0], gi, r
        return None

    def _sel_grupo(self):
        """Indice del grupo seleccionado (fila de grupo o de archivo), o None."""
        sel = self._tree.selection()
        if not sel:
            return None
        iid = sel[0]
        if iid in self._iid_info:
            return self._iid_info[iid][0]
        if iid.startswith("g") and iid[1:].isdigit():
            return int(iid[1:])
        return None

    def _menu_resultados(self, ev):
        iid = self._tree.identify_row(ev.y)
        if not iid:
            return
        self._tree.selection_set(iid)
        self._tree.focus(iid)
        m = tk.Menu(self, tearoff=0, bg=BG_INPUT, fg=TEXT, bd=0,
                    activebackground=ACCENT, activeforeground=BG_BASE,
                    disabledforeground=SUBTEXT, font=FONT_SMALL)
        if iid in self._iid_info:
            _gi, r = self._iid_info[iid]
            marcado = r.path in self._marcas
            prot = self._es_protegido(r.path)
            m.add_command(label="Abrir\tEnter", command=self._abrir_seleccion)
            m.add_command(label="Previsualizar\tF4", command=self._abrir_visor)
            m.add_separator()
            m.add_command(label="Enviar a la Papelera\tSupr",
                          command=self._eliminar_seleccionado,
                          state="disabled" if prot else "normal")
            m.add_command(label="Desmarcar" if marcado else "Marcar\tEspacio",
                          command=self._toggle_seleccion,
                          state="disabled" if prot else "normal")
            m.add_command(label="Desmarcar todo", command=self._desmarcar_todo)
            m.add_command(label="Invertir marcas", command=self._invertir_marcas)
            m.add_separator()
            carpeta = os.path.dirname(r.path)
            if prot:
                m.add_command(label="Desproteger carpeta",
                              command=lambda: self._proteger_carpeta(carpeta, False))
            else:
                m.add_command(label="Proteger carpeta",
                              command=lambda: self._proteger_carpeta(carpeta, True))
            m.add_command(label="Marcar todo lo de esta carpeta",
                          command=lambda: self._marcar_carpeta(carpeta))
            m.add_separator()
            m.add_command(label="Quitar de la lista\tShift+Supr",
                          command=self._quitar_seleccion)
            m.add_command(label="Quitar marcados de la lista\tCtrl+Supr",
                          command=self._quitar_marcados)
            m.add_separator()
            m.add_command(label="Copiar nombre",
                          command=lambda: self._copiar(r.name))
            m.add_command(label="Copiar ruta completa",
                          command=lambda: self._copiar(r.path))
            m.add_command(label="Mostrar en el Explorador\tCtrl+Enter",
                          command=self._mostrar_en_explorador)
            m.add_separator()
            m.add_command(label="Renombrar…\tF2", command=self._renombrar_seleccion)
            m.add_command(label="Actualizar lista\tF5", command=self._actualizar_lista)
            m.add_command(label="Propiedades\tCtrl+P", command=self._propiedades)
        else:
            gi = self._sel_grupo()
            if gi is None:
                return
            m.add_command(label="Marcar todos menos el conservado",
                          command=lambda: self._marcar_grupo(gi, True))
            m.add_command(label="Desmarcar grupo",
                          command=lambda: self._marcar_grupo(gi, False))
            m.add_separator()
            m.add_command(label="Previsualizar grupo\tF4", command=self._abrir_visor)
            m.add_command(label="Quitar grupo de la lista",
                          command=lambda: self._quitar_grupo(gi))
        try:
            m.tk_popup(ev.x_root, ev.y_root)
        finally:
            m.grab_release()
        return "break"

    # ---- acciones sobre el archivo seleccionado ------------------------
    def _copiar(self, texto):
        self.clipboard_clear()
        self.clipboard_append(texto)
        self._contador.configure(text="Copiado: %s" % texto, text_color=SUBTEXT)

    def _mostrar_en_explorador(self, _ev=None):
        s = self._sel_archivo()
        if s:
            import subprocess
            p = os.path.normpath(s[2].path)
            if os.path.exists(p):
                subprocess.Popen(["explorer", "/select,", p])
            else:
                subprocess.Popen(["explorer", os.path.dirname(p)])
        return "break"

    def _propiedades(self, _ev=None):
        s = self._sel_archivo()
        if not s:
            return "break"
        _iid, gi, r = s
        keep = self._resultado["keepers"][gi]
        existe = os.path.exists(r.path)
        messagebox.showinfo(
            "Propiedades",
            "%s\n\nCarpeta:   %s\nPeso:      %s (%d bytes)\n"
            "Tamano:    %dx%d px\nModificado: %s\nGrupo:     %d (%d archivos)\n"
            "Detalle:   %s\nEstado:    %s%s"
            % (r.name, os.path.dirname(r.path), imgdupe.human(r.size), r.size,
               r.w, r.h, time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(r.mtime)),
               gi + 1, len(self._resultado["groups"][gi]), self._detalle_de(gi, r),
               "protegido" if self._es_protegido(r.path) else
               "se conserva" if r is keep else
               "marcado" if r.path in self._marcas else "sin marcar",
               "" if existe else "\n\n(el archivo YA NO EXISTE en disco)"))
        return "break"

    def _renombrar_seleccion(self, _ev=None):
        s = self._sel_archivo()
        if not s:
            return "break"
        iid, _gi, r = s
        d = ctk.CTkInputDialog(text="Nuevo nombre para:\n%s" % r.name,
                               title="Renombrar archivo")
        d.after(120, lambda: self._prellenar_dialogo(d, r.name))
        nuevo = d.get_input()
        if not nuevo or nuevo.strip() == r.name:
            return "break"
        nuevo = nuevo.strip()
        if any(c in nuevo for c in '\\/:*?"<>|'):
            messagebox.showerror(APP_TITLE, "El nombre contiene caracteres no permitidos.")
            return "break"
        destino = os.path.join(os.path.dirname(r.path), nuevo)
        if os.path.exists(destino):
            messagebox.showerror(APP_TITLE, "Ya existe un archivo con ese nombre.")
            return "break"
        try:
            os.rename(r.path, destino)
        except OSError as e:
            messagebox.showerror(APP_TITLE, "No se pudo renombrar:\n%s" % e)
            return "break"
        if r.path in self._marcas:
            self._marcas.discard(r.path)
            self._marcas.add(destino)
        r.path = destino
        self._refrescar_fila(iid)
        self._tree.item(iid, values=(os.path.dirname(r.path), imgdupe.human(r.size),
                                     time.strftime("%Y-%m-%d", time.localtime(r.mtime)),
                                     self._detalle_de(_gi, r)))
        self._visor_refrescar()
        self._contador.configure(text="Renombrado a %s" % nuevo, text_color=SUCCESS)
        return "break"

    @staticmethod
    def _prellenar_dialogo(d, texto):
        try:
            d._entry.insert(0, texto)
            d._entry.select_range(0, "end")
            d._entry.focus_set()
        except Exception:
            pass

    def _eliminar_seleccionado(self, _ev=None):
        """Supr: envia a la Papelera SOLO el archivo seleccionado."""
        s = self._sel_archivo()
        if not s:
            return "break"
        _iid, gi, r = s
        if self._es_protegido(r.path):
            self._contador.configure(
                text="🛡 Ese archivo esta en una ruta PROTEGIDA.", text_color=WARNING)
            return "break"
        g = self._resultado["groups"][gi]
        libres = [x for x in g if not self._es_protegido(x.path)]
        if self._proteger_grupo.get() and len(libres) <= 1:
            messagebox.showwarning(
                APP_TITLE, "Es el unico archivo del grupo que quedaria: con "
                           "'Dejar siempre 1 archivo por grupo' activo no se elimina.")
            return "break"
        if not messagebox.askyesno("Enviar a la Papelera",
                                   "Enviar a la Papelera de reciclaje?\n\n%s" % r.path):
            return "break"

        def fin(out):
            if out:
                self._contador.configure(text="Enviado a la Papelera: %s" % r.name,
                                         text_color=SUCCESS)
                self._tras_accion([r])

        self._correr_accion(
            lambda: engine.borrar([r], self._log, self._progreso, self._cancel,
                                  papelera=True), fin)
        return "break"

    # ---- quitar de la lista (sin tocar el disco) -----------------------
    def _quitar_seleccion(self, _ev=None):
        s = self._sel_archivo()
        if s:
            self._tras_accion([s[2]])
            self._contador.configure(text="Quitado de la lista: %s" % s[2].name,
                                     text_color=SUBTEXT)
        return "break"

    def _quitar_marcados(self, _ev=None):
        v = self._victimas()
        if v:
            self._tras_accion(v)
            self._contador.configure(text="%d marcados quitados de la lista" % len(v),
                                     text_color=SUBTEXT)
        return "break"

    def _quitar_grupo(self, gi):
        if self._resultado and gi < len(self._resultado["groups"]):
            self._tras_accion(list(self._resultado["groups"][gi]))

    def _actualizar_lista(self, _ev=None):
        """F5: saca de la lista los archivos que ya no existen en disco."""
        if not self._resultado:
            return "break"
        idos = [r for g in self._resultado["groups"] for r in g
                if not os.path.exists(r.path)]
        if idos:
            self._tras_accion(idos)
        self._contador.configure(
            text="Lista actualizada: %d archivo(s) ya no existian" % len(idos),
            text_color=SUBTEXT)
        return "break"

    # ---- marcado por grupo / carpeta desde el menu ---------------------
    def _marcar_grupo(self, gi, marcar):
        g = self._resultado["groups"][gi]
        if marcar:
            keep_mode = _PREFERENCIAS[self._preferencia.get()]
            libres = [r for r in g if not self._es_protegido(r.path)]
            mantener = None if len(libres) < len(g) else imgdupe.pick_keeper(g, keep_mode, None)
            for r in g:
                if r is mantener or r not in libres:
                    self._marcas.discard(r.path)
                else:
                    self._marcas.add(r.path)
            self._sanear_marcas()
        else:
            for r in g:
                self._marcas.discard(r.path)
        self._refrescar_todo()
        self._visor_refrescar()

    def _marcar_carpeta(self, carpeta):
        self._carpeta_sel.set(carpeta)
        self._marcar_por_carpeta()

    def _proteger_carpeta(self, carpeta, proteger):
        """Proteger/desproteger una carpeta desde resultados: se refleja en
        la tabla de Ubicacion (fila existente o nueva) y en las marcas."""
        clave = os.path.normcase(carpeta)
        fila = next((r for r in self._rutas
                     if os.path.normcase(r["ruta"]) == clave), None)
        if fila is None and proteger:
            self._rutas.append({"ruta": carpeta, "incluido": True,
                                "protegido": True, "sub": True})
        elif fila is not None:
            fila["protegido"] = proteger
        self._pintar_rutas()
        if proteger:
            if clave not in self._dirs_protegidos:
                self._dirs_protegidos.append(clave)
        else:
            self._dirs_protegidos = [d for d in self._dirs_protegidos
                                     if d != clave and not clave.startswith(d + os.sep)]
        self._sanear_marcas()
        self._refrescar_todo()
        self._visor_refrescar()
        self._contador.configure(
            text=("🛡 Carpeta protegida: " if proteger else "Carpeta desprotegida: ")
            + carpeta, text_color=SUCCESS if proteger else SUBTEXT)

    def _abrir_seleccion(self, _ev=None):
        sel = self._tree.selection()
        if sel and sel[0] in self._iid_info:
            _gi, r = self._iid_info[sel[0]]
            if os.path.exists(r.path):
                os.startfile(r.path)
        return "break"

    # ------------------------------------------------------------------
    #  acciones sobre marcados
    # ------------------------------------------------------------------
    def _victimas(self):
        if not self._resultado:
            return []
        return [r for g in self._resultado["groups"] for r in g
                if r.path in self._marcas]

    def _correr_accion(self, funcion, al_terminar):
        self._cancel.clear()
        self._set_busy(True)

        def trabajo():
            try:
                out = funcion()
            except Exception as e:
                self._log("error", "Error: %s" % e)
                out = None
            self.after(0, lambda: (self._set_busy(False), al_terminar(out)))

        threading.Thread(target=trabajo, daemon=True).start()

    def _tras_accion(self, quitar):
        """Saca de la vista los archivos procesados y limpia marcas."""
        rutas = {r.path for r in quitar}
        self._marcas -= rutas
        res = self._resultado
        nuevos = []
        for g in res["groups"]:
            g2 = [r for r in g if r.path not in rutas]
            if len(g2) > 1:
                nuevos.append(g2)
        res["groups"] = nuevos
        res["keepers"] = [g[0] for g in nuevos]
        self._pintar_resultados()
        # el contador del menu superior ("N archivos") tambien debe bajar
        self._actualizar_nav()

    def _eliminar(self):
        v = self._victimas()
        if not v:
            messagebox.showinfo(APP_TITLE, "No hay archivos marcados.")
            return
        peso = sum(r.size for r in v)
        if not messagebox.askyesno(
                "Eliminar archivos",
                "Enviar %d archivo(s) (%s) a la Papelera de reciclaje?\n\n"
                "Podras restaurarlos desde la Papelera de Windows."
                % (len(v), imgdupe.human(peso))):
            return

        def fin(out):
            if out is not None:
                self._contador.configure(text="%d enviados a la Papelera" % out,
                                         text_color=SUCCESS)
                self._tras_accion(v)

        self._correr_accion(
            lambda: engine.borrar(v, self._log, self._progreso, self._cancel,
                                  papelera=True), fin)

    def _mover(self):
        v = self._victimas()
        if not v:
            messagebox.showinfo(APP_TITLE, "No hay archivos marcados.")
            return
        destino = filedialog.askdirectory(title="Carpeta donde mover los marcados")
        if not destino:
            return

        def fin(out):
            if out:
                n, undo = out
                self._contador.configure(
                    text="Movidos %d  ·  undo: %s" % (n, undo or "-"),
                    text_color=SUCCESS)
                self._tras_accion(v)

        self._correr_accion(
            lambda: engine.mover(v, destino, self._log, self._progreso,
                                 self._cancel), fin)

    def _renombrar(self):
        v = self._victimas()
        if not v:
            messagebox.showinfo(APP_TITLE, "No hay archivos marcados.")
            return
        d = ctk.CTkInputDialog(text="Sufijo a agregar a los %d marcados\n"
                                    "(se renombran en su misma carpeta):" % len(v),
                               title="Renombrar marcados")
        sufijo = d.get_input()
        if sufijo is None:
            return
        sufijo = sufijo.strip() or "_DUPLICATE"

        def fin(out):
            if out:
                n, undo = out
                self._contador.configure(
                    text="Renombrados %d  ·  undo: %s" % (n, undo or "-"),
                    text_color=SUCCESS)
                self._tras_accion(v)

        self._correr_accion(
            lambda: engine.renombrar(v, "", sufijo, self._log, self._progreso,
                                     self._cancel), fin)

    def _csv(self):
        if not self._resultado or not self._resultado["groups"]:
            return
        destino = filedialog.asksaveasfilename(
            title="Exportar CSV", defaultextension=".csv",
            initialfile="duplicados.csv", filetypes=[("CSV", "*.csv")])
        if not destino:
            return
        engine.exportar_csv(destino, self._resultado["groups"], self._marcas)
        self._contador.configure(text="CSV: " + destino, text_color=SUCCESS)

    def _html(self):
        res = self._resultado
        if not res or not res["groups"]:
            return
        destino = filedialog.asksaveasfilename(
            title="Guardar informe HTML", defaultextension=".html",
            initialfile="duplicados.html", filetypes=[("HTML", "*.html")])
        if not destino:
            return
        ndup = sum(len(g) - 1 for g in res["groups"])
        waste = sum(sum(r.size for r in g) - max(r.size for r in g)
                    for g in res["groups"])
        stats = [("archivos", res["total"]), ("grupos", len(res["groups"])),
                 ("duplicados", ndup), ("recuperable", imgdupe.human(waste))]
        try:
            imgdupe.write_html(destino, res["groups"], res["keepers"],
                               res["scores"], stats,
                               [r["ruta"] for r in self._rutas if r["incluido"]])
            webbrowser.open("file:///" + destino.replace("\\", "/"))
        except Exception as e:
            self._log("error", "No se pudo escribir el informe: %s" % e)

    def _deshacer(self):
        archivo = filedialog.askopenfilename(
            title="Elegir el _undo_*.json a revertir",
            filetypes=[("Registro de undo", "_undo_*.json"), ("JSON", "*.json")])
        if not archivo:
            return

        def fin(out):
            if out:
                n, total = out
                self._contador.configure(
                    text="Restaurados %d de %d" % (n, total), text_color=SUCCESS)

        self._correr_accion(
            lambda: engine.deshacer(archivo, self._log, self._progreso,
                                    self._cancel), fin)

    # ==================================================================
    #  ELIMINAR ARCHIVO (la seccion roja de DCP, sub-pestañas laterales)
    # ==================================================================
    def _armar_eliminar(self, raiz):
        raiz.columnconfigure(1, weight=1)
        raiz.rowconfigure(1, weight=1)

        cab = ctk.CTkFrame(raiz, fg_color=ERROR, corner_radius=0, height=34)
        cab.grid(row=0, column=0, columnspan=2, sticky="ew")
        ctk.CTkLabel(cab, text="  🗑  Eliminar archivo  ·  actua sobre los ARCHIVOS "
                               "MARCADOS en Archivos duplicados",
                     font=FONT_SMALL, text_color=BG_BASE,
                     anchor="w").pack(side="left", padx=8, pady=6)
        self._badge = ctk.CTkLabel(cab, text="0 Archivo(s) Marcado(s)",
                                   font=FONT_SMALL, text_color=BG_BASE)
        self._badge.pack(side="right", padx=12)

        lateral = ctk.CTkFrame(raiz, fg_color=BG_SURFACE, corner_radius=8, width=190)
        lateral.grid(row=1, column=0, sticky="nsw", padx=(12, 6), pady=10)
        lateral.grid_propagate(False)
        self._paneles_elim = {}
        self._botones_elim = {}
        contenido = ctk.CTkFrame(raiz, fg_color=BG_SURFACE, corner_radius=8)
        contenido.grid(row=1, column=1, sticky="nsew", padx=(0, 12), pady=10)

        def subtab(nombre):
            b = ctk.CTkButton(lateral, text=nombre, font=FONT_SMALL, anchor="w",
                              fg_color="transparent", text_color=TEXT,
                              hover_color=BG_OVERLAY,
                              command=lambda n=nombre: self._ir_elim(n))
            b.pack(fill="x", padx=8, pady=3)
            self._botones_elim[nombre] = b
            p = ctk.CTkFrame(contenido, fg_color="transparent")
            self._paneles_elim[nombre] = p
            return p

        # --- Eliminar archivos ---
        p = subtab("🗑  Eliminar archivos")
        ctk.CTkLabel(p, text="Eliminar archivos", font=FONT_TITLE,
                     text_color=ERROR, anchor="w").pack(fill="x", padx=14, pady=(12, 6))
        self._a_papelera = tk.BooleanVar(value=True)
        ctk.CTkCheckBox(p, text="Enviar borrados a la Papelera de reciclaje "
                                "(restaurables desde Windows)",
                        variable=self._a_papelera, font=FONT_SMALL,
                        text_color=TEXT, fg_color=ACCENT, hover_color=ACCENT,
                        checkmark_color=BG_BASE).pack(anchor="w", padx=16, pady=4)
        ctk.CTkButton(p, text="🗑  Eliminar archivos marcados", font=FONT_BODY,
                      fg_color=ERROR, text_color=BG_BASE, hover_color="#D06478",
                      command=self._eliminar_dcp).pack(anchor="w", padx=16, pady=10)

        # --- Mover / Copiar ---
        p = subtab("📂  Mover / Copiar")
        ctk.CTkLabel(p, text="Mover / Copiar archivos", font=FONT_TITLE,
                     text_color=ACCENT, anchor="w").pack(fill="x", padx=14, pady=(12, 6))
        fila = ctk.CTkFrame(p, fg_color="transparent")
        fila.pack(fill="x", padx=16, pady=2)
        ctk.CTkLabel(fila, text="Carpeta destino:", font=FONT_SMALL,
                     text_color=TEXT).pack(side="left", padx=(0, 6))
        self._dest_mc = tk.StringVar()
        ctk.CTkEntry(fila, textvariable=self._dest_mc, font=FONT_SMALL, width=380,
                     fg_color=BG_INPUT, border_color=BG_OVERLAY,
                     text_color=TEXT).pack(side="left", padx=(0, 6))
        ctk.CTkButton(fila, text="📁", width=36, font=FONT_SMALL,
                      fg_color=BG_OVERLAY, text_color=TEXT, hover_color=ACCENT,
                      command=lambda: self._dest_mc.set(
                          filedialog.askdirectory() or self._dest_mc.get())
                      ).pack(side="left")
        ctk.CTkLabel(p, text="Se reproduce la estructura de carpetas de origen "
                             "en el destino (como DCP).",
                     font=("Segoe UI", 10), text_color=SUBTEXT,
                     anchor="w").pack(fill="x", padx=16, pady=2)
        fila2 = ctk.CTkFrame(p, fg_color="transparent")
        fila2.pack(fill="x", padx=16, pady=8)
        ctk.CTkButton(fila2, text="Mover archivos (con undo)", font=FONT_SMALL,
                      fg_color=ACCENT, text_color=BG_BASE, hover_color=ACCENT_HOV,
                      command=self._mover_dcp).pack(side="left", padx=(0, 8))
        ctk.CTkButton(fila2, text="Copiar archivos", font=FONT_SMALL,
                      fg_color=BG_OVERLAY, text_color=TEXT, hover_color=BG_INPUT,
                      command=self._copiar_dcp).pack(side="left")

        # --- Renombrar ---
        p = subtab("✏  Renombrar")
        ctk.CTkLabel(p, text="Renombrar archivos", font=FONT_TITLE,
                     text_color=ACCENT, anchor="w").pack(fill="x", padx=14, pady=(12, 6))
        fila = ctk.CTkFrame(p, fg_color="transparent")
        fila.pack(fill="x", padx=16, pady=2)
        ctk.CTkLabel(fila, text="Prefijo:", font=FONT_SMALL, text_color=TEXT,
                     width=60, anchor="e").pack(side="left", padx=(0, 6))
        self._ren_pre = tk.StringVar()
        ctk.CTkEntry(fila, textvariable=self._ren_pre, font=FONT_SMALL, width=280,
                     fg_color=BG_INPUT, border_color=BG_OVERLAY,
                     text_color=TEXT).pack(side="left")
        fila2 = ctk.CTkFrame(p, fg_color="transparent")
        fila2.pack(fill="x", padx=16, pady=2)
        ctk.CTkLabel(fila2, text="Sufijo:", font=FONT_SMALL, text_color=TEXT,
                     width=60, anchor="e").pack(side="left", padx=(0, 6))
        self._ren_suf = tk.StringVar(value="_DUPLICATE")
        ctk.CTkEntry(fila2, textvariable=self._ren_suf, font=FONT_SMALL, width=280,
                     fg_color=BG_INPUT, border_color=BG_OVERLAY,
                     text_color=TEXT).pack(side="left")
        ctk.CTkButton(p, text="✏  Renombrar archivos marcados (con undo)",
                      font=FONT_SMALL, fg_color=ACCENT, text_color=BG_BASE,
                      hover_color=ACCENT_HOV,
                      command=self._renombrar_dcp).pack(anchor="w", padx=16, pady=10)

        # --- Exportar ---
        p = subtab("📤  Exportar")
        ctk.CTkLabel(p, text="Exportar", font=FONT_TITLE, text_color=ACCENT,
                     anchor="w").pack(fill="x", padx=14, pady=(12, 6))
        ctk.CTkButton(p, text="Exportar la lista de duplicados a CSV…",
                      font=FONT_SMALL, fg_color=BG_OVERLAY, text_color=TEXT,
                      hover_color=BG_INPUT,
                      command=self._csv).pack(anchor="w", padx=16, pady=4)
        ctk.CTkButton(p, text="Informe HTML con miniaturas…",
                      font=FONT_SMALL, fg_color=BG_OVERLAY, text_color=TEXT,
                      hover_color=BG_INPUT,
                      command=self._html).pack(anchor="w", padx=16, pady=4)
        ctk.CTkButton(p, text="Deshacer un movimiento/renombrado…",
                      font=FONT_SMALL, fg_color=BG_OVERLAY, text_color=TEXT,
                      hover_color=BG_INPUT,
                      command=self._deshacer).pack(anchor="w", padx=16, pady=4)

        self._ir_elim("🗑  Eliminar archivos")

    def _ir_elim(self, nombre):
        for n, b in self._botones_elim.items():
            b.configure(fg_color=ACCENT if n == nombre else "transparent",
                        text_color=BG_BASE if n == nombre else TEXT)
        for p in self._paneles_elim.values():
            p.pack_forget()
        self._paneles_elim[nombre].pack(fill="both", expand=True)

    def _refrescar_badges(self):
        v = self._victimas()
        peso = sum(r.size for r in v)
        self._badge.configure(text="%d Archivo(s) Marcado(s)  (%s)"
                              % (len(v), imgdupe.human(peso)))

    def _eliminar_dcp(self):
        if self._a_papelera.get():
            self._eliminar()
            return
        v = self._victimas()
        if not v:
            messagebox.showinfo(APP_TITLE, "No hay archivos marcados.")
            return
        if not messagebox.askyesno(
                "Eliminar DEFINITIVO",
                "BORRAR %d archivo(s) sin pasar por la Papelera?\n"
                "Esto es IRREVERSIBLE." % len(v), icon="warning", default="no"):
            return

        def fin(out):
            if out is not None:
                self._tras_accion(v)
                self._refrescar_badges()

        self._correr_accion(
            lambda: engine.borrar(v, self._log, self._progreso, self._cancel,
                                  papelera=False), fin)

    def _mover_dcp(self):
        if self._dest_mc.get().strip():
            v = self._victimas()
            if not v:
                messagebox.showinfo(APP_TITLE, "No hay archivos marcados.")
                return

            def fin(out):
                if out:
                    self._tras_accion(v)
                    self._refrescar_badges()

            destino = self._dest_mc.get().strip()
            self._correr_accion(
                lambda: engine.mover(v, destino, self._log, self._progreso,
                                     self._cancel), fin)
        else:
            self._mover()

    def _copiar_dcp(self):
        v = self._victimas()
        if not v:
            messagebox.showinfo(APP_TITLE, "No hay archivos marcados.")
            return
        destino = self._dest_mc.get().strip() or filedialog.askdirectory()
        if not destino:
            return

        def fin(out):
            if out is not None:
                self._contador.configure(text="Copiados %d (originales intactos)"
                                         % out, text_color=SUCCESS)

        self._correr_accion(
            lambda: engine.copiar(v, destino, self._log, self._progreso,
                                  self._cancel), fin)

    def _renombrar_dcp(self):
        v = self._victimas()
        if not v:
            messagebox.showinfo(APP_TITLE, "No hay archivos marcados.")
            return
        pre = self._ren_pre.get().strip()
        suf = self._ren_suf.get().strip()
        if not pre and not suf:
            messagebox.showinfo(APP_TITLE, "Escribe un prefijo o un sufijo.")
            return

        def fin(out):
            if out:
                self._tras_accion(v)
                self._refrescar_badges()

        self._correr_accion(
            lambda: engine.renombrar(v, pre, suf, self._log, self._progreso,
                                     self._cancel), fin)

    # ==================================================================
    #  HERRAMIENTAS (carpetas vacias / hash / unidades)
    # ==================================================================
    def _armar_herramientas(self, raiz):
        raiz.columnconfigure(1, weight=1)
        raiz.rowconfigure(0, weight=1)
        lateral = ctk.CTkFrame(raiz, fg_color=BG_SURFACE, corner_radius=8, width=190)
        lateral.grid(row=0, column=0, sticky="nsw", padx=(12, 6), pady=10)
        lateral.grid_propagate(False)
        contenido = ctk.CTkFrame(raiz, fg_color=BG_SURFACE, corner_radius=8)
        contenido.grid(row=0, column=1, sticky="nsew", padx=(0, 12), pady=10)
        contenido.columnconfigure(0, weight=1)
        contenido.rowconfigure(1, weight=1)
        self._paneles_her = {}
        self._botones_her = {}

        def subtab(nombre):
            b = ctk.CTkButton(lateral, text=nombre, font=FONT_SMALL, anchor="w",
                              fg_color="transparent", text_color=TEXT,
                              hover_color=BG_OVERLAY,
                              command=lambda n=nombre: self._ir_her(n))
            b.pack(fill="x", padx=8, pady=3)
            self._botones_her[nombre] = b
            p = ctk.CTkFrame(contenido, fg_color="transparent")
            self._paneles_her[nombre] = p
            return p

        # --- carpetas vacias ---
        p = subtab("📁  Carpetas vacias")
        fila = ctk.CTkFrame(p, fg_color="transparent")
        fila.pack(fill="x", padx=14, pady=(12, 4))
        ctk.CTkLabel(fila, text="Ruta:", font=FONT_SMALL,
                     text_color=TEXT).pack(side="left", padx=(0, 6))
        self._vac_ruta = tk.StringVar()
        ctk.CTkEntry(fila, textvariable=self._vac_ruta, font=FONT_SMALL, width=380,
                     fg_color=BG_INPUT, border_color=BG_OVERLAY,
                     text_color=TEXT).pack(side="left", padx=(0, 6))
        ctk.CTkButton(fila, text="📁", width=36, font=FONT_SMALL,
                      fg_color=BG_OVERLAY, text_color=TEXT, hover_color=ACCENT,
                      command=lambda: self._vac_ruta.set(
                          filedialog.askdirectory() or self._vac_ruta.get())
                      ).pack(side="left", padx=(0, 6))
        ctk.CTkButton(fila, text="▶ Analizar", font=FONT_SMALL,
                      fg_color=ACCENT, text_color=BG_BASE, hover_color=ACCENT_HOV,
                      command=self._buscar_vacias).pack(side="left", padx=(0, 6))
        ctk.CTkButton(fila, text="Eliminar vacias", font=FONT_SMALL,
                      fg_color=BG_OVERLAY, text_color=ERROR, hover_color=BG_INPUT,
                      command=self._eliminar_vacias).pack(side="left")
        self._vac_lista = tk.Listbox(p, bg=BG_INPUT, fg=TEXT, relief="flat", bd=0,
                                     font=("Segoe UI", 10), height=18,
                                     selectbackground=ACCENT,
                                     selectforeground=BG_BASE, highlightthickness=0)
        self._vac_lista.pack(fill="both", expand=True, padx=14, pady=(4, 12))

        # --- herramienta hash ---
        p = subtab("🔑  Herramienta hash")
        fila = ctk.CTkFrame(p, fg_color="transparent")
        fila.pack(fill="x", padx=14, pady=(12, 4))
        ctk.CTkLabel(fila, text="Hash:", font=FONT_SMALL,
                     text_color=TEXT).pack(side="left", padx=(0, 6))
        self._hash_tool = tk.StringVar(value="SHA-256")
        ctk.CTkOptionMenu(fila, values=["MD5", "SHA-1", "SHA-256", "SHA-512",
                                        "Blake2b", "CRC32"],
                          variable=self._hash_tool, font=FONT_SMALL, width=110,
                          fg_color=BG_INPUT, button_color=BG_OVERLAY,
                          button_hover_color=ACCENT, dropdown_fg_color=BG_INPUT,
                          text_color=TEXT).pack(side="left", padx=(0, 8))
        ctk.CTkButton(fila, text="Elegir archivos…", font=FONT_SMALL,
                      fg_color=ACCENT, text_color=BG_BASE, hover_color=ACCENT_HOV,
                      command=self._hashear_archivos).pack(side="left")
        self._hash_salida = tk.Text(p, bg=BG_INPUT, fg=TEXT, relief="flat", bd=0,
                                    font=("Consolas", 10), height=20, wrap="none",
                                    state="disabled")
        self._hash_salida.pack(fill="both", expand=True, padx=14, pady=(4, 12))

        # --- buscar por nombre (Search and match de DCP) ---
        p = subtab("🔎  Buscar por nombre")
        fila = ctk.CTkFrame(p, fg_color="transparent")
        fila.pack(fill="x", padx=14, pady=(12, 2))
        ctk.CTkLabel(fila, text="Busco los archivos de:", font=FONT_SMALL,
                     text_color=TEXT, width=150,
                     anchor="e").pack(side="left", padx=(0, 6))
        self._bn_a = tk.StringVar()
        ctk.CTkEntry(fila, textvariable=self._bn_a, font=FONT_SMALL, width=380,
                     fg_color=BG_INPUT, border_color=BG_OVERLAY,
                     text_color=TEXT).pack(side="left", padx=(0, 6))
        ctk.CTkButton(fila, text="📁", width=36, font=FONT_SMALL,
                      fg_color=BG_OVERLAY, text_color=TEXT, hover_color=ACCENT,
                      command=lambda: self._bn_a.set(
                          filedialog.askdirectory() or self._bn_a.get())
                      ).pack(side="left")
        fila2 = ctk.CTkFrame(p, fg_color="transparent")
        fila2.pack(fill="x", padx=14, pady=2)
        ctk.CTkLabel(fila2, text="Dentro de:", font=FONT_SMALL,
                     text_color=TEXT, width=150,
                     anchor="e").pack(side="left", padx=(0, 6))
        self._bn_b = tk.StringVar()
        ctk.CTkEntry(fila2, textvariable=self._bn_b, font=FONT_SMALL, width=380,
                     fg_color=BG_INPUT, border_color=BG_OVERLAY,
                     text_color=TEXT).pack(side="left", padx=(0, 6))
        ctk.CTkButton(fila2, text="📁", width=36, font=FONT_SMALL,
                      fg_color=BG_OVERLAY, text_color=TEXT, hover_color=ACCENT,
                      command=lambda: self._bn_b.set(
                          filedialog.askdirectory() or self._bn_b.get())
                      ).pack(side="left")
        fila3 = ctk.CTkFrame(p, fg_color="transparent")
        fila3.pack(fill="x", padx=14, pady=(4, 2))
        self._bn_ext = tk.BooleanVar(value=False)
        ctk.CTkCheckBox(fila3, text="Comparar CON extension",
                        variable=self._bn_ext, font=FONT_SMALL, text_color=TEXT,
                        fg_color=ACCENT, hover_color=ACCENT,
                        checkmark_color=BG_BASE).pack(side="left", padx=(156, 10))
        ctk.CTkButton(fila3, text="🔎 Buscar", font=FONT_SMALL, width=110,
                      fg_color=ACCENT, text_color=BG_BASE, hover_color=ACCENT_HOV,
                      command=self._buscar_nombres).pack(side="left")
        self._bn_salida = tk.Text(p, bg=BG_INPUT, fg=TEXT, relief="flat", bd=0,
                                  font=("Consolas", 10), height=18, wrap="none",
                                  state="disabled")
        self._bn_salida.tag_configure("si", foreground=SUCCESS)
        self._bn_salida.tag_configure("no", foreground=WARNING)
        self._bn_salida.pack(fill="both", expand=True, padx=14, pady=(4, 12))

        # --- unidades ---
        p = subtab("💽  Unidades")
        self._uni_texto = ctk.CTkLabel(p, text="", font=("Consolas", 11),
                                       text_color=TEXT, justify="left", anchor="nw")
        self._uni_texto.pack(fill="both", expand=True, padx=14, pady=12)

        self._ir_her("📁  Carpetas vacias")

    def _ir_her(self, nombre):
        for n, b in self._botones_her.items():
            b.configure(fg_color=ACCENT if n == nombre else "transparent",
                        text_color=BG_BASE if n == nombre else TEXT)
        for p in self._paneles_her.values():
            p.pack_forget()
        self._paneles_her[nombre].pack(fill="both", expand=True)
        if "Unidades" in nombre:
            self._refrescar_unidades()

    def _buscar_vacias(self):
        ruta = self._vac_ruta.get().strip()
        if not ruta or not os.path.isdir(ruta):
            messagebox.showinfo(APP_TITLE, "Elige una ruta valida.")
            return
        self._vac_lista.delete(0, "end")
        for d in engine.carpetas_vacias(ruta):
            self._vac_lista.insert("end", d)
        if not self._vac_lista.size():
            self._vac_lista.insert("end", "(sin carpetas vacias)")

    def _eliminar_vacias(self):
        vacias = [v for v in self._vac_lista.get(0, "end")
                  if os.path.isdir(v)]
        if not vacias:
            return
        if not messagebox.askyesno("Carpetas vacias",
                                   "Eliminar %d carpeta(s) vacia(s)?" % len(vacias)):
            return
        n = engine.eliminar_carpetas(vacias, self._log)
        self._buscar_vacias()
        messagebox.showinfo("Carpetas vacias", "%d carpeta(s) eliminada(s)." % n)

    def _hashear_archivos(self):
        rutas = filedialog.askopenfilenames(title="Archivos a hashear")
        if not rutas:
            return
        mapa = {"MD5": "md5", "SHA-1": "sha1", "SHA-256": "sha256",
                "SHA-512": "sha512", "Blake2b": "blake2b", "CRC32": "crc32"}
        metodo = mapa[self._hash_tool.get()]
        self._hash_salida.configure(state="normal")
        self._hash_salida.delete("1.0", "end")
        for ruta in rutas:
            try:
                h = engine._hash_archivo(ruta, metodo)
            except OSError as e:
                h = "ERROR: %s" % e
            self._hash_salida.insert("end", "%s\n  %s\n\n"
                                     % (os.path.basename(ruta), h))
        self._hash_salida.configure(state="disabled")

    def _buscar_nombres(self):
        a = self._bn_a.get().strip()
        b = self._bn_b.get().strip()
        if not os.path.isdir(a) or not os.path.isdir(b):
            messagebox.showinfo(APP_TITLE, "Elige las dos carpetas.")
            return
        filas = engine.buscar_nombres(a, b, self._bn_ext.get())
        t = self._bn_salida
        t.configure(state="normal")
        t.delete("1.0", "end")
        hallados = 0
        for ruta, coincidencias in filas:
            nombre = os.path.basename(ruta)
            if coincidencias:
                hallados += 1
                t.insert("end", "SI ESTA   %-32s ->  %s\n"
                         % (nombre, os.path.relpath(coincidencias[0], b)), "si")
                for extra in coincidencias[1:4]:
                    t.insert("end", "          %-32s     (tambien: %s)\n"
                             % ("", os.path.relpath(extra, b)), "si")
            else:
                t.insert("end", "NO ESTA   %s\n" % nombre, "no")
        t.insert("end", "\n%d de %d encontrados en %s\n"
                 % (hallados, len(filas), b))
        t.configure(state="disabled")

    def _refrescar_unidades(self):
        import shutil as _sh
        import string
        lineas = ["%-8s %12s %12s %12s" % ("Unidad", "Total", "Usado", "Libre"),
                  "-" * 50]
        for letra in string.ascii_uppercase:
            raiz = letra + ":\\"
            if os.path.exists(raiz):
                try:
                    u = _sh.disk_usage(raiz)
                    lineas.append("%-8s %12s %12s %12s"
                                  % (raiz, imgdupe.human(u.total),
                                     imgdupe.human(u.used), imgdupe.human(u.free)))
                except OSError:
                    pass
        self._uni_texto.configure(text="\n".join(lineas))

    # ==================================================================
    #  OPCIONES
    # ==================================================================
    def _armar_opciones(self, raiz):
        marco = ctk.CTkFrame(raiz, fg_color=BG_SURFACE, corner_radius=8)
        marco.pack(fill="x", padx=12, pady=10)
        ctk.CTkLabel(marco, text="General", font=FONT_TITLE, text_color=ACCENT,
                     anchor="w").pack(fill="x", padx=14, pady=(8, 4))
        fila = ctk.CTkFrame(marco, fg_color="transparent")
        fila.pack(fill="x", padx=14, pady=(0, 10))
        ctk.CTkButton(fila, text="Borrar cache de imagenes", font=FONT_SMALL,
                      fg_color=BG_OVERLAY, text_color=TEXT, hover_color=BG_INPUT,
                      command=self._borrar_cache).pack(side="left", padx=(0, 8))
        ctk.CTkButton(fila, text="Abrir carpeta del cache", font=FONT_SMALL,
                      fg_color=BG_OVERLAY, text_color=TEXT, hover_color=BG_INPUT,
                      command=lambda: os.startfile(
                          os.path.join(os.path.expanduser("~"), ".imgdupe"))
                      ).pack(side="left")
        ctk.CTkLabel(marco, text="  El cache (~\\.imgdupe\\cache.db) guarda los hashes "
                                 "de imagen: los re-escaneos solo analizan lo nuevo.",
                     font=("Segoe UI", 10), text_color=SUBTEXT,
                     anchor="w").pack(fill="x", padx=14, pady=(0, 10))

        marco2 = ctk.CTkFrame(raiz, fg_color=BG_SURFACE, corner_radius=8)
        marco2.pack(fill="x", padx=12, pady=(0, 10))
        ctk.CTkLabel(marco2, text="Acerca de", font=FONT_TITLE, text_color=ACCENT,
                     anchor="w").pack(fill="x", padx=14, pady=(8, 4))
        ctk.CTkLabel(
            marco2,
            text=("Duplicate Files %s  ·  copia mejorada de Duplicate Cleaner Pro\n\n"
                  "Construido con:\n"
                  "  Python + customtkinter (GUI)\n"
                  "  Pillow + numpy (motor visual dHash/pHash/SSIM)\n"
                  "  FFmpeg via imageio-ffmpeg (modos Audio y Video)\n"
                  "  SQLite (cache de hashes)  ·  send2trash (Papelera)\n"
                  "  tkinterdnd2 (arrastrar y soltar)") % APP_VERSION,
            font=("Consolas", 11), text_color=TEXT, justify="left",
            anchor="w").pack(fill="x", padx=14, pady=(0, 12))

    def _borrar_cache(self):
        ruta = os.path.join(os.path.expanduser("~"), ".imgdupe", "cache.db")
        try:
            if os.path.exists(ruta):
                os.remove(ruta)
            messagebox.showinfo("Cache", "Cache borrado. El proximo analisis de "
                                         "imagenes hashea todo de nuevo.")
        except OSError as e:
            messagebox.showerror("Cache", "No se pudo borrar: %s" % e)
