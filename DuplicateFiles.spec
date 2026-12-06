# -*- mode: python ; coding: utf-8 -*-
import re
from PyInstaller.utils.hooks import collect_all
from PyInstaller.utils.win32.versioninfo import (
    VSVersionInfo, FixedFileInfo, StringFileInfo, StringTable, StringStruct,
    VarFileInfo, VarStruct)

# Nombre y version se definen SOLO en main.py; aca se usan para el nombre
# del .exe ("Duplicate Files 2.3.0.exe") y sus Propiedades
with open('main.py', encoding='utf-8') as f:
    _main = f.read()
NOMBRE = re.search(r'^__app_name__\s*=\s*"([^"]+)"', _main, re.M).group(1)
VERSION = re.search(r'^__version__\s*=\s*"([^"]+)"', _main, re.M).group(1)
EXE_NOMBRE = '%s %s' % (NOMBRE, VERSION)
_v = tuple(int(x) for x in VERSION.split('.')) + (0,) * (4 - len(VERSION.split('.')))
version_info = VSVersionInfo(
    ffi=FixedFileInfo(filevers=_v, prodvers=_v),
    kids=[
        StringFileInfo([StringTable('040A04B0', [
            StringStruct('ProductName', NOMBRE),
            StringStruct('FileDescription', NOMBRE),
            StringStruct('FileVersion', VERSION),
            StringStruct('ProductVersion', VERSION),
            StringStruct('OriginalFilename', EXE_NOMBRE + '.exe'),
        ])]),
        VarFileInfo([VarStruct('Translation', [0x040A, 1200])]),
    ])

# Icono: se cambia reemplazando assets/app.png (cuadrado, fondo transparente,
# ideal >= 256 px). En cada compilacion se regenera assets/app.ico desde el png:
# se recortan los bordes transparentes y se centra en un cuadrado.
from PIL import Image
_png = Image.open('assets/app.png').convert('RGBA')
_caja = _png.getchannel('A').point(lambda v: 255 if v > 20 else 0).getbbox()
_png = _png.crop(_caja)
_lado = max(_png.size)
_ico = Image.new('RGBA', (_lado, _lado), (0, 0, 0, 0))
_ico.paste(_png, ((_lado - _png.width) // 2, (_lado - _png.height) // 2))
_ico.save('assets/app.ico', sizes=[(16, 16), (24, 24), (32, 32), (48, 48),
                                   (64, 64), (128, 128), (256, 256)])

datas = [('assets/app.ico', 'assets')]   # icono de ventana (gui.app.APP_ICON)
binaries = []
hiddenimports = []
tmp_ret = collect_all('customtkinter')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('imageio_ffmpeg')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('tkinterdnd2')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name=EXE_NOMBRE,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    version=version_info,
    icon='assets/app.ico',          # icono del .exe en el Explorador
)
