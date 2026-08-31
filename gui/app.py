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

import os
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
    FONT_BODY, FONT_SMALL, FONT_TITLE,
)

APP_TITLE = "Duplicate Files"
APP_VERSION = "2.2.3"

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
        self.minsize(1150, 740)
        self._center(1280, 860)

        self._busy = False
        self._cancel = threading.Event()
        self._resultado = None
        self._marcas = set()            # rutas marcadas para accion
        self._dirs_protegidos = []      # carpetas cuyo contenido NUNCA se marca
        self._iid_info = {}
        self._modo = "Imagen"
        self._lockable = []

        self._build()

    def _center(self, w, h):
        self.update_idletasks()
        self.geometry(f"{w}x{h}+{(self.winfo_screenwidth() - w) // 2}"
                      f"+{(self.winfo_screenheight() - h) // 2}")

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

        self._barra = ctk.CTkProgressBar(raiz, height=10, corner_radius=5,
                                         progress_color=ACCENT, fg_color=BG_OVERLAY)
        self._barra.set(0)
        self._barra.grid(row=2, column=0, sticky="ew", padx=40, pady=(10, 2))
        self._etapa = ctk.CTkLabel(raiz, text="", font=FONT_SMALL,
                                   text_color=SUBTEXT)
        self._etapa.grid(row=3, column=0)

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

    # -- resumen grafico del final del analisis (como el de DCP) --------

    _COLORES_TORTA = ["#89B4FA", "#A6E3A1", "#F9E2AF", "#F38BA8",
                      "#CBA6F7", "#94E2D5", "#FAB387", "#6C7086"]

    def _torta(self, master, titulo, datos):
        """datos: [(etiqueta, bytes, color)]. Torta en Canvas + leyenda."""
        cont = ctk.CTkFrame(master, fg_color=BG_SURFACE, corner_radius=8)
        ctk.CTkLabel(cont, text=titulo, font=FONT_SMALL,
                     text_color=ACCENT).pack(pady=(10, 2))
        lienzo = tk.Canvas(cont, width=150, height=150, bg=BG_SURFACE,
                           highlightthickness=0)
        lienzo.pack(padx=16, pady=4)
        total = sum(v for _e, v, _c in datos) or 1
        angulo = 90.0
        for _e, v, c in datos:
            ext = 360.0 * v / total
            if ext >= 359.9:
                lienzo.create_oval(8, 8, 142, 142, fill=c, outline=BG_SURFACE)
            elif ext > 0.4:
                lienzo.create_arc(8, 8, 142, 142, start=angulo, extent=-ext,
                                  fill=c, outline=BG_SURFACE)
            angulo -= ext
        for e, v, c in datos:
            fila = ctk.CTkFrame(cont, fg_color="transparent")
            fila.pack(anchor="w", padx=14)
            tk.Canvas(fila, width=10, height=10, bg=c,
                      highlightthickness=0).pack(side="left", padx=(0, 6))
            ctk.CTkLabel(fila, text="%s  %s  (%.0f%%)"
                         % (e, imgdupe.human(v), 100.0 * v / total),
                         font=("Consolas", 10), text_color=TEXT).pack(side="left")
        ctk.CTkFrame(cont, fg_color="transparent", height=8).pack()
        return cont

    def _pintar_resumen_final(self, res, segundos):
        for w in self._panel_fin.winfo_children():
            w.destroy()

        ndup = sum(len(g) - 1 for g in res["groups"])
        waste = sum(sum(r.size for r in g if r is not k)
                    for g, k in zip(res["groups"], res["keepers"]))
        total_bytes = res.get("total_bytes", 0)

        # torta 1: tipo de archivo por peso (top 5 + otros)
        ext_stats = res.get("ext_stats") or {}
        orden = sorted(ext_stats.items(), key=lambda kv: -kv[1][1])
        datos_tipo = []
        for i, (ext, (_n, peso)) in enumerate(orden[:5]):
            datos_tipo.append((ext.upper(), peso, self._COLORES_TORTA[i]))
        resto = sum(p for _e, (_n, p) in orden[5:])
        if resto:
            datos_tipo.append(("otros", resto, self._COLORES_TORTA[-1]))
        if datos_tipo:
            self._torta(self._panel_fin, "Tipo de archivo",
                        datos_tipo).pack(side="left", padx=8, anchor="n")

        # torta 2: cuanto del peso analizado es recuperable
        if total_bytes:
            self._torta(self._panel_fin, "Duplicados", [
                ("recuperable", waste, ERROR),
                ("unico", max(0, total_bytes - waste), SUCCESS),
            ]).pack(side="left", padx=8, anchor="n")

        self._stats = ctk.CTkLabel(
            self._panel_fin, font=("Consolas", 12), text_color=SUCCESS,
            justify="left", anchor="w",
            text=("Analisis terminado en %.1f s\n\n"
                  "  %d archivos analizados  (%s)\n"
                  "  %d grupos de duplicados\n"
                  "  %d archivos duplicados\n"
                  "  %s recuperables\n"
                  "  %d ilegibles"
                  % (segundos, res["total"], imgdupe.human(total_bytes),
                     len(res["groups"]), ndup, imgdupe.human(waste),
                     len(res["bad"]))))
        self._stats.pack(side="left", padx=18, anchor="n", pady=8)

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

    def _set_busy(self, busy):
        self._busy = busy
        estado = "disabled" if busy else "normal"
        for w in self._lockable:
            try:
                w.configure(state=estado)
            except Exception:
                pass
        self._btn_analizar.configure(state=estado)
        self._btn_cancelar.configure(state="normal" if busy else "disabled")

    def _log(self, nivel, msg):
        colores = {"info": SUBTEXT, "success": SUCCESS, "warning": WARNING,
                   "error": ERROR, "debug": SUBTEXT}
        self.after(0, lambda: self._etapa.configure(
            text=msg.strip(), text_color=colores.get(nivel, SUBTEXT)))

    def _progreso(self, hecho, total, etapa):
        def _set():
            if total:
                self._barra.set(hecho / total)
            self._etapa.configure(text="%s…  %d / %d" % (etapa, hecho, total),
                                  text_color=SUBTEXT)
        self.after(0, _set)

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
            try:
                res = funcion(cfg, self._log, self._progreso, self._cancel)
                if res is not None:
                    res = engine.refinar(res, opciones, cfg["keep"])
            except Exception as e:
                self._log("error", "Error inesperado: %s" % e)
                res = None
            def fin():
                self._set_busy(False)
                self._resultado = res
                if res is None:
                    self._etapa.configure(text="Cancelado.", text_color=WARNING)
                    return
                self._barra.set(1)
                self._pintar_resumen_final(res, time.time() - t0)
                # siempre activo tras un analisis: con 0 duplicados
                # parecia un boton muerto (resultados muestra
                # "Sin resultados" perfectamente)
                self._btn_ver.configure(state="normal")
                self._pintar_resultados()
                self._actualizar_nav()
                # como DCP: quedarse mostrando el resumen grafico del
                # analisis; a resultados se va con "Ir a resultados"
            self.after(0, fin)

        threading.Thread(target=trabajo, daemon=True).start()

    # ==================================================================
    #  4) RESULTADOS (marcado estilo DCP)
    # ==================================================================
    def _armar_resultados(self, raiz):
        raiz.columnconfigure(1, weight=1)
        raiz.rowconfigure(0, weight=1)

        # --- Asistente de Seleccion ---
        asis = ctk.CTkFrame(raiz, fg_color=BG_SURFACE, corner_radius=8, width=280)
        asis.grid(row=0, column=0, sticky="nsw", padx=(12, 6), pady=(6, 4))
        asis.grid_propagate(False)
        ctk.CTkLabel(asis, text="Asistente de Seleccion", font=FONT_TITLE,
                     text_color=ACCENT, anchor="w").pack(fill="x", padx=12,
                                                         pady=(10, 6))
        ctk.CTkLabel(asis, text="Seleccionar por grupo", font=FONT_SMALL,
                     text_color=SUBTEXT, anchor="w").pack(fill="x", padx=12)
        ctk.CTkButton(asis, text="Marcar todos menos uno por grupo",
                      font=FONT_SMALL, fg_color=ACCENT, text_color=BG_BASE,
                      hover_color=ACCENT_HOV,
                      command=self._marcar_por_grupo).pack(fill="x", padx=12, pady=4)
        ctk.CTkLabel(asis, text="(conserva segun la preferencia elegida\n"
                               "en Criterios)", font=("Segoe UI", 10),
                     text_color=SUBTEXT, justify="left",
                     anchor="w").pack(fill="x", padx=12)

        ctk.CTkLabel(asis, text="Seleccionar por patron de texto", font=FONT_SMALL,
                     text_color=SUBTEXT, anchor="w").pack(fill="x", padx=12,
                                                          pady=(12, 2))
        self._patron = tk.StringVar()
        ctk.CTkEntry(asis, textvariable=self._patron, font=FONT_SMALL,
                     fg_color=BG_INPUT, border_color=BG_OVERLAY,
                     placeholder_text="ej: copia",
                     text_color=TEXT).pack(fill="x", padx=12)
        ctk.CTkButton(asis, text="Marcar los que lo contengan", font=FONT_SMALL,
                      fg_color=BG_OVERLAY, text_color=TEXT, hover_color=BG_INPUT,
                      command=self._marcar_por_texto).pack(fill="x", padx=12, pady=4)

        ctk.CTkLabel(asis, text="Seleccionar por ubicacion", font=FONT_SMALL,
                     text_color=SUBTEXT, anchor="w").pack(fill="x", padx=12,
                                                          pady=(12, 2))
        self._carpeta_sel = tk.StringVar(value="")
        self._menu_carpetas = ctk.CTkOptionMenu(
            asis, values=["(sin resultados)"], variable=self._carpeta_sel,
            font=("Segoe UI", 10), fg_color=BG_INPUT, button_color=BG_OVERLAY,
            button_hover_color=ACCENT, dropdown_fg_color=BG_INPUT, text_color=TEXT)
        self._menu_carpetas.pack(fill="x", padx=12)
        ctk.CTkButton(asis, text="Marcar todo lo de esa carpeta", font=FONT_SMALL,
                      fg_color=BG_OVERLAY, text_color=TEXT, hover_color=BG_INPUT,
                      command=self._marcar_por_carpeta).pack(fill="x", padx=12, pady=4)

        fila = ctk.CTkFrame(asis, fg_color="transparent")
        fila.pack(fill="x", padx=12, pady=(14, 4))
        ctk.CTkButton(fila, text="Desmarcar todo", font=FONT_SMALL, width=120,
                      fg_color=BG_OVERLAY, text_color=TEXT, hover_color=BG_INPUT,
                      command=self._desmarcar_todo).pack(side="left", padx=(0, 6))
        ctk.CTkButton(fila, text="Invertir", font=FONT_SMALL, width=90,
                      fg_color=BG_OVERLAY, text_color=TEXT, hover_color=BG_INPUT,
                      command=self._invertir_marcas).pack(side="left")
        ctk.CTkLabel(asis, text="Proteccion automatica: nunca queda un\n"
                               "grupo con TODOS sus archivos marcados.",
                     font=("Segoe UI", 10), text_color=SUCCESS, justify="left",
                     anchor="w").pack(fill="x", padx=12, pady=(10, 4))
        ctk.CTkLabel(asis, text="Clic en ☐/☒ marca · Espacio marca\nDoble clic abre el archivo",
                     font=("Segoe UI", 10), text_color=SUBTEXT, justify="left",
                     anchor="w").pack(fill="x", padx=12, side="bottom", pady=8)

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

        cont = ctk.CTkFrame(raiz, fg_color=BG_SURFACE, corner_radius=8)
        cont.grid(row=0, column=1, sticky="nsew", padx=(0, 6), pady=(6, 4))
        cont.columnconfigure(0, weight=1)
        cont.rowconfigure(0, weight=1)
        cols = ("carpeta", "peso", "fecha", "detalle")
        self._tree = ttk.Treeview(cont, columns=cols, show="tree headings",
                                  selectmode="browse", style="Dup.Treeview")
        for cid, texto, ancho, alin in (
                ("#0", "Archivo (☐ = clic para marcar)", 340, "w"),
                ("carpeta", "Carpeta", 240, "w"), ("peso", "Peso", 80, "e"),
                ("fecha", "Fecha", 90, "center"), ("detalle", "Detalle", 110, "center")):
            self._tree.heading(cid, text=texto)
            self._tree.column(cid, width=ancho, anchor=alin,
                              stretch=(cid in ("#0", "carpeta")))
        vs = ttk.Scrollbar(cont, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=vs.set)
        self._tree.grid(row=0, column=0, sticky="nsew", padx=(2, 0), pady=2)
        vs.grid(row=0, column=1, sticky="ns")
        self._tree.tag_configure("grupo", foreground=ACCENT)
        self._tree.tag_configure("normal", foreground=TEXT)
        self._tree.tag_configure("protegido", foreground=SUCCESS)
        self._tree.tag_configure("marcado", foreground=WARNING,
                                 font=("Segoe UI", 10, "overstrike"))
        self._tree.bind("<Button-1>", self._click_tree)
        self._tree.bind("<space>", self._toggle_seleccion)
        self._tree.bind("<Double-Button-1>", self._abrir_seleccion)
        self._tree.bind("<<TreeviewSelect>>", self._al_seleccionar)

        # --- vista previa ---
        panel = ctk.CTkFrame(raiz, fg_color=BG_SURFACE, corner_radius=8, width=290)
        panel.grid(row=0, column=2, sticky="nsw", padx=(0, 12), pady=(6, 4))
        panel.grid_propagate(False)
        ctk.CTkLabel(panel, text="Vista previa", font=FONT_SMALL,
                     text_color=SUBTEXT).pack(anchor="w", padx=12, pady=(8, 2))
        self._preview = ctk.CTkLabel(panel, text="(clic en un archivo)",
                                     font=FONT_SMALL, text_color=SUBTEXT)
        self._preview.pack(padx=10, pady=4)
        self._preview_meta = ctk.CTkLabel(panel, text="", font=("Consolas", 10),
                                          text_color=SUBTEXT, justify="left",
                                          anchor="w", wraplength=260)
        self._preview_meta.pack(fill="x", padx=12, pady=(2, 8))

        # --- barra de acciones ---
        pie = ctk.CTkFrame(raiz, fg_color="transparent")
        pie.grid(row=1, column=0, columnspan=3, sticky="ew", padx=12, pady=(0, 8))
        pie.columnconfigure(0, weight=1)
        self._contador = ctk.CTkLabel(pie, text="0 archivo(s) marcado(s)",
                                      font=FONT_SMALL, text_color=SUBTEXT,
                                      anchor="w")
        self._contador.grid(row=0, column=0, sticky="ew")
        for col, (texto, cmd, fg, tcol) in enumerate((
                ("Eliminar (Papelera)…", self._eliminar, BG_OVERLAY, ERROR),
                ("Mover…", self._mover, ACCENT, BG_BASE),
                ("Renombrar…", self._renombrar, BG_OVERLAY, TEXT),
                ("CSV…", self._csv, BG_OVERLAY, TEXT),
                ("Informe HTML…", self._html, BG_OVERLAY, TEXT),
                ("Deshacer…", self._deshacer, BG_OVERLAY, TEXT)), start=1):
            ctk.CTkButton(pie, text=texto, font=FONT_SMALL,
                          fg_color=fg, text_color=tcol,
                          hover_color=ACCENT_HOV if fg == ACCENT else BG_INPUT,
                          command=cmd).grid(row=0, column=col, padx=3)

    # ------------------------------------------------------------------
    #  pintado y marcado
    # ------------------------------------------------------------------
    def _pintar_resultados(self):
        self._tree.delete(*self._tree.get_children())
        self._iid_info = {}
        # la vista previa siempre arranca limpia: si no, queda mostrando
        # un archivo del analisis anterior (parece "cache" pero es UI)
        self._preview.configure(image=None, text="(clic en un archivo)")
        self._preview.image = None
        self._preview_meta.configure(text="")
        res = self._resultado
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

    def _refrescar_contador(self):
        peso = sum(r.size for _gi, r in self._iid_info.values()
                   if r.path in self._marcas)
        self._contador.configure(
            text="%d archivo(s) marcado(s)  (%s)"
            % (len(self._marcas), imgdupe.human(peso)),
            text_color=WARNING if self._marcas else SUBTEXT)

    def _proteger(self):
        """Nunca dejar un grupo con todos sus archivos marcados: se
        desmarca el preferido segun la regla elegida."""
        import re
        res = self._resultado
        keep_mode = _PREFERENCIAS[self._preferencia.get()]
        for g in res["groups"]:
            if all(r.path in self._marcas for r in g):
                mantener = imgdupe.pick_keeper(g, keep_mode, None)
                self._marcas.discard(mantener.path)

    def _marcar_por_grupo(self):
        if not self._resultado:
            return
        keep_mode = _PREFERENCIAS[self._preferencia.get()]
        for g in self._resultado["groups"]:
            mantener = imgdupe.pick_keeper(g, keep_mode, None)
            for r in g:
                if r is mantener:
                    self._marcas.discard(r.path)
                else:
                    self._marcas.add(r.path)
        self._sanear_marcas()
        self._refrescar_todo()

    def _marcar_por_texto(self):
        t = self._patron.get().strip().lower()
        if not t or not self._resultado:
            return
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
        for g in self._resultado["groups"]:
            for r in g:
                if os.path.dirname(r.path) == c:
                    self._marcas.add(r.path)
        self._sanear_marcas()
        self._refrescar_todo()

    def _desmarcar_todo(self):
        self._marcas.clear()
        self._refrescar_todo()

    def _invertir_marcas(self):
        if not self._resultado:
            return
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
        _gi, r = self._iid_info[iid]
        if self._es_protegido(r.path):
            self._contador.configure(
                text="🛡 Ese archivo esta en una ruta PROTEGIDA: no se puede marcar.",
                text_color=WARNING)
            return
        if r.path in self._marcas:
            self._marcas.discard(r.path)
        else:
            self._marcas.add(r.path)
            self._sanear_marcas()
        self._refrescar_todo()

    def _al_seleccionar(self, _ev=None):
        sel = self._tree.selection()
        if not sel or sel[0] not in self._iid_info:
            return
        _gi, r = self._iid_info[sel[0]]
        try:
            im = Image.open(r.path)
            im.thumbnail((260, 210))
            foto = ctk.CTkImage(light_image=im, dark_image=im, size=im.size)
            self._preview.configure(image=foto, text="")
            self._preview.image = foto
        except Exception:
            self._preview.configure(image=None,
                                    text="(sin vista previa: %s)"
                                    % os.path.splitext(r.path)[1])
            self._preview.image = None
        self._preview_meta.configure(text="%s\n%s  ·  %s\n%s" % (
            r.name, imgdupe.human(r.size),
            time.strftime("%Y-%m-%d %H:%M", time.localtime(r.mtime)),
            os.path.dirname(r.path)))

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
