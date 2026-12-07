# Duplicate Files

Buscador de archivos duplicados para Windows. Implementa la especificacion de Duplicate
Cleaner Pro 5.28 (`../01_fuente/SPEC.md`). Specs y plan: `../08_requerimientos/`.

## Uso (desarrollo)

    py -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
    .\.venv\Scripts\python.exe main.py
    .\.venv\Scripts\python.exe -m pytest
    demos\ver.bat 10

## Estado actual (2026-12-06)

| Que | Valor |
|-----|-------|
| Version | 3.0.0.dev0 |
| Hecho | REQ-001: ventana vacia, tests, demos. REQ-002: tema claro de DCP y componentes comunes |
| Tests | 5/5 |
| Demos | 10 ventana vacia, 11 galeria de componentes |

Iconos de `assets/iconos/`: `fingerprint`, `check`, `info` y `play` son de Lucide (licencia
ISC, `assets/iconos/LICENSE-lucide.txt`); el resto son propios.
