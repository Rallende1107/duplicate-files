"""Textos de cantidades como los muestra DCP (REQ-005)."""


def tamano(n):
    """Tamano en unidades binarias con tres cifras y coma decimal: "3,64 TB", "464 GB"."""
    if n < 1024:
        return "%d Bytes" % n
    for unidad in ("KB", "MB", "GB", "TB"):
        n /= 1024
        if n < 1000:
            break
    for decimales in (2, 1, 0):
        texto = "%.*f" % (decimales, n)
        if len(texto.replace(".", "")) <= 3:
            break
    return texto.replace(".", ",") + " " + unidad
