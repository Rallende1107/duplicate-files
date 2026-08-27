"""
Duplicate Files - GUI estilo Duplicate Cleaner Pro sobre el motor imgdupe:
duplicados de imagen VISUALES (recodificados, recomprimidos, reescalados),
no solo byte a byte.

Flujo (como Duplicate Cleaner Pro):
    1. Criterios: carpetas a escanear + precision + regla de conservacion.
    2. Escanear (progreso en vivo, cancelable; cache: lo ya visto no se
       vuelve a analizar).
    3. Resultados por GRUPOS: en cada grupo se marca que se CONSERVA y que
       es duplicado; clic en un archivo lo muestra en la vista previa y
       "Conservar este" cambia la eleccion.
    4. Acciones sobre los duplicados: mover (reversible, deja _undo_*.json),
       borrar (irreversible, con confirmacion), deshacer, informe HTML.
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
from core import engine
from gui.theme import (
    BG_BASE, BG_SURFACE, BG_MANTLE, BG_OVERLAY, BG_INPUT,
    ACCENT, ACCENT_HOV, SUCCESS, WARNING, ERROR, TEXT, SUBTEXT,
    FONT_BODY, FONT_SMALL, FONT_MONO, FONT_TITLE,
)

APP_TITLE = "Duplicate Files"
APP_VERSION = "1.0.0"

_KEEP_OPCIONES = {
    "El mejor (mas pixeles y peso)": "mejor",
    "El mas pesado": "mayor",
    "El mas liviano": "menor",
    "El mas antiguo": "antiguo",
    "El mas reciente": "reciente",
    "Nombre mas largo": "nombre-largo",
    "Nombre mas corto": "nombre-corto",
}

_PRECISION_OPCIONES = {
    "Exacto (byte a byte)": "exacto",
    "Estricto (recodificados)": "estricto",
    "Normal (+ reescalados)": "normal",
    "Amplio (+ ediciones)": "amplio",
}


class App(ctk.CTk):
    def __init__(self):
        super().__init__(fg_color=BG_MANTLE)
        ctk.set_appearance_mode("dark")
        self.title(APP_TITLE)
        self.minsize(1100, 720)
        self._center(1240, 840)

        self._busy = False
        self._cancel = threading.Event()
        self._resultado = None          # dict de engine.buscar
        self._iid_info = {}             # iid del tree -> (gi, rec) | (gi, None) para cabeceras
        self._lockable = []

        self._build()

    def _center(self, w, h):
        self.update_idletasks()
        x = (self.winfo_screenwidth() - w) // 2
        y = (self.winfo_screenheight() - h) // 2
        self.geometry(f"{w}x{h}+{x}+{y}")

    # ==================================================================
    #  UI
    # ==================================================================
    def _build(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        # ── Barra de titulo ───────────────────────────────────────────
        barra = ctk.CTkFrame(self, fg_color=BG_SURFACE, height=44, corner_radius=0)
        barra.grid(row=0, column=0, sticky="ew")
        barra.columnconfigure(0, weight=1)
        ctk.CTkLabel(barra, text=f"  {APP_TITLE}",
                     font=("Segoe UI Semibold", 14), text_color=ACCENT,
                     anchor="w").grid(row=0, column=0, sticky="w", padx=8, pady=9)
        ctk.CTkLabel(barra, text=f"duplicados visuales de imagen  ·  v{APP_VERSION}  ",
                     font=FONT_SMALL, text_color=SUBTEXT).grid(row=0, column=1, padx=8)

        # ── Criterios ─────────────────────────────────────────────────
        criterios = ctk.CTkFrame(self, fg_color=BG_BASE, corner_radius=0)
        criterios.grid(row=1, column=0, sticky="ew")
        criterios.columnconfigure(0, weight=1)

        marco = ctk.CTkFrame(criterios, fg_color=BG_SURFACE, corner_radius=8)
        marco.grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 6))
        marco.columnconfigure(0, weight=1)

        # carpetas a escanear (multi-raiz, como Duplicate Cleaner)
        fila_c = ctk.CTkFrame(marco, fg_color="transparent")
        fila_c.grid(row=0, column=0, sticky="ew", padx=12, pady=(8, 4))
        fila_c.columnconfigure(0, weight=1)
        self._roots = tk.Listbox(
            fila_c, height=3, bg=BG_INPUT, fg=TEXT, relief="flat", bd=0,
            font=("Segoe UI", 10), selectbackground=ACCENT,
            selectforeground=BG_BASE, highlightthickness=0)
        self._roots.grid(row=0, column=0, rowspan=2, sticky="ew", padx=(0, 8))
        b1 = ctk.CTkButton(fila_c, text="Agregar carpeta…", font=FONT_SMALL, width=140,
                           fg_color=ACCENT, text_color=BG_BASE, hover_color=ACCENT_HOV,
                           command=self._agregar_carpeta)
        b1.grid(row=0, column=1, sticky="ew", pady=(0, 3))
        b2 = ctk.CTkButton(fila_c, text="Quitar seleccionada", font=FONT_SMALL, width=140,
                           fg_color=BG_OVERLAY, text_color=TEXT, hover_color=BG_INPUT,
                           command=self._quitar_carpeta)
        b2.grid(row=1, column=1, sticky="ew")
        self._lockable += [b1, b2]

        # precision / conservar / opciones
        fila_o = ctk.CTkFrame(marco, fg_color="transparent")
        fila_o.grid(row=1, column=0, sticky="ew", padx=12, pady=(2, 8))

        ctk.CTkLabel(fila_o, text="Precision:", font=FONT_SMALL,
                     text_color=TEXT).pack(side="left", padx=(0, 4))
        self._precision_var = tk.StringVar(value="Normal (+ reescalados)")
        m1 = ctk.CTkOptionMenu(fila_o, values=list(_PRECISION_OPCIONES),
                               variable=self._precision_var, font=FONT_SMALL, width=185,
                               fg_color=BG_INPUT, button_color=BG_OVERLAY,
                               button_hover_color=ACCENT, dropdown_fg_color=BG_INPUT,
                               text_color=TEXT)
        m1.pack(side="left", padx=(0, 14))

        ctk.CTkLabel(fila_o, text="Conservar:", font=FONT_SMALL,
                     text_color=TEXT).pack(side="left", padx=(0, 4))
        self._keep_var = tk.StringVar(value="El mejor (mas pixeles y peso)")
        m2 = ctk.CTkOptionMenu(fila_o, values=list(_KEEP_OPCIONES),
                               variable=self._keep_var, font=FONT_SMALL, width=205,
                               fg_color=BG_INPUT, button_color=BG_OVERLAY,
                               button_hover_color=ACCENT, dropdown_fg_color=BG_INPUT,
                               text_color=TEXT)
        m2.pack(side="left", padx=(0, 14))

        self._rot_var = tk.BooleanVar(value=False)
        c1 = ctk.CTkCheckBox(fila_o, text="Rotadas/espejadas", variable=self._rot_var,
                             font=FONT_SMALL, text_color=TEXT, fg_color=ACCENT,
                             hover_color=ACCENT, checkmark_color=BG_BASE)
        c1.pack(side="left", padx=(0, 12))
        self._rec_var = tk.BooleanVar(value=True)
        c2 = ctk.CTkCheckBox(fila_o, text="Subcarpetas", variable=self._rec_var,
                             font=FONT_SMALL, text_color=TEXT, fg_color=ACCENT,
                             hover_color=ACCENT, checkmark_color=BG_BASE)
        c2.pack(side="left", padx=(0, 14))

        self._btn_escanear = ctk.CTkButton(
            fila_o, text="Escanear", font=FONT_BODY, width=120,
            fg_color=SUCCESS, text_color=BG_BASE, hover_color="#8CCE87",
            command=self._escanear)
        self._btn_escanear.pack(side="left", padx=(6, 4))
        self._btn_cancelar = ctk.CTkButton(
            fila_o, text="Cancelar", font=FONT_SMALL, width=90,
            fg_color=BG_OVERLAY, text_color=ERROR, hover_color="#3A2040",
            command=self._cancelar, state="disabled")
        self._btn_cancelar.pack(side="left")
        self._lockable += [m1, m2, c1, c2]

        # ── Resultados: arbol + vista previa ──────────────────────────
        centro = ctk.CTkFrame(self, fg_color=BG_BASE, corner_radius=0)
        centro.grid(row=2, column=0, sticky="nsew")
        centro.columnconfigure(0, weight=1)
        centro.rowconfigure(0, weight=1)

        self._armar_estilo_tree()
        cont = ctk.CTkFrame(centro, fg_color=BG_SURFACE, corner_radius=8)
        cont.grid(row=0, column=0, sticky="nsew", padx=(12, 6), pady=(4, 6))
        cont.columnconfigure(0, weight=1)
        cont.rowconfigure(0, weight=1)

        cols = ("carpeta", "dim", "peso", "fecha", "simil", "estado")
        self._tree = ttk.Treeview(cont, columns=cols, show="tree headings",
                                  selectmode="browse", style="Dup.Treeview")
        for cid, texto, ancho, alin in (
                ("#0", "Archivo", 330, "w"), ("carpeta", "Carpeta", 250, "w"),
                ("dim", "Dimensiones", 100, "center"), ("peso", "Peso", 80, "e"),
                ("fecha", "Fecha", 90, "center"), ("simil", "Similitud", 120, "center"),
                ("estado", "Estado", 100, "center")):
            self._tree.heading(cid, text=texto)
            self._tree.column(cid, width=ancho, anchor=alin, stretch=(cid in ("#0", "carpeta")))
        vs = ttk.Scrollbar(cont, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=vs.set)
        self._tree.grid(row=0, column=0, sticky="nsew", padx=(2, 0), pady=2)
        vs.grid(row=0, column=1, sticky="ns")
        self._tree.tag_configure("grupo", foreground=ACCENT)
        self._tree.tag_configure("keeper", foreground=SUCCESS)
        self._tree.tag_configure("dup", foreground=WARNING)
        self._tree.bind("<<TreeviewSelect>>", self._al_seleccionar)
        self._tree.bind("<Double-Button-1>", self._abrir_seleccion)

        # vista previa
        panel = ctk.CTkFrame(centro, fg_color=BG_SURFACE, corner_radius=8, width=300)
        panel.grid(row=0, column=1, sticky="nsew", padx=(0, 12), pady=(4, 6))
        panel.grid_propagate(False)
        ctk.CTkLabel(panel, text="Vista previa", font=FONT_SMALL,
                     text_color=SUBTEXT).pack(anchor="w", padx=12, pady=(8, 2))
        self._preview = ctk.CTkLabel(panel, text="(clic en un archivo)",
                                     font=FONT_SMALL, text_color=SUBTEXT)
        self._preview.pack(padx=10, pady=4)
        self._preview_meta = ctk.CTkLabel(panel, text="", font=("Consolas", 10),
                                          text_color=SUBTEXT, justify="left",
                                          anchor="w", wraplength=270)
        self._preview_meta.pack(fill="x", padx=12, pady=(2, 6))
        self._btn_keep = ctk.CTkButton(
            panel, text="⭐ Conservar este", font=FONT_SMALL,
            fg_color=BG_OVERLAY, text_color=SUCCESS, hover_color=BG_INPUT,
            command=self._conservar_este, state="disabled")
        self._btn_keep.pack(fill="x", padx=12, pady=(0, 4))
        ctk.CTkLabel(panel, text="Doble clic abre la imagen", font=("Segoe UI", 10),
                     text_color=SUBTEXT).pack(padx=12, pady=(0, 8))

        # ── Barra de acciones + progreso ──────────────────────────────
        pie = ctk.CTkFrame(self, fg_color=BG_BASE, corner_radius=0)
        pie.grid(row=3, column=0, sticky="ew")
        pie.columnconfigure(0, weight=1)

        self._barra = ctk.CTkProgressBar(pie, height=8, corner_radius=4,
                                         progress_color=ACCENT, fg_color=BG_OVERLAY)
        self._barra.set(0)
        self._barra.grid(row=0, column=0, columnspan=2, sticky="ew", padx=12, pady=(2, 2))

        fila_acc = ctk.CTkFrame(pie, fg_color="transparent")
        fila_acc.grid(row=1, column=0, columnspan=2, sticky="ew", padx=12, pady=(2, 8))
        fila_acc.columnconfigure(0, weight=1)
        self._estado = ctk.CTkLabel(fila_acc, text="Agrega carpetas y pulsa Escanear",
                                    font=FONT_SMALL, text_color=SUBTEXT, anchor="w")
        self._estado.grid(row=0, column=0, sticky="ew")

        self._btn_html = ctk.CTkButton(fila_acc, text="Informe HTML…", font=FONT_SMALL,
                                       width=120, fg_color=BG_OVERLAY, text_color=TEXT,
                                       hover_color=BG_INPUT, command=self._informe_html,
                                       state="disabled")
        self._btn_html.grid(row=0, column=1, padx=3)
        self._btn_undo = ctk.CTkButton(fila_acc, text="Deshacer…", font=FONT_SMALL,
                                       width=100, fg_color=BG_OVERLAY, text_color=TEXT,
                                       hover_color=BG_INPUT, command=self._deshacer)
        self._btn_undo.grid(row=0, column=2, padx=3)
        self._btn_mover = ctk.CTkButton(fila_acc, text="Mover duplicados…", font=FONT_BODY,
                                        width=160, fg_color=ACCENT, text_color=BG_BASE,
                                        hover_color=ACCENT_HOV, command=self._mover,
                                        state="disabled")
        self._btn_mover.grid(row=0, column=3, padx=3)
        self._btn_borrar = ctk.CTkButton(fila_acc, text="Borrar duplicados…", font=FONT_SMALL,
                                         width=150, fg_color=BG_OVERLAY, text_color=ERROR,
                                         hover_color="#3A2040", command=self._borrar,
                                         state="disabled")
        self._btn_borrar.grid(row=0, column=4, padx=3)
        self._lockable += [self._btn_html, self._btn_undo, self._btn_mover, self._btn_borrar]

    def _armar_estilo_tree(self):
        st = ttk.Style(self)
        st.theme_use("clam")
        st.configure("Dup.Treeview", background=BG_SURFACE, fieldbackground=BG_SURFACE,
                     foreground=TEXT, rowheight=24, borderwidth=0, font=("Segoe UI", 10))
        st.configure("Dup.Treeview.Heading", background=BG_OVERLAY, foreground=TEXT,
                     borderwidth=0, font=("Segoe UI", 10, "bold"))
        st.map("Dup.Treeview", background=[("selected", BG_OVERLAY)],
               foreground=[("selected", TEXT)])
        st.map("Dup.Treeview.Heading", background=[("active", BG_OVERLAY)])

    # ==================================================================
    #  Criterios
    # ==================================================================
    def _agregar_carpeta(self):
        c = filedialog.askdirectory(title="Carpeta a escanear")
        if c:
            c = os.path.normpath(c)
            if c not in self._roots.get(0, "end"):
                self._roots.insert("end", c)

    def _quitar_carpeta(self):
        for i in reversed(self._roots.curselection()):
            self._roots.delete(i)

    # ==================================================================
    #  Log / progreso / busy (thread-safe)
    # ==================================================================
    def _log(self, nivel, msg):
        colores = {"info": SUBTEXT, "success": SUCCESS, "warning": WARNING,
                   "error": ERROR, "debug": SUBTEXT}
        self.after(0, lambda: self._estado.configure(
            text=msg.strip(), text_color=colores.get(nivel, SUBTEXT)))

    def _progreso(self, hecho, total, etapa):
        def _set():
            if total:
                self._barra.set(hecho / total)
            self._estado.configure(text="%s…  %d / %d" % (etapa, hecho, total),
                                   text_color=SUBTEXT)
        self.after(0, _set)

    def _set_busy(self, busy):
        self._busy = busy
        estado = "disabled" if busy else "normal"
        for w in self._lockable:
            try:
                w.configure(state=estado)
            except Exception:
                pass
        self._btn_escanear.configure(state=estado)
        self._btn_cancelar.configure(state="normal" if busy else "disabled")
        if not busy:
            self._habilitar_acciones()

    def _habilitar_acciones(self):
        hay = bool(self._resultado and self._resultado["groups"])
        for b in (self._btn_html, self._btn_mover, self._btn_borrar):
            b.configure(state="normal" if hay else "disabled")

    def _cancelar(self):
        self._cancel.set()
        self._log("warning", "Cancelando…")

    # ==================================================================
    #  Escanear
    # ==================================================================
    def _escanear(self):
        roots = list(self._roots.get(0, "end"))
        if not roots:
            messagebox.showinfo(APP_TITLE, "Agrega al menos una carpeta a escanear.")
            return
        cfg = {
            "roots": roots,
            "precision": _PRECISION_OPCIONES[self._precision_var.get()],
            "rotations": self._rot_var.get(),
            "recursive": self._rec_var.get(),
            "min_bytes": 2048,
            "excludes": [],
            "keep": _KEEP_OPCIONES[self._keep_var.get()],
            "prefer": "",
        }
        self._cancel.clear()
        self._set_busy(True)
        self._barra.set(0)
        self._tree.delete(*self._tree.get_children())
        self._resultado = None
        self._iid_info = {}

        def trabajo():
            try:
                res = engine.buscar(cfg, self._log, self._progreso, self._cancel)
            except Exception as e:
                self._log("error", "Error inesperado: %s" % e)
                res = None
            def fin():
                self._resultado = res
                self._set_busy(False)
                self._barra.set(1 if res else 0)
                if res is None:
                    self._estado.configure(text="Cancelado.", text_color=WARNING)
                else:
                    self._pintar_resultados()
            self.after(0, fin)

        threading.Thread(target=trabajo, daemon=True).start()

    # ==================================================================
    #  Resultados
    # ==================================================================
    def _pintar_resultados(self):
        res = self._resultado
        self._tree.delete(*self._tree.get_children())
        self._iid_info = {}
        if not res["groups"]:
            self._estado.configure(
                text="Sin duplicados con esta precision. Prueba 'Amplio' o "
                     "activa Rotadas/espejadas.", text_color=SUCCESS)
            self._habilitar_acciones()
            return
        for gi, (g, keep) in enumerate(zip(res["groups"], res["keepers"])):
            self._pintar_grupo(gi, abrir=(gi < 8))
        ndup = sum(len(g) - 1 for g in res["groups"])
        waste = sum(sum(r.size for r in g if r is not k)
                    for g, k in zip(res["groups"], res["keepers"]))
        self._estado.configure(
            text="%d imagenes  ·  %d grupos  ·  %d duplicados  ·  %s recuperables"
            % (res["total"], len(res["groups"]), ndup, imgdupe.human(waste)),
            text_color=SUCCESS)
        self._habilitar_acciones()

    def _pintar_grupo(self, gi, abrir=False):
        res = self._resultado
        g, keep = res["groups"][gi], res["keepers"][gi]
        gid = "g%d" % gi
        recuperable = sum(r.size for r in g if r is not keep)
        if self._tree.exists(gid):
            for hijo in self._tree.get_children(gid):
                self._iid_info.pop(hijo, None)
                self._tree.delete(hijo)
            self._tree.item(gid, text="  Grupo %d  ·  %d archivos  ·  recuperable %s"
                            % (gi + 1, len(g), imgdupe.human(recuperable)))
        else:
            self._tree.insert("", "end", iid=gid, open=abrir, tags=("grupo",),
                              text="  Grupo %d  ·  %d archivos  ·  recuperable %s"
                              % (gi + 1, len(g), imgdupe.human(recuperable)))
            self._iid_info[gid] = (gi, None)
        for r in g:
            es_keep = r is keep
            s = res["scores"].get(imgdupe.skey(keep, r))
            if es_keep:
                simil = "—"
            elif s and s[3]:
                simil = "identico"
            elif s:
                simil = "SSIM %.3f" % s[0]
            else:
                simil = ""
            iid = self._tree.insert(
                gid, "end", tags=("keeper" if es_keep else "dup",),
                text=("⭐ " if es_keep else "    ") + r.name,
                values=(os.path.dirname(r.path), "%dx%d" % (r.w, r.h),
                        imgdupe.human(r.size),
                        time.strftime("%Y-%m-%d", time.localtime(r.mtime)),
                        simil, "CONSERVAR" if es_keep else "duplicado"))
            self._iid_info[iid] = (gi, r)

    def _seleccion(self):
        sel = self._tree.selection()
        if not sel or sel[0] not in self._iid_info:
            return None, None
        return self._iid_info[sel[0]]

    def _al_seleccionar(self, _ev=None):
        gi, r = self._seleccion()
        if r is None:
            self._btn_keep.configure(state="disabled")
            return
        self._btn_keep.configure(state="normal" if not self._busy else "disabled")
        try:
            im = Image.open(r.path)
            im.thumbnail((270, 220))
            foto = ctk.CTkImage(light_image=im, dark_image=im, size=im.size)
            self._preview.configure(image=foto, text="")
            self._preview.image = foto
        except Exception:
            self._preview.configure(image=None, text="(no se pudo abrir)")
        keep = self._resultado["keepers"][gi]
        s = self._resultado["scores"].get(imgdupe.skey(keep, r))
        detalle = "%s\n%dx%d  ·  %s\n%s" % (
            r.name, r.w, r.h, imgdupe.human(r.size), os.path.dirname(r.path))
        if r is not keep and s:
            detalle += "\n" + ("identico byte a byte" if s[3]
                               else "SSIM %.4f  ·  hamming %d" % (s[0], s[2]))
        self._preview_meta.configure(text=detalle)

    def _abrir_seleccion(self, _ev=None):
        _gi, r = self._seleccion()
        if r is not None and os.path.exists(r.path):
            os.startfile(r.path)

    def _conservar_este(self):
        gi, r = self._seleccion()
        if r is None:
            return
        self._resultado["keepers"][gi] = r
        self._pintar_grupo(gi)
        self._tree.item("g%d" % gi, open=True)
        ndup = sum(len(g) - 1 for g in self._resultado["groups"])
        waste = sum(sum(x.size for x in g if x is not k)
                    for g, k in zip(self._resultado["groups"], self._resultado["keepers"]))
        self._estado.configure(
            text="%d grupos  ·  %d duplicados  ·  %s recuperables"
            % (len(self._resultado["groups"]), ndup, imgdupe.human(waste)),
            text_color=SUBTEXT)

    def _victimas(self):
        res = self._resultado
        return [r for g, k in zip(res["groups"], res["keepers"])
                for r in g if r is not k]

    # ==================================================================
    #  Acciones
    # ==================================================================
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

    def _mover(self):
        victims = self._victimas()
        if not victims:
            return
        waste = sum(r.size for r in victims)
        destino = filedialog.askdirectory(title="Carpeta donde mover los duplicados")
        if not destino:
            return
        if not messagebox.askyesno(
                "Mover duplicados",
                "Mover %d archivo(s) (%s) a:\n%s\n\nEs reversible: queda un "
                "_undo_*.json para Deshacer." % (len(victims), imgdupe.human(waste), destino)):
            return

        def fin(out):
            if out:
                n, undo = out
                self._log("success", "Movidos %d archivos. Undo: %s" % (n, undo or "-"))
                self._quitar_victimas_de_vista()

        self._correr_accion(
            lambda: engine.mover(victims, destino, self._log, self._progreso, self._cancel),
            fin)

    def _borrar(self):
        victims = self._victimas()
        if not victims:
            return
        waste = sum(r.size for r in victims)
        if not messagebox.askyesno(
                "Borrar duplicados",
                "BORRAR %d archivo(s) (%s)?\n\nEsto es IRREVERSIBLE. Si tienes "
                "dudas usa 'Mover duplicados', que deja deshacer."
                % (len(victims), imgdupe.human(waste)),
                icon="warning", default="no"):
            return

        def fin(out):
            if out is not None:
                self._log("success", "Borrados %d archivos (%s)"
                          % (out, imgdupe.human(waste)))
                self._quitar_victimas_de_vista()

        self._correr_accion(
            lambda: engine.borrar(victims, self._log, self._progreso, self._cancel),
            fin)

    def _quitar_victimas_de_vista(self):
        self._tree.delete(*self._tree.get_children())
        self._iid_info = {}
        self._resultado = None
        self._habilitar_acciones()
        self._barra.set(0)

    def _deshacer(self):
        archivo = filedialog.askopenfilename(
            title="Elegir el _undo_*.json del movimiento a revertir",
            filetypes=[("Registro de undo", "_undo_*.json"), ("JSON", "*.json")])
        if not archivo:
            return

        def fin(out):
            if out:
                n, total = out
                self._log("success", "Restaurados %d de %d archivos" % (n, total))

        self._correr_accion(
            lambda: engine.deshacer(archivo, self._log, self._progreso, self._cancel),
            fin)

    def _informe_html(self):
        res = self._resultado
        destino = filedialog.asksaveasfilename(
            title="Guardar informe HTML", defaultextension=".html",
            initialfile="duplicados.html", filetypes=[("HTML", "*.html")])
        if not destino:
            return
        ndup = sum(len(g) - 1 for g in res["groups"])
        waste = sum(sum(r.size for r in g if r is not k)
                    for g, k in zip(res["groups"], res["keepers"]))
        stats = [("imagenes", res["total"]), ("grupos", len(res["groups"])),
                 ("duplicados", ndup), ("recuperable", imgdupe.human(waste))]
        imgdupe.write_html(destino, res["groups"], res["keepers"], res["scores"],
                           stats, list(self._roots.get(0, "end")))
        self._log("success", "Informe: " + destino)
        webbrowser.open("file:///" + destino.replace("\\", "/"))
