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
    exact_only = cfg["precision"] == "exacto"
    prefer_re = re.compile(cfg["prefer"], re.I) if cfg.get("prefer") else None

    log("info", "Precision : %s  (hamming<=%d, ssim>=%.2f)%s"
        % (cfg["precision"], thr, smin,
           "  +rotaciones/espejos" if cfg["rotations"] else ""))
    log("info", "  " + prof["desc"])

    # ---------- 1) escanear ----------
    recs = imgdupe.scan(cfg["roots"], cfg["recursive"], cfg["min_bytes"],
                        cfg["excludes"])
    log("info", "Imagenes  : %d encontradas" % len(recs))
    if len(recs) < 2:
        log("warning", "No hay suficientes imagenes para comparar.")
        return dict(groups=[], keepers=[], scores={}, bad=[], total=len(recs))

    # ---------- 2) hashes perceptuales (con cache) ----------
    cache = imgdupe.Cache(Path.home() / ".imgdupe" / "cache.db")
    nvar = 8 if cfg["rotations"] else 1
    total = len(recs)
    bad = []
    desde_cache = 0
    for i, r in enumerate(recs):
        if cancel.is_set():
            return None
        c = cache.get(r.path, r.size, r.mtime_ns, nvar)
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
                cache.put(r)
            except Exception as e:
                r.err = "%s: %s" % (type(e).__name__, e)
                bad.append(r)
        if i % 20 == 0 or i == total - 1:
            progress(i + 1, total, "Analizando imagenes")
    cache.commit()
    if desde_cache:
        log("debug", "  %d de %d desde cache (solo se analiza lo nuevo)"
            % (desde_cache, total))
    recs = [r for r in recs if not r.err and r.dh]

    # ---------- 3) SHA-256 donde el tamano coincide (exactos) ----------
    by_size = defaultdict(list)
    for r in recs:
        by_size[r.size].append(r)
    for lst in by_size.values():
        if len(lst) > 1:
            for r in lst:
                if cancel.is_set():
                    return None
                if not r.sha:
                    try:
                        r.sha = imgdupe.sha256(r.path)
                        cache.put(r)
                    except OSError:
                        pass
    cache.commit()

    # ---------- 4) candidatos + verificacion SSIM ----------
    pairs = imgdupe.candidate_pairs(recs, thr, False, True)
    log("info", "Candidatos: %d pares -> verificando con SSIM" % len(pairs))

    dsu = imgdupe.DSU(len(recs))
    scores = {}
    pares = list(pairs)
    for n, (i, j) in enumerate(pares):
        if cancel.is_set():
            return None
        ri, rj = recs[i], recs[j]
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
        s, dc, _o = imgdupe.pair_score(ri, rj, cfg["rotations"])
        if n % 10 == 0 or n == len(pares) - 1:
            progress(n + 1, len(pares), "Verificando pares (SSIM)")
        if s >= smin and dc <= 18.0:
            dsu.union(i, j)
            scores[imgdupe.skey(ri, rj)] = (s, dc, hbest, False)

    # ---------- 5) grupos + keeper ----------
    buckets = defaultdict(list)
    for idx, r in enumerate(recs):
        buckets[dsu.find(idx)].append(r)
    groups = [sorted(g, key=lambda r: r.path.lower())
              for g in buckets.values() if len(g) > 1]
    groups.sort(key=lambda g: -sum(r.size for r in g))
    keepers = [imgdupe.pick_keeper(g, cfg["keep"], prefer_re) for g in groups]

    return dict(groups=groups, keepers=keepers, scores=scores, bad=bad,
                total=len(recs))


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


def borrar(victims, log, progress, cancel):
    n = 0
    for i, r in enumerate(victims, 1):
        if cancel.is_set():
            break
        try:
            os.remove(r.path)
            n += 1
        except OSError as e:
            log("error", "  no se pudo borrar %s: %s" % (r.path, e))
        progress(i, len(victims), "Borrando duplicados")
    return n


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
