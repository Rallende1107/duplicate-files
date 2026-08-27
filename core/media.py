"""
Apoyo FFmpeg para los modos Audio y Video (via imageio-ffmpeg, binario
incluido). Si imageio-ffmpeg no esta instalado, HAY_FFMPEG queda False y
la GUI deshabilita esos modos.
"""

import os
import re
import subprocess
import sys
import tempfile

try:
    import imageio_ffmpeg
    HAY_FFMPEG = True
except ImportError:
    HAY_FFMPEG = False

EXTS_AUDIO = {".mp3", ".ogg", ".oga", ".opus", ".wma", ".wav", ".ape",
              ".flac", ".m4a", ".m4p", ".aac", ".aiff", ".alac", ".mka"}
EXTS_VIDEO = {".mp4", ".mkv", ".avi", ".mov", ".webm", ".wmv", ".flv",
              ".m4v", ".mpg", ".mpeg", ".ts", ".3gp", ".3g2", ".asf"}

_SIN_VENTANA = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0


def _ffmpeg():
    return imageio_ffmpeg.get_ffmpeg_exe()


def _correr(args, timeout=600):
    return subprocess.run([_ffmpeg(), "-hide_banner", "-loglevel", "error"] + args,
                          capture_output=True, text=True, errors="replace",
                          creationflags=_SIN_VENTANA, timeout=timeout)


def duracion(path):
    """Duracion en segundos leyendo la cabecera, o None."""
    try:
        r = subprocess.run([_ffmpeg(), "-hide_banner", "-i", path],
                           capture_output=True, text=True, errors="replace",
                           creationflags=_SIN_VENTANA, timeout=30)
    except Exception:
        return None
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", r.stderr)
    if not m:
        return None
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def md5_audio(path, segundos=None):
    """MD5 del AUDIO DECODIFICADO (PCM): ignora tags, caratulas y
    contenedor. El mismo mp3 re-etiquetado o remuxeado da el mismo md5.
    segundos=None compara el archivo completo."""
    args = ["-i", path, "-map", "0:a:0", "-vn"]
    if segundos:
        args += ["-t", str(segundos)]
    args += ["-f", "md5", "-"]
    try:
        r = _correr(args)
    except Exception:
        return None
    if r.returncode != 0:
        return None
    m = re.search(r"MD5=([0-9a-f]+)", r.stdout)
    return m.group(1) if m else None


def md5_streams(path, incluir_audio=True):
    """MD5 de los STREAMS tal cual (sin recodificar): el mismo video
    remuxeado a otro contenedor da el mismo md5."""
    args = ["-i", path]
    if incluir_audio:
        args += ["-map", "0"]
    else:
        args += ["-map", "0:v:0", "-an"]
    args += ["-c", "copy", "-f", "md5", "-"]
    try:
        r = _correr(args)
    except Exception:
        return None
    if r.returncode != 0:
        return None
    m = re.search(r"MD5=([0-9a-f]+)", r.stdout)
    return m.group(1) if m else None


def miniaturas_phash(path, dur, n=3):
    """pHashes de n fotogramas repartidos (10%..90%): detecta el mismo
    video recodificado. Devuelve tuple de ints o None."""
    import imgdupe
    from PIL import Image
    if not dur or dur <= 0:
        return None
    hashes = []
    with tempfile.TemporaryDirectory() as td:
        for i in range(n):
            t = dur * (0.1 + 0.8 * i / max(1, n - 1))
            destino = os.path.join(td, "f%d.png" % i)
            try:
                r = _correr(["-ss", "%.2f" % t, "-i", path,
                             "-frames:v", "1", "-vf", "scale=128:-1", destino])
            except Exception:
                return None
            if r.returncode != 0 or not os.path.exists(destino):
                return None
            try:
                with Image.open(destino) as im:
                    im.load()
                    hashes.append(imgdupe.phash(im))
            except Exception:
                return None
    return tuple(hashes)
