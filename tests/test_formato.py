"""Formato de tamanos como DCP (REQ-005)."""

from core.formato import tamano

GB = 1024 ** 3


def test_tamano_tres_cifras_y_coma_decimal():
    assert tamano(0) == "0 Bytes"
    assert tamano(1023) == "1023 Bytes"
    assert tamano(1024) == "1,00 KB"
    assert tamano(int(60.4 * 1024)) == "60,4 KB"
    assert tamano(int(3.24 * 1024 ** 2)) == "3,24 MB"
    assert tamano(464 * GB) == "464 GB"
    assert tamano(int(53.7 * GB)) == "53,7 GB"
    assert tamano(int(3.64 * 1024 * GB)) == "3,64 TB"
    assert tamano(int(99.96 * GB)) == "100 GB"
    assert tamano(1010 * GB) == "0,99 TB"
    assert tamano(2000 * 1024 * GB) == "2000 TB"
