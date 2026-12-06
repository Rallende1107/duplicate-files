"""
Envoltorio de imgdupe.py para la GUI: mismas primitivas del motor
(scan, hashes, candidatos, SSIM, grupos) pero con callbacks de progreso
y cancelacion, y las acciones (mover con undo / borrar / deshacer)
compatibles con los _undo_*.json del imgdupe de consola.
"""

import json
import os
import shutil
import time
from collections import defaultdict
from pathlib import Path

import imgdupe
from core import media


class Archivo:
    """Registro minimo para los modos no-imagen (compatible con las
    reglas de conservacion de imgdupe: pixels/name/mtime_ns/size/path)."""

    __slots__ = ("path", "size", "mtime_ns", "w", "h", "extra")

    def __init__(self, path, size, mtime_ns, extra=""):
        self.path = path
        self.size = size
        self.mtime_ns = mtime_ns
        self.w = 0
        self.h = 0
        self.extra = extra          # texto informativo (duracion, hash...)

    @property
    def name(self):
        return os.path.basename(self.path)

    @property
    def mtime(self):
        return self.mtime_ns / 1e9

    @property
    def pixels(self):
        return 0


class _Avance:
    """Informa a la GUI en que ETAPA va el analisis (estilo Duplicate
    Cleaner): nombre de la etapa, cuantas son, avance dentro de ella,
    archivo en curso y coincidencias encontradas hasta el momento.

    Llamarlo es barato (la GUI solo guarda el ultimo estado y lo pinta
    con un temporizador), asi que se puede invocar en cada vuelta."""

    def __init__(self, progress, pasos):
        self._p = progress
        self.pasos = list(pasos)
        self.i = 0

    def fase(self, i, detalle=""):
        """Entra a la etapa i. Sin total todavia = barra indeterminada."""
        self.i = i
        self(0, 0, detalle)

    def __call__(self, hecho, total, detalle="", dups=None):
        self._p(hecho, total, self.pasos[self.i], paso=self.i,
                pasos=self.pasos, detalle=detalle, dups=dups)


def _rutas_de(cfg):
    """[(ruta, recursive)] — soporta subcarpetas por fila (tabla DCP)."""
    if cfg.get("rutas"):
        return list(cfg["rutas"])
    return [(r, cfg.get("recursive", True)) for r in cfg["roots"]]


def listar_todo(rutas, exts, min_bytes, excluir_dirs, avance=None, cancel=None):
    """Lista archivos. rutas: [(root, recursive)]. exts=None = cualquiera.
    avance(encontrados, 0, carpeta) se llama por cada carpeta recorrida."""
    excl = [os.path.normcase(os.path.abspath(d)) + os.sep for d in excluir_dirs]
    vistos = set()
    out = []
    for root, recursive in rutas:
        root = os.path.abspath(root)
        walker = os.walk(root) if recursive else \
            [(root, [], os.listdir(root) if os.path.isdir(root) else [])]
        for d, _dirs, files in walker:
            if cancel is not None and cancel.is_set():
                return []
            if avance is not None:
                avance(len(out), 0, d)
            actual = os.path.normcase(os.path.abspath(d)) + os.sep
            if any(actual.startswith(e) for e in excl):
                continue
            for fn in files:
                if exts is not None and os.path.splitext(fn)[1].lower() not in exts:
                    continue
                p = os.path.join(d, fn)
                clave = os.path.normcase(os.path.abspath(p))
                if clave in vistos:
                    continue
                try:
                    st = os.stat(p)
                except OSError:
                    continue
                if st.st_size < min_bytes:
                    continue
                vistos.add(clave)
                out.append(Archivo(os.path.abspath(p), st.st_size, st.st_mtime_ns))
    return sorted(out, key=lambda a: a.path.lower())


def _stats_ext(archivos):
    """(dict ext -> [cantidad, bytes], bytes_totales) para el resumen
    grafico del final del analisis (torta por tipo de archivo)."""
    d = {}
    total = 0
    for a in archivos:
        ext = os.path.splitext(a.path)[1].lower().lstrip(".") or "(sin ext)"
        e = d.setdefault(ext, [0, 0])
        e[0] += 1
        e[1] += a.size
        total += a.size
    return d, total


def _agrupar_por_clave(archivos, claves, cfg, total_analizados):
    """claves: dict path->hash (None = ilegible). Devuelve dict resultado."""
    import re
    grupos_por_clave = defaultdict(list)
    bad = []
    for a in archivos:
        k = claves.get(a.path)
        if k is None:
            bad.append(a)
        else:
            grupos_por_clave[k].append(a)
    groups = [sorted(g, key=lambda r: r.path.lower())
              for g in grupos_por_clave.values() if len(g) > 1]
    groups.sort(key=lambda g: -sum(r.size for r in g))
    prefer_re = re.compile(cfg["prefer"], re.I) if cfg.get("prefer") else None
    keepers = [imgdupe.pick_keeper(g, cfg["keep"], prefer_re) for g in groups]
    ext_stats, total_bytes = _stats_ext(archivos)
    return dict(groups=groups, keepers=keepers, scores={}, bad=bad,
                total=total_analizados, ext_stats=ext_stats,
                total_bytes=total_bytes)


def buscar(cfg, log, progress, cancel):
    """Corre el pipeline completo. Devuelve un dict con groups/keepers/
    scores/stats, o None si se cancelo.

    cfg: roots, precision, rotations, recursive, min_bytes, excludes,
         keep, prefer (regex str o "")
    progress(hecho, total, etapa)
    """
    import re
    prof = imgdupe.PRECISION[cfg["precision"]]
    thr, smin = prof["hamming"], prof["ssim"]
    dlmax = prof.get("dlocal", 999) or 999
    dfmax = prof.get("dfino", 999) or 999
    dxmax = prof.get("dxfino", 999) or 999
    exact_only = cfg["precision"] == "exacto"
    prefer_re = re.compile(cfg["prefer"], re.I) if cfg.get("prefer") else None

    log("info", "Precision : %s  (hamming<=%d, ssim>=%.2f)%s"
        % (cfg["precision"], thr, smin,
           "  +rotaciones/espejos" if cfg["rotations"] else ""))
    log("info", "  " + prof["desc"])

    av = _Avance(progress, [
        "Buscando imagenes",
        "Analizando imagenes (huella visual)",
        "Comparando contenido exacto (SHA-256)",
        "Buscando pares candidatos",
        "Verificando pares (SSIM)",
        "Agrupando resultados",
    ])

    # ---------- 1) escanear (con subcarpetas por ruta) ----------
    recs = []
    vistos = set()
    for root, recursive in _rutas_de(cfg):
        if cancel.is_set():
            return None
        av.i = 0
        av(len(recs), 0, root)
        for r in imgdupe.scan([root], recursive, cfg["min_bytes"],
                              cfg["excludes"]):
            clave = os.path.normcase(r.path)
            if clave not in vistos:
                vistos.add(clave)
                recs.append(r)
        av(len(recs), 0, root)
    recs = aplicar_filtros(recs, cfg.get("filtros"))
    log("info", "Imagenes  : %d encontradas (tras filtros)" % len(recs))
    if len(recs) < 2:
        log("warning", "No hay suficientes imagenes para comparar.")
        ext_stats, total_bytes = _stats_ext(recs)
        return dict(groups=[], keepers=[], scores={}, bad=[], total=len(recs),
                    ext_stats=ext_stats, total_bytes=total_bytes)

    # ---------- 2) hashes perceptuales (con cache) ----------
    cache = imgdupe.Cache(Path.home() / ".imgdupe" / "cache.db")
    nvar = 8 if cfg["rotations"] else 1
    total = len(recs)
    bad = []
    desde_cache = 0
    sin_guardar = 0         # hashes que el cache no pudo guardar
    nuevos = 0
    av.fase(1)
    for i, r in enumerate(recs):
        if cancel.is_set():
            cache.commit()  # lo ya analizado no se pierde al cancelar
            return None
        av(i, total, r.path)
        try:
            c = cache.get(r.path, r.size, r.mtime_ns, nvar)
        except Exception:
            c = None        # cache ocupado (otra instancia analizando): seguir sin el
        if c:
            r.w, r.h, r.sha, r.dh, r.ph = c.w, c.h, c.sha, c.dh, c.ph
            desde_cache += 1
        else:
            try:
                im = imgdupe.open_image(r.path)
                r.w, r.h = im.size
                vs = imgdupe._pil_variants(im) if cfg["rotations"] else [im]
                r.dh = tuple(imgdupe.dhash(v) for v in vs)
                r.ph = tuple(imgdupe.phash(v) for v in vs)
            except Exception as e:
                r.err = "%s: %s" % (type(e).__name__, e)
                bad.append(r)
                continue
            try:
                # que el cache falle (SQLite bloqueado por otra instancia)
                # NUNCA debe descartar una imagen ya hasheada
                cache.put(r)
                nuevos += 1
                if nuevos % 500 == 0:
                    cache.commit()      # guardado parcial: sobrevive a un cierre
            except Exception:
                sin_guardar += 1
    av(total, total)
    cache.commit()
    if desde_cache:
        log("debug", "  %d de %d desde cache (solo se analiza lo nuevo)"
            % (desde_cache, total))
    if sin_guardar:
        log("warning", "Aviso: %d huellas no se pudieron guardar en el cache "
                       "(¿otra instancia analizando?). El resultado no cambia, "
                       "pero el proximo analisis las recalculara." % sin_guardar)
    recs = [r for r in recs if not r.err and r.dh]

    # ---------- 3) SHA-256 donde el tamano coincide (exactos) ----------
    by_size = defaultdict(list)
    for r in recs:
        by_size[r.size].append(r)
    pendientes = [r for lst in by_size.values() if len(lst) > 1
                  for r in lst if not r.sha]
    av.fase(2)
    for n, r in enumerate(pendientes):
        if cancel.is_set():
            cache.commit()
            return None
        av(n, len(pendientes), r.path)
        try:
            r.sha = imgdupe.sha256(r.path)
        except OSError:
            continue
        try:
            cache.put(r)
            if (n + 1) % 500 == 0:
                cache.commit()
        except Exception:
            pass
    av(len(pendientes), len(pendientes))
    cache.commit()

    # ---------- 4) candidatos + verificacion SSIM ----------
    av.fase(3, "%d imagenes" % len(recs))
    pairs = imgdupe.candidate_pairs(recs, thr, False, True)
    log("info", "Candidatos: %d pares -> verificando con SSIM" % len(pairs))

    dsu = imgdupe.DSU(len(recs))
    scores = {}
    # ordenados: los pares de una misma imagen quedan seguidos y su
    # miniatura se reutiliza del cache en vez de releerse del disco
    pares = sorted(pairs)
    del pairs
    av.fase(4)
    for n, (i, j) in enumerate(pares):
        if cancel.is_set():
            return None
        ri, rj = recs[i], recs[j]
        if n % 64 == 0:
            av(n, len(pares), ri.path, dups=len(scores))
        if ri.sha and ri.sha == rj.sha:
            dsu.union(i, j)
            scores[imgdupe.skey(ri, rj)] = (1.0, 0.0, 0, True)
            continue
        if exact_only:
            continue
        hd = min(imgdupe.hamming(x, rj.dh[0]) for x in ri.dh)
        hp = min(imgdupe.hamming(x, rj.ph[0]) for x in ri.ph)
        hbest = min(hd, hp)
        if hbest > thr:
            continue
        av(n, len(pares), ri.path, dups=len(scores))
        s, dc, dl, _o = imgdupe.pair_score(ri, rj, cfg["rotations"])
        if s >= smin and dc <= 18.0 and dl <= dlmax:
            if dfmax < 999 and imgdupe.delta_local_fina(ri, rj, _o) > dfmax:
                continue        # variante con cambio chico: no es duplicado
            if dxmax < 999 and imgdupe.delta_local_xfina(ri, rj, _o) > dxmax:
                continue        # variante con cambio MUY sutil (1024px)
            dsu.union(i, j)
            scores[imgdupe.skey(ri, rj)] = (s, dc, hbest, False)

    # ---------- 5) grupos + keeper ----------
    av(len(pares), len(pares), dups=len(scores))
    av.fase(5)
    buckets = defaultdict(list)
    for idx, r in enumerate(recs):
        buckets[dsu.find(idx)].append(r)
    groups = [sorted(g, key=lambda r: r.path.lower())
              for g in buckets.values() if len(g) > 1]
    groups.sort(key=lambda g: -sum(r.size for r in g))
    keepers = [imgdupe.pick_keeper(g, cfg["keep"], prefer_re) for g in groups]

    ext_stats, total_bytes = _stats_ext(recs)
    return dict(groups=groups, keepers=keepers, scores=scores, bad=bad,
                total=len(recs), ext_stats=ext_stats, total_bytes=total_bytes)


# ==================================================================
#  Mas opciones y Filtros de busqueda (los bloques de DCP)
# ==================================================================

import re as _re

# " - copia", " - copia (2)", "(3)", "_copia"... al final del nombre
_RE_COPIA = _re.compile(r"(\s*[-_]?\s*copia(\s*\(\d+\))?|\s*\(\d+\)|\s*[-_]\s*copy)$",
                        _re.I)


def _nombre_sin_copia(nombre):
    base = os.path.splitext(nombre)[0]
    previo = None
    while previo != base:
        previo = base
        base = _RE_COPIA.sub("", base).strip()
    return base.lower()


def aplicar_filtros(archivos, filtros):
    """Filtros de busqueda: extensiones, tamano minimo/maximo (bytes)."""
    if not filtros:
        return archivos
    exts = filtros.get("exts")            # set de ".ext" o None = todas
    mn = filtros.get("min_bytes", 0)
    mx = filtros.get("max_bytes")         # None = sin limite
    out = []
    for a in archivos:
        if exts and os.path.splitext(a.path)[1].lower() not in exts:
            continue
        if a.size < mn:
            continue
        if mx and a.size > mx:
            continue
        out.append(a)
    return out


def refinar(res, opciones, keep, prefer=""):
    """Mas opciones de busqueda: exige condiciones adicionales dentro de
    cada grupo (mismo nombre ignorando ' - copia', misma extension, misma
    fecha) y puede descartar grupos que viven en una sola carpeta."""
    if not opciones or not res or res.get("groups") is None:
        return res

    exigir = [o for o in ("mismo_nombre", "misma_ext", "misma_fecha")
              if opciones.get(o)]

    def clave(r):
        k = []
        if "mismo_nombre" in exigir:
            k.append(_nombre_sin_copia(r.name))
        if "misma_ext" in exigir:
            k.append(os.path.splitext(r.path)[1].lower())
        if "misma_fecha" in exigir:
            k.append(time.strftime("%Y-%m-%d", time.localtime(r.mtime)))
        return tuple(k)

    nuevos = []
    for g in res["groups"]:
        partes = [g]
        if exigir:
            sub = defaultdict(list)
            for r in g:
                sub[clave(r)].append(r)
            partes = [s for s in sub.values() if len(s) > 1]
        for s in partes:
            if opciones.get("ignorar_misma_carpeta") and \
                    len({os.path.dirname(r.path) for r in s}) == 1:
                continue
            nuevos.append(sorted(s, key=lambda r: r.path.lower()))
    nuevos.sort(key=lambda g: -sum(r.size for r in g))
    prefer_re = _re.compile(prefer, _re.I) if prefer else None
    res["groups"] = nuevos
    res["keepers"] = [imgdupe.pick_keeper(g, keep, prefer_re) for g in nuevos]
    return res


# ==================================================================
#  Modo REGULAR: cualquier archivo, contenido exacto o atributos
#  Metodos de analisis identicos a Duplicate Cleaner Pro.
# ==================================================================

METODOS_HASH = ("byte", "sha256", "md5", "sha1", "sha512", "blake2b", "crc32")


def _hash_archivo(path, metodo):
    import hashlib
    import zlib
    if metodo == "crc32":
        c = 0
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                c = zlib.crc32(chunk, c)
        return "%08x" % (c & 0xFFFFFFFF)
    h = hashlib.new("sha256" if metodo == "byte" else metodo)
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def buscar_regular(cfg, log, progress, cancel):
    atributos = cfg.get("metodo_regular") == "atributos"
    metodo = cfg.get("hash_metodo", "sha256")
    nombre_metodo = ("Byte-a-Byte (hash + verificacion)" if metodo == "byte"
                     else metodo.upper())
    pasos = ["Buscando archivos"]
    if not atributos:
        pasos.append("Calculando " + nombre_metodo)
        if metodo == "byte":
            pasos.append("Verificando byte a byte")
    pasos.append("Agrupando resultados")
    av = _Avance(progress, pasos)

    av.fase(0)
    archivos = listar_todo(_rutas_de(cfg), None, 1, cfg["excludes"], av, cancel)
    if cancel.is_set():
        return None
    archivos = aplicar_filtros(archivos, cfg.get("filtros"))
    log("info", "Archivos  : %d encontrados (tras filtros)" % len(archivos))
    if atributos:
        log("info", "Metodo    : rapido, solo atributos (nombre + tamano)")
        av.fase(1)
        claves = {a.path: (a.name.lower(), a.size) for a in archivos}
        return _agrupar_por_clave(archivos, claves, cfg, len(archivos))

    log("info", "Metodo    : contenido exacto, %s (con prefiltro por tamano)"
        % nombre_metodo)
    por_tam = defaultdict(list)
    for a in archivos:
        por_tam[a.size].append(a)
    candidatos = [a for lst in por_tam.values() if len(lst) > 1 for a in lst]
    log("info", "  %d comparten tamano con otro -> se analizan solo esos"
        % len(candidatos))
    claves = {}
    av.fase(1)
    for i, a in enumerate(candidatos):
        if cancel.is_set():
            return None
        av(i, len(candidatos), a.path)
        try:
            claves[a.path] = _hash_archivo(a.path, metodo)
        except OSError:
            claves[a.path] = None
    av(len(candidatos), len(candidatos))

    if metodo != "byte":
        av.fase(2)
    res = _agrupar_por_clave(candidatos, claves, cfg, len(archivos))

    if metodo == "byte" and res["groups"]:
        # verificacion real byte a byte dentro de cada grupo
        import filecmp
        verificados = []
        av.fase(2)
        for n, g in enumerate(res["groups"]):
            if cancel.is_set():
                return None
            av(n, len(res["groups"]), g[0].path, dups=len(verificados))
            ref = g[0]
            iguales = [ref] + [r for r in g[1:]
                               if filecmp.cmp(ref.path, r.path, shallow=False)]
            if len(iguales) > 1:
                verificados.append(iguales)
        res["groups"] = verificados
        res["keepers"] = [imgdupe.pick_keeper(g, cfg["keep"], None)
                          for g in verificados]
        log("info", "  verificacion byte a byte: %d grupo(s) confirmados"
            % len(verificados))
    return res


# ==================================================================
#  Modo AUDIO: compara el audio DECODIFICADO (ignora tags y contenedor)
# ==================================================================

def buscar_audio(cfg, log, progress, cancel):
    av = _Avance(progress, ["Buscando archivos de audio",
                            "Decodificando audio", "Agrupando resultados"])
    av.fase(0)
    archivos = listar_todo(_rutas_de(cfg), media.EXTS_AUDIO, 1,
                           cfg["excludes"], av, cancel)
    if cancel.is_set():
        return None
    archivos = aplicar_filtros(archivos, cfg.get("filtros"))
    segundos = cfg.get("audio_segundos")      # None = completo
    log("info", "Audio     : %d archivos  |  compara %s (ignora tags y caratulas)"
        % (len(archivos), "los primeros %d s" % segundos if segundos
           else "el archivo completo"))
    claves = {}
    av.fase(1)
    for i, a in enumerate(archivos):
        if cancel.is_set():
            return None
        av(i, len(archivos), a.path)
        claves[a.path] = media.md5_audio(a.path, segundos)
    av(len(archivos), len(archivos))
    av.fase(2)
    return _agrupar_por_clave(archivos, claves, cfg, len(archivos))


# ==================================================================
#  Modo VIDEO: hash de streams o miniaturas perceptuales
# ==================================================================

def buscar_video(cfg, log, progress, cancel):
    metodo = cfg.get("video_metodo", "va")    # "va" | "v" | "thumbs"
    av = _Avance(progress,
                 ["Buscando videos", "Extrayendo miniaturas",
                  "Comparando miniaturas", "Agrupando resultados"]
                 if metodo == "thumbs" else
                 ["Buscando videos", "Hasheando streams",
                  "Agrupando resultados"])
    av.fase(0)
    archivos = listar_todo(_rutas_de(cfg), media.EXTS_VIDEO, 1,
                           cfg["excludes"], av, cancel)
    if cancel.is_set():
        return None
    archivos = aplicar_filtros(archivos, cfg.get("filtros"))
    log("info", "Video     : %d archivos  |  metodo %s"
        % (len(archivos),
           {"va": "hash Video+Audio (mismo stream, otro contenedor)",
            "v": "hash solo Video (ignora la pista de audio)",
            "thumbs": "miniaturas perceptuales (recodificados)"}[metodo]))

    if metodo in ("va", "v"):
        claves = {}
        av.fase(1)
        for i, a in enumerate(archivos):
            if cancel.is_set():
                return None
            av(i, len(archivos), a.path)
            claves[a.path] = media.md5_streams(a.path, incluir_audio=(metodo == "va"))
        av(len(archivos), len(archivos))
        av.fase(2)
        return _agrupar_por_clave(archivos, claves, cfg, len(archivos))

    # miniaturas: pHash de 3 fotogramas + agrupacion por cercania
    import re
    datos = []
    bad = []
    av.fase(1)
    for i, a in enumerate(archivos):
        if cancel.is_set():
            return None
        av(i, len(archivos), a.path)
        dur = media.duracion(a.path)
        ph = media.miniaturas_phash(a.path, dur) if dur else None
        if ph is None:
            bad.append(a)
        else:
            a.extra = "%.0fs" % dur
            datos.append((a, dur, ph))
    dsu = imgdupe.DSU(len(datos))
    av.fase(2)
    for i in range(len(datos)):
        if cancel.is_set():
            return None
        av(i, len(datos), datos[i][0].path)
        for j in range(i + 1, len(datos)):
            ai, di, hi = datos[i]
            aj, dj, hj = datos[j]
            if abs(di - dj) > 2.0:
                continue
            dist = sum(imgdupe.hamming(x, y) for x, y in zip(hi, hj)) / len(hi)
            if dist <= 10:
                dsu.union(i, j)
    av.fase(3)
    buckets = defaultdict(list)
    for idx, (a, _d, _h) in enumerate(datos):
        buckets[dsu.find(idx)].append(a)
    groups = [sorted(g, key=lambda r: r.path.lower())
              for g in buckets.values() if len(g) > 1]
    groups.sort(key=lambda g: -sum(r.size for r in g))
    prefer_re = re.compile(cfg["prefer"], re.I) if cfg.get("prefer") else None
    keepers = [imgdupe.pick_keeper(g, cfg["keep"], prefer_re) for g in groups]
    ext_stats, total_bytes = _stats_ext(archivos)
    return dict(groups=groups, keepers=keepers, scores={}, bad=bad,
                total=len(archivos), ext_stats=ext_stats,
                total_bytes=total_bytes)


# ==================================================================
#  Acciones (formato de undo compatible con imgdupe --undo)
# ==================================================================

def mover(victims, destino, log, progress, cancel):
    """Mueve los duplicados a `destino` replicando unidad/ruta y deja un
    _undo_*.json. Devuelve (movidos, ruta_undo)."""
    dest = Path(destino).resolve()
    dest.mkdir(parents=True, exist_ok=True)
    registro = []
    for i, r in enumerate(victims, 1):
        if cancel.is_set():
            break
        drive, rest = os.path.splitdrive(r.path)
        sub = dest / drive.replace(":", "") / rest.lstrip("\\/")
        sub.parent.mkdir(parents=True, exist_ok=True)
        t, n = sub, 1
        while t.exists():
            t = sub.with_name("%s__%d%s" % (sub.stem, n, sub.suffix))
            n += 1
        try:
            shutil.move(r.path, str(t))
            registro.append({"from": r.path, "to": str(t)})
        except OSError as e:
            log("error", "  no se pudo mover %s: %s" % (r.path, e))
        progress(i, len(victims), "Moviendo duplicados")
    ruta_undo = None
    if registro:
        ruta_undo = dest / ("_undo_%s.json" % time.strftime("%Y%m%d_%H%M%S"))
        ruta_undo.write_text(json.dumps(registro, indent=2, ensure_ascii=False),
                             encoding="utf-8")
    return len(registro), (str(ruta_undo) if ruta_undo else None)


def borrar(victims, log, progress, cancel, papelera=True):
    """Borra los marcados. papelera=True los manda a la Papelera de
    reciclaje (reversible desde Windows); si send2trash no esta o
    papelera=False, borra definitivo."""
    enviar = None
    if papelera:
        try:
            from send2trash import send2trash as enviar
        except ImportError:
            log("warning", "send2trash no esta instalado: borrado DEFINITIVO. "
                           "(pip install send2trash para usar la Papelera)")
    n = 0
    for i, r in enumerate(victims, 1):
        if cancel.is_set():
            break
        try:
            if enviar:
                enviar(r.path)
            else:
                os.remove(r.path)
            n += 1
        except Exception as e:
            log("error", "  no se pudo borrar %s: %s" % (r.path, e))
        progress(i, len(victims), "Enviando a la Papelera" if enviar
                 else "Borrando duplicados")
    return n


def renombrar(victims, prefijo, sufijo, log, progress, cancel):
    """Renombra los marcados en su misma carpeta: prefijo+nombre+sufijo.
    Deja un _undo_*.json (mismo formato que mover). Devuelve (n, undo)."""
    registro = []
    for i, r in enumerate(victims, 1):
        if cancel.is_set():
            break
        carpeta, nombre = os.path.split(r.path)
        base, ext = os.path.splitext(nombre)
        nuevo = os.path.join(carpeta, prefijo + base + sufijo + ext)
        k = 2
        while os.path.exists(nuevo):
            nuevo = os.path.join(carpeta, "%s%s%s (%d)%s"
                                 % (prefijo, base, sufijo, k, ext))
            k += 1
        try:
            os.rename(r.path, nuevo)
            registro.append({"from": r.path, "to": nuevo})
        except OSError as e:
            log("error", "  no se pudo renombrar %s: %s" % (r.path, e))
        progress(i, len(victims), "Renombrando")
    ruta_undo = None
    if registro:
        carpeta = os.path.dirname(registro[0]["to"])
        ruta_undo = os.path.join(carpeta, "_undo_%s.json"
                                 % time.strftime("%Y%m%d_%H%M%S"))
        Path(ruta_undo).write_text(json.dumps(registro, indent=2,
                                              ensure_ascii=False),
                                   encoding="utf-8")
    return len(registro), ruta_undo


def copiar(victims, destino, log, progress, cancel):
    """COPIA los marcados (los originales quedan intactos), replicando
    unidad/ruta como en mover."""
    dest = Path(destino).resolve()
    dest.mkdir(parents=True, exist_ok=True)
    n = 0
    for i, r in enumerate(victims, 1):
        if cancel.is_set():
            break
        drive, rest = os.path.splitdrive(r.path)
        sub = dest / drive.replace(":", "") / rest.lstrip("\\/")
        sub.parent.mkdir(parents=True, exist_ok=True)
        t, k = sub, 1
        while t.exists():
            t = sub.with_name("%s__%d%s" % (sub.stem, k, sub.suffix))
            k += 1
        try:
            shutil.copy2(r.path, str(t))
            n += 1
        except OSError as e:
            log("error", "  no se pudo copiar %s: %s" % (r.path, e))
        progress(i, len(victims), "Copiando marcados")
    return n


def carpetas_vacias(raiz):
    """Lista las carpetas vacias bajo raiz (incluye cadenas de vacias)."""
    vacias = []
    for d, dirs, files in os.walk(raiz, topdown=False):
        if files:
            continue
        hijos = [os.path.join(d, x) for x in dirs]
        if all(h in vacias for h in hijos):
            vacias.append(d)
    vacias = [v for v in vacias
              if os.path.normcase(v) != os.path.normcase(os.path.abspath(raiz))]
    return sorted(vacias)


def eliminar_carpetas(vacias, log):
    n = 0
    for d in sorted(vacias, key=len, reverse=True):   # las mas profundas primero
        try:
            os.rmdir(d)
            n += 1
        except OSError as e:
            log("error", "  no se pudo eliminar %s: %s" % (d, e))
    return n


def buscar_nombres(carpeta_busco, carpeta_donde, con_extension=False):
    """'Search and match files from a folder' de DCP: para cada archivo de
    carpeta_busco, DONDE esta (por nombre) dentro de carpeta_donde.
    Devuelve [(ruta_buscada, [rutas_encontradas])]."""
    indice = defaultdict(list)
    for d, _dirs, files in os.walk(carpeta_donde):
        for f in files:
            k = f.lower() if con_extension else os.path.splitext(f)[0].lower()
            indice[k].append(os.path.join(d, f))
    out = []
    for d, _dirs, files in os.walk(carpeta_busco):
        for f in sorted(files):
            k = f.lower() if con_extension else os.path.splitext(f)[0].lower()
            out.append((os.path.join(d, f), indice.get(k, [])))
    return out


def exportar_csv(destino, groups, marcas):
    """CSV con todos los grupos y el estado de marcado."""
    import csv
    with open(destino, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["grupo", "marcado", "ruta", "bytes", "modificado", "detalle"])
        for gi, g in enumerate(groups, 1):
            for r in g:
                w.writerow([gi, "SI" if r.path in marcas else "no", r.path,
                            r.size,
                            time.strftime("%Y-%m-%d %H:%M",
                                          time.localtime(r.mtime)),
                            getattr(r, "extra", "")])


def deshacer(logfile, log, progress, cancel):
    entradas = json.loads(Path(logfile).read_text(encoding="utf-8"))
    n = 0
    for i, e in enumerate(entradas, 1):
        if cancel.is_set():
            break
        try:
            os.makedirs(os.path.dirname(e["from"]), exist_ok=True)
            shutil.move(e["to"], e["from"])
            n += 1
        except OSError as ex:
            log("error", "  fallo %s: %s" % (e["to"], ex))
        progress(i, len(entradas), "Restaurando")
    return n, len(entradas)
