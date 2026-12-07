"""Metodos de analisis (REQ-004): lista de DCP y hash de archivo completo."""

import pytest

from core import hashes

# valores de referencia publicados para el contenido "abc"
ABC = {
    "MD5": "900150983cd24fb0d6963f7d28e17f72",
    "SHA-1": "a9993e364706816aba3e25717850c26c9cd0d89d",
    "SHA-256": "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
    "SHA-384": "cb00753f45a35e8bb5a03d699ac65007272c32ab0eded1631a8b605a43ff5bed"
               "8086072ba1e7cc2358baeca134c825a7",
    "SHA-512": "ddaf35a193617abacc417349ae20413112e6fa4e89a97ea20a9eeee64b55d39a"
               "2192992a274fc1a836ba3c23a3feebbd454d4423643ce80e2a9ac94fa54ca49f",
    "Blake2b-256": "bddd813c634239723171ef3fee98579b94964e3bb1cb3e427262c8c068d52319",
    "Blake2b-512": "ba80a53f981c4d0d6a2797b69f12f6e94c212f14685ac4b74b12bb6fdbffa2d1"
                   "7d87c5392aab792dc252d5de4533cc9518d38aa8dbf1925ab92386edd4009923",
    "xxHash-64": "44bc2cf5ad770999",
    "CRC32": "352441c2",
}
VACIO = {"MD5": "d41d8cd98f00b204e9800998ecf8427e", "CRC32": "00000000",
         "xxHash-64": "ef46db3751d8e999"}


def test_la_lista_tiene_los_diez_metodos_en_el_orden_de_dcp():
    assert hashes.METODOS == ("Byte-to-Byte", "MD5", "SHA-1", "SHA-256", "SHA-384",
                              "SHA-512", "Blake2b-256", "Blake2b-512", "xxHash-64", "CRC32")
    assert hashes.POR_DEFECTO == "MD5"


def test_cada_metodo_da_el_valor_conocido(tmp_path):
    archivo = tmp_path / "abc.txt"
    archivo.write_bytes(b"abc")
    assert {m: hashes.hash_de_archivo(archivo, m) for m in ABC} == ABC
    assert set(ABC) == set(hashes.METODOS) - {"Byte-to-Byte"}


def test_archivo_mayor_que_un_bloque_da_lo_mismo_que_de_una_vez(tmp_path, monkeypatch):
    archivo = tmp_path / "abc.txt"
    archivo.write_bytes(b"abc")
    monkeypatch.setattr(hashes, "BLOQUE", 2)
    assert hashes.hash_de_archivo(archivo, "CRC32") == ABC["CRC32"]
    assert hashes.hash_de_archivo(archivo, "MD5") == ABC["MD5"]


def test_archivo_vacio(tmp_path):
    archivo = tmp_path / "vacio"
    archivo.write_bytes(b"")
    assert {m: hashes.hash_de_archivo(archivo, m) for m in VACIO} == VACIO


def test_byte_to_byte_no_calcula_hash(tmp_path):
    archivo = tmp_path / "abc.txt"
    archivo.write_bytes(b"abc")
    with pytest.raises(ValueError, match="Byte-to-Byte"):
        hashes.hash_de_archivo(archivo, "Byte-to-Byte")


def test_hash_del_tramo_lee_solo_el_tramo(tmp_path):
    comun = b"x" * hashes.TRAMO
    for nombre, cola in (("a.bin", b"a"), ("b.bin", b"b")):
        (tmp_path / nombre).write_bytes(comun + cola)
    tramos = {hashes.hash_de_archivo(tmp_path / n, "MD5", hashes.TRAMO) for n in ("a.bin", "b.bin")}
    completos = {hashes.hash_de_archivo(tmp_path / n, "MD5") for n in ("a.bin", "b.bin")}
    assert (len(tramos), len(completos)) == (1, 2)
    assert hashes.TRAMO == 16 * 1024
