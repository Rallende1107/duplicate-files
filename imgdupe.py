#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
imgdupe - buscador y limpiador de imagenes duplicadas VISUALMENTE.

A diferencia de Duplicate Cleaner en modo hash, esto detecta:
  * duplicados exactos   -> mismo SHA-256 (byte a byte)
  * duplicados visuales  -> la MISMA imagen recodificada, recomprimida,
                            re-escalada, con otro formato o con cambios
                            imperceptibles al ojo.

Metodo:
  1. dHash (gradiente 8x8) + pHash (DCT 8x8)  -> 64 bits cada uno
  2. indexado multi-banda (pigeonhole) para no comparar todo contra todo
  3. verificacion real de cada par candidato con SSIM + delta de color
  4. agrupado por union-find, eleccion de "keeper" y accion segura

Requiere: Pillow, numpy.
"""

from __future__ import annotations

import argparse
import base64
import csv
import html as _html
import io
import json
import os
import re
import shutil
import sqlite3
import sys
import time
from collections import defaultdict
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageFile, ImageFilter, ImageOps

try:
    from main import __version__   # version unica, definida en main.py
except ImportError:                # imgdupe.py copiado suelto, sin main.py
    __version__ = "sin-version"

ImageFile.LOAD_TRUNCATED_IMAGES = True
Image.MAX_IMAGE_PIXELS = None

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

EXTS = {
    ".webp", ".jpg", ".jpeg", ".jpe", ".jfif", ".png", ".bmp", ".gif",
    ".tif", ".tiff", ".avif", ".heic", ".heif", ".ppm", ".pgm", ".tga",
    ".ico", ".dds", ".jp2", ".j2k",
}

HASH_SIZE = 8      # -> 64 bits
PHASH_IMG = 32     # tamano para la DCT
VERIF = 128        # miniatura para SSIM

# dlocal: peor bloque 8x8 de diferencia (ver _delta_local). Un par de
# la MISMA imagen recomprimida/reescalada mide <6; una imagen DISTINTA
# con un cambio chico (tatuaje, expresion, un objeto) mide >100. Solo
# el nivel "visual" lo exige: es el que promete "la misma imagen en
# cualquier formato, variantes afuera".
PRECISION = {
    "exacto":   dict(hamming=0,  ssim=2.00, dlocal=0,   dfino=0,   desc="solo identicos byte a byte"),
    "visual":   dict(hamming=4,  ssim=0.97, dlocal=20,  dfino=9,   dxfino=16, desc="la MISMA imagen en cualquier formato (png/jpg/webp/avif); variantes con cambios chicos quedan fuera"),
    "estricto": dict(hamming=4,  ssim=0.97, dlocal=999, dfino=999, desc="recodificaciones y recompresiones"),
    "normal":   dict(hamming=8,  ssim=0.90, dlocal=999, dfino=999, desc="ademas reescalados y retoques leves"),
    "amplio":   dict(hamming=14, ssim=0.80, dlocal=999, dfino=999, desc="ademas recortes y ediciones (mas falsos positivos)"),
}


# --------------------------------------------------------------------------
# utilidades
# --------------------------------------------------------------------------

def human(n: float) -> str:
    for u in ("B", "KB", "MB", "GB", "TB"):
        if abs(n) < 1024.0:
            return ("%.0f %s" % (n, u)) if u == "B" else ("%.1f %s" % (n, u))
        n /= 1024.0
    return "%.1f PB" % n


def eprint(*a, **k):
    print(*a, file=sys.stderr, **k)


class DSU:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[rb] = ra


# --------------------------------------------------------------------------
# hashes perceptuales
# --------------------------------------------------------------------------

@lru_cache(maxsize=8)
def _dct_matrix(n: int) -> np.ndarray:
    k = np.arange(n).reshape(-1, 1)
    x = np.arange(n).reshape(1, -1)
    m = np.cos(np.pi * (2 * x + 1) * k / (2 * n))
    m[0] *= 1.0 / np.sqrt(2.0)
    return (m * np.sqrt(2.0 / n)).astype(np.float64)


def open_image(path: str) -> Image.Image:
    im = Image.open(path)
    im.load()
    try:
        im = ImageOps.exif_transpose(im)
    except Exception:
        pass
    return im


def _gray(im: Image.Image, w: int, h: int) -> np.ndarray:
    g = im.convert("L").resize((w, h), Image.Resampling.LANCZOS)
    return np.asarray(g, dtype=np.float64)


def _bits(b: np.ndarray) -> int:
    return int.from_bytes(np.packbits(b.flatten()).tobytes(), "big")


def dhash(im: Image.Image) -> int:
    a = _gray(im, HASH_SIZE + 1, HASH_SIZE)
    return _bits(a[:, 1:] > a[:, :-1])


def phash(im: Image.Image) -> int:
    a = _gray(im, PHASH_IMG, PHASH_IMG)
    m = _dct_matrix(PHASH_IMG)
    d = m @ a @ m.T
    low = d[:HASH_SIZE, :HASH_SIZE]
    med = float(np.median(low.flatten()[1:]))   # mediana excluyendo la componente DC
    return _bits(low > med)


def _pil_variants(im: Image.Image):
    """8 orientaciones: 4 rotaciones x espejo."""
    out = [im]
    for k in (1, 2, 3):
        out.append(im.rotate(90 * k, expand=True))
    mi = ImageOps.mirror(im)
    out.append(mi)
    for k in (1, 2, 3):
        out.append(mi.rotate(90 * k, expand=True))
    return out


def hamming(a: int, b: int) -> int:
    return (a ^ b).bit_count()


# --------------------------------------------------------------------------
# SSIM (sin scipy: filtro de caja via sumas acumuladas)
# --------------------------------------------------------------------------

def _box(a: np.ndarray, k: int) -> np.ndarray:
    c = np.cumsum(np.cumsum(a, axis=0), axis=1)
    c = np.pad(c, ((1, 0), (1, 0)), mode="constant")
    s = c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]
    return s / float(k * k)


def ssim(x: np.ndarray, y: np.ndarray, k: int = 8) -> float:
    x = x.astype(np.float64)
    y = y.astype(np.float64)
    C1 = (0.01 * 255.0) ** 2
    C2 = (0.03 * 255.0) ** 2
    mx, my = _box(x, k), _box(y, k)
    vx = _box(x * x, k) - mx * mx
    vy = _box(y * y, k) - my * my
    cxy = _box(x * y, k) - mx * my
    num = (2 * mx * my + C1) * (2 * cxy + C2)
    den = (mx * mx + my * my + C1) * (vx + vy + C2)
    return float(np.mean(num / den))


def _luma(a: np.ndarray) -> np.ndarray:
    return a[:, :, 0] * 0.299 + a[:, :, 1] * 0.587 + a[:, :, 2] * 0.114


@lru_cache(maxsize=256)
def _verif_thumb(path: str, mtime_ns: int) -> np.ndarray:
    im = open_image(path).convert("RGB").resize((VERIF, VERIF), Image.Resampling.LANCZOS)
    return np.asarray(im, dtype=np.float32)


def _orient(a: np.ndarray, i: int) -> np.ndarray:
    if i == 0:
        return a
    if i >= 4:
        a = np.fliplr(a)
    return np.ascontiguousarray(np.rot90(a, i % 4))


def _delta_color(a: np.ndarray, b: np.ndarray) -> float:
    """Diferencia de color entre dos miniaturas RGB ya orientadas.

    La media RGB sola dejaba pasar una version blanco y negro de una
    foto a color: en imagenes mayormente neutras/oscuras el color real
    se diluye en el promedio (y el SSIM va sobre luminancia, asi que
    tampoco lo ve). Por eso se combina con la diferencia de CROMA
    (R-G y B-G por pixel, que en una imagen gris son ~0) tomando el
    percentil 90: el color localizado pesa aunque el resto sea neutro.
    """
    media = float(np.mean(np.abs(a - b)))
    ca = np.abs((a[:, :, 0] - a[:, :, 1]) - (b[:, :, 0] - b[:, :, 1]))
    cb = np.abs((a[:, :, 2] - a[:, :, 1]) - (b[:, :, 2] - b[:, :, 1]))
    croma = float(np.percentile(ca + cb, 90))
    return max(media, croma)


def _delta_local(a: np.ndarray, b: np.ndarray) -> float:
    """Peor diferencia LOCAL (media por bloque 8x8 del maximo por canal
    RGB; se toma el bloque mas alto). Distingue 'misma imagen
    recomprimida' (ruido repartido parejo: todos los bloques bajos) de
    'imagen DISTINTA con un cambio chico' (otra expresion, un objeto
    movido o de otro color: la zona cambiada dispara su bloque aunque el
    promedio global y el SSIM global casi no se muevan). Se mide sobre
    el maximo por canal para no perder cambios de color que conservan
    la luminancia."""
    d = np.abs(a - b).max(axis=2)
    return float(np.max(_box(d, 8)))


VERIF_FINA = 512   # miniatura de la verificacion local FINA (nivel visual)


@lru_cache(maxsize=64)
def _verif_thumb_fina(path: str, mtime_ns: int) -> np.ndarray:
    im = open_image(path).convert("RGB").resize((VERIF_FINA, VERIF_FINA),
                                                Image.Resampling.LANCZOS)
    # blur radio 2: cada codec redondea el ruido fino a su manera y eso
    # inflaba la diferencia entre recompresiones de la MISMA imagen
    # (hasta 14 en el peor caso); con r=2 ese ruido cae a <7 mientras un
    # cambio estructural real (tatuaje, color, un objeto) apenas baja
    # (se mantiene >13). Calibrado con pares-trampa reales del usuario.
    im = im.filter(ImageFilter.GaussianBlur(2))
    return np.asarray(im, dtype=np.float32)


def delta_local_fina(ra, rb, orient_i: int) -> float:
    """Verificacion local FINA a 512px (con blur r=2), solo para pares
    que ya pasaron todo lo demas. A 128px un cambio chico en una imagen
    grande (un tatuaje de ~40px en 1920x1080 queda en ~3px) se pierde
    dentro de su bloque; a 512px dispara el bloque. Calibrado con
    pares-trampa REALES del usuario: misma imagen recomprimida/
    reescalada/otro-formato <=7 (peor caso), variantes (tatuaje, color
    quitado, cambio sutil) >=13."""
    A = _orient(_verif_thumb_fina(ra.path, ra.mtime_ns), orient_i).astype(np.float64)
    B = _verif_thumb_fina(rb.path, rb.mtime_ns).astype(np.float64)
    return _delta_local(A, B)


VERIF_XFINA = 1024   # miniatura de la verificacion EXTRA fina (nivel visual)


@lru_cache(maxsize=32)
def _verif_thumb_xfina(path: str, mtime_ns: int) -> np.ndarray:
    # uint8 para que el cache no se dispare (1024x1024x3 = 3 MB por imagen)
    im = open_image(path).convert("RGB").resize((VERIF_XFINA, VERIF_XFINA),
                                                Image.Resampling.LANCZOS)
    im = im.filter(ImageFilter.GaussianBlur(1))
    return np.asarray(im, dtype=np.uint8)


def delta_local_xfina(ra, rb, orient_i: int) -> float:
    """Tercera verificacion local, a 1024px con blur r=1, solo para pares
    que ya pasaron la fina de 512px. Un cambio MUY sutil (labios apenas
    abiertos vs cerrados en un render 1920x1080) a 512px+blur2 quedaba
    en ~5 (igual que una recompresion) y a 1024px+blur1 sube a ~19.
    Calibrado con renders reales del usuario y recompresiones sinteticas
    de la misma imagen: webp q50 9.7, webp q30 14.0, jpg q40 9.5,
    540p reescalado 12.3 (todas <=16); variante sutil 19.3, variantes
    claras 29-31 (todas >16)."""
    A = _orient(_verif_thumb_xfina(ra.path, ra.mtime_ns), orient_i).astype(np.float64)
    B = _verif_thumb_xfina(rb.path, rb.mtime_ns).astype(np.float64)
    return _delta_local(A, B)


def pair_score(ra, rb, rotations: bool):
    """-> (ssim, delta_color, delta_local, orientacion)"""
    A = _verif_thumb(ra.path, ra.mtime_ns)
    B = _verif_thumb(rb.path, rb.mtime_ns)
    Bf = B.astype(np.float64)
    lb = _luma(Bf)
    best = (-1.0, 999.0, 999.0, 0)
    for i in (range(8) if rotations else (0,)):
        Ai = _orient(A, i).astype(np.float64)
        s = ssim(_luma(Ai), lb)
        if s > best[0]:
            best = (s, _delta_color(Ai, Bf), _delta_local(Ai, Bf), i)
    return best


# --------------------------------------------------------------------------
# registro + cache
# --------------------------------------------------------------------------

@dataclass
class Rec:
    path: str
    size: int
    mtime_ns: int
    w: int = 0
    h: int = 0
    sha: str = ""
    dh: tuple = field(default_factory=tuple)
    ph: tuple = field(default_factory=tuple)
    err: str = ""

    @property
    def pixels(self) -> int:
        return self.w * self.h

    @property
    def name(self) -> str:
        return os.path.basename(self.path)

    @property
    def mtime(self) -> float:
        return self.mtime_ns / 1e9


class Cache:
    def __init__(self, path):
        self.db = None
        if path is None:
            return
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            self.db = sqlite3.connect(str(path))
            self.db.execute(
                "CREATE TABLE IF NOT EXISTS f("
                " path TEXT PRIMARY KEY, size INT, mtime_ns INT,"
                " w INT, h INT, sha TEXT, dh TEXT, ph TEXT, nvar INT)"
            )
            self.db.commit()
        except Exception as e:
            eprint("aviso: cache deshabilitado (%s)" % e)
            self.db = None

    def get(self, path, size, mtime_ns, nvar):
        if not self.db:
            return None
        r = self.db.execute(
            "SELECT size,mtime_ns,w,h,sha,dh,ph,nvar FROM f WHERE path=?", (path,)
        ).fetchone()
        if not r or r[0] != size or r[1] != mtime_ns or (r[7] or 0) < nvar:
            return None
        dh = tuple(int(x, 16) for x in r[5].split(",")) if r[5] else ()
        ph = tuple(int(x, 16) for x in r[6].split(",")) if r[6] else ()
        if not dh or not ph:
            return None
        return Rec(path, size, mtime_ns, r[2], r[3], r[4] or "", dh[:nvar], ph[:nvar])

    def put(self, rec):
        if not self.db:
            return
        self.db.execute(
            "INSERT OR REPLACE INTO f VALUES(?,?,?,?,?,?,?,?,?)",
            (rec.path, rec.size, rec.mtime_ns, rec.w, rec.h, rec.sha,
             ",".join("%x" % x for x in rec.dh),
             ",".join("%x" % x for x in rec.ph),
             len(rec.dh)),
        )

    def commit(self):
        if self.db:
            try:
                self.db.commit()
            except Exception:
                pass


def sha256(path: str) -> str:
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# --------------------------------------------------------------------------
# escaneo
# --------------------------------------------------------------------------

def scan(roots, recursive, min_bytes, excludes):
    ex = [re.compile(p, re.I) for p in excludes]
    seen = set()
    out = []
    for root in roots:
        root = os.path.abspath(root)
        if os.path.isfile(root):
            walker = [(os.path.dirname(root), [], [os.path.basename(root)])]
        elif recursive:
            walker = os.walk(root)
        else:
            try:
                names = os.listdir(root)
            except OSError:
                continue
            walker = [(root, [], names)]
        for d, _dirs, files in walker:
            for fn in files:
                if os.path.splitext(fn)[1].lower() not in EXTS:
                    continue
                p = os.path.join(d, fn)
                key = os.path.normcase(os.path.abspath(p))
                if key in seen:
                    continue
                if any(r.search(p) for r in ex):
                    continue
                try:
                    st = os.stat(p)
                except OSError:
                    continue
                if st.st_size < min_bytes:
                    continue
                seen.add(key)
                out.append(Rec(os.path.abspath(p), st.st_size, st.st_mtime_ns))
    return out


def build_hashes(recs, cache, rotations, quiet):
    nvar = 8 if rotations else 1
    total = len(recs)
    from_cache = 0
    bad = []
    t0 = time.time()
    for i, r in enumerate(recs):
        c = cache.get(r.path, r.size, r.mtime_ns, nvar)
        if c:
            r.w, r.h, r.sha, r.dh, r.ph = c.w, c.h, c.sha, c.dh, c.ph
            from_cache += 1
        else:
            try:
                im = open_image(r.path)
                r.w, r.h = im.size
                vs = _pil_variants(im) if rotations else [im]
                r.dh = tuple(dhash(v) for v in vs)
                r.ph = tuple(phash(v) for v in vs)
                cache.put(r)
            except Exception as e:
                r.err = "%s: %s" % (type(e).__name__, e)
                bad.append(r)
        if not quiet and (i % 50 == 0 or i == total - 1):
            el = time.time() - t0
            eprint("\r  hasheando %d/%d  (%.0f img/s)   "
                   % (i + 1, total, (i + 1) / el if el > 0.05 else 0), end="")
    if not quiet:
        eprint("")
        if from_cache:
            eprint("  %d de %d desde cache" % (from_cache, total))
    cache.commit()
    ok = [r for r in recs if not r.err and r.dh]
    return ok, bad


# --------------------------------------------------------------------------
# candidatos por indexado multi-banda
# --------------------------------------------------------------------------

def candidate_pairs(recs, threshold, exhaustive, quiet):
    n = len(recs)
    pairs = set()

    if exhaustive or n <= 400:
        for i in range(n):
            for j in range(i + 1, n):
                pairs.add((i, j))
        return pairs

    nbands = max(1, min(8, threshold + 1))
    width = 64 // nbands
    mask = (1 << width) - 1
    big = 0
    for which, getter in (("d", lambda r: r.dh), ("p", lambda r: r.ph)):
        buckets = defaultdict(list)
        for idx, r in enumerate(recs):
            for h in getter(r):
                for b in range(nbands):
                    buckets[(which, b, (h >> (b * width)) & mask)].append(idx)
        for ids in buckets.values():
            u = sorted(set(ids))
            if len(u) < 2:
                continue
            if len(u) > 4000:
                big += 1
            for a in range(len(u)):
                for c in range(a + 1, len(u)):
                    pairs.add((u[a], u[c]))
    if big and not quiet:
        eprint("  aviso: %d bloques enormes (imagenes casi planas); "
               "sube --min-bytes si va lento" % big)
    return pairs


# --------------------------------------------------------------------------
# eleccion del archivo a conservar
# --------------------------------------------------------------------------

KEEP_KEYS = {
    "mejor":        lambda r: (-r.pixels, -r.size, len(r.name), r.path.lower()),
    "mayor":        lambda r: (-r.size, -r.pixels, r.path.lower()),
    "menor":        lambda r: (r.size, -r.pixels, r.path.lower()),
    "antiguo":      lambda r: (r.mtime_ns, r.path.lower()),
    "reciente":     lambda r: (-r.mtime_ns, r.path.lower()),
    "nombre-largo": lambda r: (-len(r.name), -r.pixels, r.path.lower()),
    "nombre-corto": lambda r: (len(r.name), -r.pixels, r.path.lower()),
}


def pick_keeper(group, mode, prefer_re):
    pool = group
    if prefer_re:
        pref = [r for r in group if prefer_re.search(r.name)]
        if pref:
            pool = pref
    return min(pool, key=KEEP_KEYS[mode])


def skey(a, b):
    return (min(id(a), id(b)), max(id(a), id(b)))


# --------------------------------------------------------------------------
# informe HTML
# --------------------------------------------------------------------------

CSS = """
:root{--bg:#faf9f7;--fg:#1a1a1a;--mut:#6b6b6b;--line:#e2ded8;--card:#fff;
      --keep:#1f7a4d;--keepbg:#e8f5ee;--dup:#b3541e;--dupbg:#fdf0e7;--acc:#2f6fdb}
@media (prefers-color-scheme:dark){:root{--bg:#16150f;--fg:#eceae4;--mut:#9a968c;
      --line:#33312a;--card:#201e18;--keep:#5fd39a;--keepbg:#16281f;--dup:#f0a06a;
      --dupbg:#2a1e14;--acc:#78a6f5}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);
     font:15px/1.5 ui-sans-serif,system-ui,"Segoe UI",sans-serif}
.wrap{max-width:1200px;margin:0 auto;padding:32px 20px 150px}
h1{font-size:26px;margin:0 0 4px}
.sub{color:var(--mut);margin:0 0 28px;font-size:13px;word-break:break-all}
.stats{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:32px}
.stat{background:var(--card);border:1px solid var(--line);border-radius:10px;
      padding:12px 16px;min-width:130px}
.stat b{display:block;font-size:22px}
.stat span{color:var(--mut);font-size:11px;text-transform:uppercase;letter-spacing:.07em}
.grp{background:var(--card);border:1px solid var(--line);border-radius:12px;
     padding:16px;margin-bottom:18px}
.ghead{display:flex;justify-content:space-between;align-items:baseline;
       gap:12px;flex-wrap:wrap;margin-bottom:12px}
.ghead h2{font-size:15px;margin:0}
.ghead .m{color:var(--mut);font-size:13px}
.row{display:flex;gap:14px;overflow-x:auto;padding-bottom:6px}
.it{flex:0 0 260px;border:2px solid var(--line);border-radius:10px;
    padding:10px;background:var(--bg)}
.it.k{border-color:var(--keep);background:var(--keepbg)}
.it.d{border-color:var(--dup);background:var(--dupbg)}
.it img{width:100%;height:146px;object-fit:contain;background:#000;
        border-radius:6px;display:block}
.tag{display:inline-block;font-size:11px;font-weight:700;letter-spacing:.06em;
     padding:2px 7px;border-radius:5px;margin:8px 0 6px}
.tag.k{background:var(--keep);color:var(--bg)}
.tag.d{background:var(--dup);color:var(--bg)}
.fn{font-size:12px;word-break:break-all;line-height:1.35}
.meta{font-size:11px;color:var(--mut);margin-top:5px;word-break:break-all}
label{display:flex;gap:6px;align-items:center;font-size:12px;margin-top:8px;cursor:pointer}
.bar{position:fixed;left:0;right:0;bottom:0;background:var(--card);
     border-top:1px solid var(--line);padding:12px 20px}
.bar .in{max-width:1200px;margin:0 auto;display:flex;gap:10px;align-items:center;flex-wrap:wrap}
button{font:inherit;font-size:13px;padding:7px 14px;border-radius:8px;
       border:1px solid var(--line);background:var(--bg);color:var(--fg);cursor:pointer}
button.p{background:var(--acc);color:#fff;border-color:transparent}
textarea{width:100%;max-width:1200px;margin:10px auto 0;display:block;height:110px;
         font:12px/1.45 ui-monospace,Consolas,monospace;padding:10px;border-radius:8px;
         border:1px solid var(--line);background:var(--bg);color:var(--fg)}
"""

JS = """
function sel(v){document.querySelectorAll('.pick').forEach(c=>c.checked=v);upd()}
function upd(){
  const n=document.querySelectorAll('.pick:checked').length;
  document.getElementById('cnt').textContent=n+' seleccionados';
}
function gen(){
  const ps=[...document.querySelectorAll('.pick:checked')]
    .map(c=>"Remove-Item -LiteralPath '"+c.dataset.p.replace(/'/g,"''")+"'");
  const t=document.getElementById('out');
  t.style.display='block';
  t.value=ps.length? ps.join('\\n') : '# nada seleccionado';
  t.focus(); t.select();
}
document.addEventListener('change',e=>{if(e.target.classList.contains('pick'))upd()});
upd();
"""


def thumb_data_uri(path, px=420):
    try:
        im = open_image(path).convert("RGB")
        im.thumbnail((px, px), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=72, optimize=True)
        return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    except Exception:
        return ""


def write_html(out_path, groups, keepers, scores, stats, roots):
    e = _html.escape
    P = ["<title>Duplicados visuales</title>", "<style>%s</style>" % CSS, '<div class="wrap">',
         "<h1>Duplicados visuales</h1>",
         '<p class="sub">%s &middot; %s</p>' % (e(" | ".join(roots)), time.strftime("%Y-%m-%d %H:%M")),
         '<div class="stats">']
    for lbl, val in stats:
        P.append('<div class="stat"><b>%s</b><span>%s</span></div>' % (e(str(val)), e(lbl)))
    P.append("</div>")

    for gi, (g, keep) in enumerate(zip(groups, keepers), 1):
        waste = sum(r.size for r in g if r is not keep)
        sims = [scores[skey(keep, r)][0] for r in g if r is not keep and skey(keep, r) in scores]
        best = max(sims, default=1.0)
        P.append('<div class="grp"><div class="ghead">')
        P.append("<h2>Grupo %d &middot; %d archivos</h2>" % (gi, len(g)))
        P.append('<div class="m">similitud hasta %.2f%% &middot; recuperable %s</div>'
                 % (best * 100, human(waste)))
        P.append('</div><div class="row">')
        for r in g:
            k = r is keep
            uri = thumb_data_uri(r.path)
            P.append('<div class="it %s">' % ("k" if k else "d"))
            if uri:
                P.append('<img src="%s" alt="">' % uri)
            P.append('<span class="tag %s">%s</span>'
                     % ("k" if k else "d", "CONSERVAR" if k else "DUPLICADO"))
            P.append('<div class="fn">%s</div>' % e(r.name))
            P.append('<div class="meta">%dx%d &middot; %s &middot; %s</div>'
                     % (r.w, r.h, human(r.size),
                        time.strftime("%Y-%m-%d", time.localtime(r.mtime))))
            P.append('<div class="meta">%s</div>' % e(os.path.dirname(r.path)))
            if not k:
                s = scores.get(skey(keep, r))
                if s:
                    P.append('<div class="meta">SSIM %.4f &middot; hamming %d &middot; %s</div>'
                             % (s[0], s[2], "identico byte a byte" if s[3] else "visual"))
                P.append('<label><input type="checkbox" class="pick" data-p=%s checked> borrar</label>'
                         % _html.escape(json.dumps(r.path), quote=True))
            P.append("</div>")
        P.append("</div></div>")

    P.append("</div>")
    P.append('<div class="bar"><div class="in">')
    P.append('<span id="cnt"></span>')
    P.append('<button onclick="sel(true)">Marcar todo</button>')
    P.append('<button onclick="sel(false)">Desmarcar</button>')
    P.append('<button class="p" onclick="gen()">Generar comandos PowerShell</button>')
    P.append('</div><textarea id="out" style="display:none" spellcheck="false"></textarea></div>')
    P.append("<script>%s</script>" % JS)

    Path(out_path).write_text("\n".join(P), encoding="utf-8")


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------

def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="imgdupe",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description="Encuentra imagenes duplicadas VISUALMENTE (no solo por hash binario).",
        epilog="""ejemplos:
  imgdupe.py .                                   informe de la carpeta actual
  imgdupe.py D:\\fotos -p estricto --html r.html   informe visual en el navegador
  imgdupe.py . --keep nombre-largo               conservar el nombre mas descriptivo
  imgdupe.py . --prefer "^DevLog-"               conservar los que empiecen por DevLog-
  imgdupe.py . --move-to .\\_dupes --apply        mover duplicados (reversible)
  imgdupe.py --undo .\\_dupes\\_undo_XXX.json --apply   deshacer el movimiento
""")
    ap.add_argument("roots", nargs="*", default=["."], help="carpetas o archivos a revisar")
    ap.add_argument("-p", "--precision", default="normal", choices=list(PRECISION),
                    help="rigor de la deteccion (def: normal)")
    ap.add_argument("--hamming", type=int, help="umbral de distancia de hash 0-64 (pisa --precision)")
    ap.add_argument("--ssim", type=float, help="umbral SSIM 0-1 (pisa --precision)")
    ap.add_argument("--color-max", type=float, default=18.0,
                    help="delta de color maximo 0-255 (def: 18)")
    ap.add_argument("--rotations", action="store_true",
                    help="detectar tambien rotadas y espejadas (mas lento)")
    ap.add_argument("--no-recursive", dest="recursive", action="store_false",
                    help="no entrar en subcarpetas")
    ap.add_argument("--min-bytes", type=int, default=2048,
                    help="ignorar archivos menores (def: 2048)")
    ap.add_argument("--exclude", action="append", default=[],
                    help="regex de rutas a ignorar (repetible)")
    ap.add_argument("--keep", default="mejor", choices=list(KEEP_KEYS),
                    help="cual conservar de cada grupo (def: mejor)")
    ap.add_argument("--prefer", help="regex: si un nombre casa, tiene prioridad para conservarse")
    ap.add_argument("--move-to", help="mover los duplicados a esta carpeta (reversible)")
    ap.add_argument("--delete", action="store_true", help="BORRAR los duplicados (irreversible)")
    ap.add_argument("--apply", action="store_true", help="ejecutar de verdad; sin esto solo simula")
    ap.add_argument("--undo", help="restaurar desde un _undo_*.json y salir")
    ap.add_argument("--html", help="escribir informe visual HTML")
    ap.add_argument("--csv", help="exportar grupos a CSV")
    ap.add_argument("--json", dest="json_out", help="exportar grupos a JSON")
    ap.add_argument("--exhaustive", action="store_true",
                    help="comparar todos contra todos (lento, maxima cobertura)")
    ap.add_argument("--no-cache", action="store_true")
    ap.add_argument("--cache", help="ruta del cache sqlite")
    ap.add_argument("-q", "--quiet", action="store_true")
    ap.add_argument("--version", action="version", version="imgdupe " + __version__)
    a = ap.parse_args(argv)

    if a.undo:
        return do_undo(a.undo, a.apply)

    prof = PRECISION[a.precision]
    thr = a.hamming if a.hamming is not None else prof["hamming"]
    smin = a.ssim if a.ssim is not None else prof["ssim"]
    dlmax = prof.get("dlocal", 999) or 999
    dfmax = prof.get("dfino", 999) or 999
    exact_only = (a.precision == "exacto" and a.ssim is None and a.hamming is None)
    prefer_re = re.compile(a.prefer, re.I) if a.prefer else None

    cache_path = None if a.no_cache else Path(a.cache or (Path.home() / ".imgdupe" / "cache.db"))
    cache = Cache(cache_path)

    if not a.quiet:
        eprint("imgdupe %s  |  precision=%s (hamming<=%d, ssim>=%.2f)%s"
               % (__version__, a.precision, thr, smin, "  +rotaciones" if a.rotations else ""))
        eprint("  %s" % prof["desc"])

    recs = scan(a.roots, a.recursive, a.min_bytes, a.exclude)
    if not a.quiet:
        eprint("  %d imagenes encontradas" % len(recs))
    if len(recs) < 2:
        print("No hay suficientes imagenes para comparar.")
        return 0

    recs, bad = build_hashes(recs, cache, a.rotations, a.quiet)

    # SHA solo donde el tamano coincide: barato y suficiente para detectar exactos
    by_size = defaultdict(list)
    for r in recs:
        by_size[r.size].append(r)
    for lst in by_size.values():
        if len(lst) > 1:
            for r in lst:
                if not r.sha:
                    try:
                        r.sha = sha256(r.path)
                        cache.put(r)
                    except OSError:
                        pass
    cache.commit()

    pairs = candidate_pairs(recs, thr, a.exhaustive, a.quiet)
    if not a.quiet:
        eprint("  %d pares candidatos -> verificando..." % len(pairs))

    dsu = DSU(len(recs))
    scores = {}
    checked = 0
    for (i, j) in pairs:
        ri, rj = recs[i], recs[j]
        if ri.sha and ri.sha == rj.sha:
            dsu.union(i, j)
            scores[skey(ri, rj)] = (1.0, 0.0, 0, True)
            continue
        if exact_only:
            continue
        hd = min(hamming(x, rj.dh[0]) for x in ri.dh)
        hp = min(hamming(x, rj.ph[0]) for x in ri.ph)
        hbest = min(hd, hp)
        if hbest > thr:
            continue
        s, dc, dl, _o = pair_score(ri, rj, a.rotations)
        checked += 1
        if not a.quiet and checked % 25 == 0:
            eprint("\r  SSIM en %d pares..." % checked, end="")
        if s >= smin and dc <= a.color_max and dl <= dlmax:
            if dfmax < 999 and delta_local_fina(ri, rj, _o) > dfmax:
                continue        # variante con cambio chico: no es duplicado
            dsu.union(i, j)
            scores[skey(ri, rj)] = (s, dc, hbest, False)
    if not a.quiet and checked:
        eprint("\r  %d pares verificados con SSIM        " % checked)

    buckets = defaultdict(list)
    for idx, r in enumerate(recs):
        buckets[dsu.find(idx)].append(r)
    groups = [sorted(g, key=lambda r: r.path.lower()) for g in buckets.values() if len(g) > 1]
    groups.sort(key=lambda g: -sum(r.size for r in g))
    keepers = [pick_keeper(g, a.keep, prefer_re) for g in groups]

    ndup = sum(len(g) - 1 for g in groups)
    waste = sum(sum(r.size for r in g if r is not k) for g, k in zip(groups, keepers))

    print()
    if not groups:
        print("Sin duplicados con precision '%s'. Prueba -p amplio o --rotations." % a.precision)
    for gi, (g, keep) in enumerate(zip(groups, keepers), 1):
        gw = sum(r.size for r in g if r is not keep)
        print("Grupo %d  -  %d archivos  -  recuperable %s" % (gi, len(g), human(gw)))
        for r in g:
            when = time.strftime("%Y-%m-%d", time.localtime(r.mtime))
            if r is keep:
                print("   CONSERVAR  %5dx%-5d %9s  %s  %s"
                      % (r.w, r.h, human(r.size), when, r.name))
            else:
                s = scores.get(skey(keep, r))
                tail = ""
                if s:
                    tail = ("  [identico byte a byte]" if s[3]
                            else "  [SSIM %.4f  hamming %d]" % (s[0], s[2]))
                print("   duplicado  %5dx%-5d %9s  %s  %s%s"
                      % (r.w, r.h, human(r.size), when, r.name, tail))
        dirs = sorted({os.path.dirname(r.path) for r in g})
        if len(dirs) > 1:
            for d in dirs:
                print("      en: %s" % d)
        print()

    print("Resumen: %d imagenes  |  %d grupos  |  %d duplicados  |  %s recuperables"
          % (len(recs), len(groups), ndup, human(waste)))
    if bad:
        print("%d archivos ilegibles (--json para el detalle)" % len(bad))

    if a.html:
        stats = [("imagenes", len(recs)), ("grupos", len(groups)),
                 ("duplicados", ndup), ("recuperable", human(waste))]
        write_html(a.html, groups, keepers, scores, stats, [os.path.abspath(x) for x in a.roots])
        print("Informe HTML: %s" % os.path.abspath(a.html))

    if a.csv:
        with open(a.csv, "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.writer(fh, delimiter=";")
            w.writerow(["grupo", "rol", "ruta", "ancho", "alto", "bytes",
                        "modificado", "ssim", "hamming", "sha256"])
            for gi, (g, keep) in enumerate(zip(groups, keepers), 1):
                for r in g:
                    s = scores.get(skey(keep, r))
                    w.writerow([gi, "conservar" if r is keep else "duplicado", r.path,
                                r.w, r.h, r.size,
                                time.strftime("%Y-%m-%d %H:%M", time.localtime(r.mtime)),
                                ("%.6f" % s[0]) if s else "", s[2] if s else "", r.sha])
        print("CSV: %s" % os.path.abspath(a.csv))

    if a.json_out:
        payload = {
            "version": __version__, "precision": a.precision,
            "hamming": thr, "ssim_min": smin,
            "roots": [os.path.abspath(x) for x in a.roots],
            "total": len(recs), "waste_bytes": waste,
            "unreadable": [{"path": r.path, "error": r.err} for r in bad],
            "groups": [],
        }
        for g, keep in zip(groups, keepers):
            payload["groups"].append({
                "keep": keep.path,
                "files": [{"path": r.path, "w": r.w, "h": r.h, "bytes": r.size,
                           "sha256": r.sha, "duplicate": r is not keep} for r in g],
            })
        Path(a.json_out).write_text(json.dumps(payload, indent=2, ensure_ascii=False),
                                    encoding="utf-8")
        print("JSON: %s" % os.path.abspath(a.json_out))

    if a.move_to or a.delete:
        victims = [r for g, k in zip(groups, keepers) for r in g if r is not k]
        if not victims:
            return 0
        if not a.apply:
            print("\nSIMULACION (agrega --apply para ejecutar): %s %d archivos, %s"
                  % ("mover" if a.move_to else "BORRAR", len(victims), human(waste)))
            return 0
        if a.move_to:
            dest = Path(a.move_to).resolve()
            dest.mkdir(parents=True, exist_ok=True)
            log = []
            for r in victims:
                drive, rest = os.path.splitdrive(r.path)
                sub = dest / drive.replace(":", "") / rest.lstrip("\\/")
                sub.parent.mkdir(parents=True, exist_ok=True)
                t, n = sub, 1
                while t.exists():
                    t = sub.with_name("%s__%d%s" % (sub.stem, n, sub.suffix))
                    n += 1
                shutil.move(r.path, str(t))
                log.append({"from": r.path, "to": str(t)})
            lf = dest / ("_undo_%s.json" % time.strftime("%Y%m%d_%H%M%S"))
            lf.write_text(json.dumps(log, indent=2, ensure_ascii=False), encoding="utf-8")
            print("\nMovidos %d archivos a %s" % (len(log), dest))
            print('Deshacer con:  python imgdupe.py --undo "%s" --apply' % lf)
        else:
            n = 0
            for r in victims:
                try:
                    os.remove(r.path)
                    n += 1
                except OSError as ex:
                    print("  no se pudo borrar %s: %s" % (r.path, ex))
            print("\nBorrados %d archivos (%s)" % (n, human(waste)))
    return 0


def do_undo(logfile, apply_it):
    entries = json.loads(Path(logfile).read_text(encoding="utf-8"))
    if not apply_it:
        print("SIMULACION: restauraria %d archivos (agrega --apply)" % len(entries))
        for e in entries[:10]:
            print("  %s  ->  %s" % (e["to"], e["from"]))
        if len(entries) > 10:
            print("  ... y %d mas" % (len(entries) - 10))
        return 0
    n = 0
    for e in entries:
        try:
            os.makedirs(os.path.dirname(e["from"]), exist_ok=True)
            shutil.move(e["to"], e["from"])
            n += 1
        except OSError as ex:
            print("  fallo %s: %s" % (e["to"], ex))
    print("Restaurados %d de %d archivos" % (n, len(entries)))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        eprint("\ninterrumpido")
        sys.exit(130)
