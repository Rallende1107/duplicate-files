"""Metodos de analisis de DCP (REQ-004, REQ-006): la lista y el hash de un archivo.

Byte-to-Byte esta en la lista pero no calcula hash: compara contenidos (core.analisis).
"""

import hashlib
import zlib

import xxhash

POR_DEFECTO = "MD5"
BLOQUE = 1024 * 1024
TRAMO = 16 * 1024           # tramo inicial del hash "parcial", el de DCP (REQ-006 D-07)


class _Crc32:
    def __init__(self):
        self._valor = 0

    def update(self, datos):
        self._valor = zlib.crc32(datos, self._valor)

    def hexdigest(self):
        return "%08x" % self._valor


_NUEVO = {
    "MD5": hashlib.md5,
    "SHA-1": hashlib.sha1,
    "SHA-256": hashlib.sha256,
    "SHA-384": hashlib.sha384,
    "SHA-512": hashlib.sha512,
    "Blake2b-256": lambda: hashlib.blake2b(digest_size=32),
    "Blake2b-512": hashlib.blake2b,
    "xxHash-64": xxhash.xxh64,
    "CRC32": _Crc32,
}

# en el orden del desplegable de DCP
METODOS = ("Byte-to-Byte",) + tuple(_NUEVO)


def normalizar(metodo):
    """El metodo si existe; si no (ajuste desconocido o ausente), el de por defecto."""
    return metodo if metodo in METODOS else POR_DEFECTO


def hash_de_archivo(ruta, metodo, limite=None):
    """Hash en hexadecimal del archivo, o solo de sus primeros `limite` bytes.

    Un archivo ilegible lanza OSError.
    """
    if metodo not in _NUEVO:
        raise ValueError("El metodo '%s' no calcula hash" % metodo)
    h = _NUEVO[metodo]()
    with open(ruta, "rb") as f:
        if limite is not None:
            h.update(f.read(limite))
        else:
            while bloque := f.read(BLOQUE):
                h.update(bloque)
    return h.hexdigest()
