"""Exportar (REQ-018): CSV de archivos y archivo por lotes sobre una carpeta temporal."""

import csv
import time

from core import exportar
from core.analisis import Archivo, Resultado

FECHA = time.mktime((2024, 3, 5, 14, 7, 9, 0, 0, -1))


def _resultado():
    a = Archivo("C:\\Fotos\\uno.jpg", 2048, FECHA, FECHA + 60, False, False, "abc", 1)
    b = Archivo("C:\\Copias; viejas\\uno \"bis\".jpg", 2048, FECHA, FECHA, True, False, "abc", 1)
    c = Archivo("D:\\x\\dos.txt", 10, FECHA, FECHA, False, False, "", 2)
    d = Archivo("D:\\y\\dos.txt", 10, FECHA, FECHA, False, False, "", 2)
    b.marcado = True
    return Resultado(grupos=[[a, b], [c, d]])


def _leer(ruta):
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        return list(csv.reader(f, delimiter=";"))


def test_csv_tiene_bom_cabecera_y_una_fila_por_archivo(tmp_path):
    destino = tmp_path / "lista.csv"
    exportar.a_csv(exportar.archivos(_resultado()), destino)
    assert destino.read_bytes().startswith(b"\xef\xbb\xbfGrupo;Nombre de archivo;Ruta;")
    filas = _leer(destino)
    assert filas[0] == list(exportar.CABECERA)
    assert len(filas) == 5
    assert filas[1][:3] == ["1", "uno.jpg", "C:\\Fotos"]
    assert filas[1][6:] == ["abc", "No", "No"]
    assert filas[2][7:] == ["Sí", "Sí"] and filas[3][7:] == ["No", "No"]


def test_csv_escapa_punto_y_coma_y_comillas(tmp_path):
    destino = tmp_path / "lista.csv"
    exportar.a_csv(exportar.archivos(_resultado()), destino)
    texto = destino.read_text(encoding="utf-8-sig")
    assert '"C:\\Copias; viejas"' in texto and '"uno ""bis"".jpg"' in texto
    assert _leer(destino)[2][1:3] == ['uno "bis".jpg', "C:\\Copias; viejas"]


def test_csv_solo_marcados(tmp_path):
    destino = tmp_path / "marcados.csv"
    exportar.a_csv(exportar.archivos(_resultado(), solo_marcados=True), destino)
    filas = _leer(destino)
    assert [f[1] for f in filas[1:]] == ['uno "bis".jpg']
    assert filas[1][7] == "Sí"


def test_csv_tamano_en_bytes_y_fechas_iso(tmp_path):
    destino = tmp_path / "lista.csv"
    exportar.a_csv(exportar.archivos(_resultado()), destino)
    fila = _leer(destino)[1]
    assert fila[3] == "2048"
    assert fila[4] == "2024-03-05 14:08:09" and fila[5] == "2024-03-05 14:07:09"


def test_lotes_resuelve_la_plantilla(tmp_path):
    destino = tmp_path / "lotes.bat"
    marcados = exportar.archivos(_resultado(), True)
    exportar.a_lotes(marcados, "move /file /folder\\viejos", destino)
    assert destino.read_bytes() == (
        b'move "C:\\Copias; viejas\\uno "bis".jpg" "C:\\Copias; viejas"\\viejos\r\n')


def test_lotes_rutas_entre_comillas(tmp_path):
    destino = tmp_path / "lotes.bat"
    a = Archivo("C:\\Mis fotos\\año.jpg", 1, FECHA, FECHA, False, True)
    exportar.a_lotes([a, a], "del /file", destino)
    assert destino.read_text(encoding="oem").splitlines() == ['del "C:\\Mis fotos\\año.jpg"'] * 2


def test_plantilla_por_defecto_vacia():
    assert exportar.plantilla_de_ajustes(None) == ""
    assert exportar.plantilla_de_ajustes({"plantilla": 3}) == ""
    assert exportar.plantilla_de_ajustes({"plantilla": "del /file"}) == "del /file"
