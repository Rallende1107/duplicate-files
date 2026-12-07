"""Ajustes en ajustes.json (REQ-004): nada de lo guardado puede romper el arranque."""

from core import ajustes, hashes


def test_guardar_y_leer(tmp_path):
    carpeta = tmp_path / "no-existe-aun"
    assert ajustes.leer(carpeta) == {}
    ajustes.guardar({"metodo": "SHA-256", "otra": [1, "ñ"]}, carpeta)
    assert ajustes.leer(carpeta) == {"metodo": "SHA-256", "otra": [1, "ñ"]}


def test_archivo_roto_da_los_valores_por_defecto(tmp_path):
    for contenido in ("{no es json", "[1, 2]", ""):
        (tmp_path / ajustes.ARCHIVO).write_text(contenido, encoding="utf-8")
        assert ajustes.leer(tmp_path) == {}


def test_metodo_desconocido_cae_a_md5(tmp_path):
    ajustes.guardar({"metodo": "ROT13"}, tmp_path)
    assert hashes.normalizar(ajustes.leer(tmp_path).get("metodo")) == "MD5"
    assert hashes.normalizar(None) == "MD5"
    assert hashes.normalizar("SHA-1") == "SHA-1"


def test_no_poder_escribir_no_rompe(tmp_path):
    estorbo = tmp_path / "es-un-archivo"
    estorbo.write_text("x", encoding="utf-8")
    ajustes.guardar({"metodo": "MD5"}, estorbo)        # la carpeta no se puede crear
    assert ajustes.leer(estorbo) == {}


def test_la_carpeta_de_datos_sale_de_appdata(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    assert ajustes.carpeta_de_datos() == tmp_path / "Duplicate Files 3"
