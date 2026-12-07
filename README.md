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
| Hecho | REQ-001: ventana vacia, tests, demos. REQ-002: tema claro de DCP y componentes comunes. REQ-003: banda de pestanas en sus dos formas. REQ-004: pagina Criterios (Modo Regular, contenido exacto, diez metodos de analisis; el metodo se recuerda) |
| Tests | 25/25 (cobertura de `core/` 100 %) |
| Demos | 10 ventana al arrancar, 11 galeria de componentes, 12 banda sin resultados, 13 banda con resultados, 14 Criterios |

Iconos de `assets/iconos/`: `fingerprint`, `check`, `info`, `play` y los ocho de pestana (`house`, `search`, `folder`, `files`, `folders`, `trash`, `briefcase-business`, `settings`) y los de Criterios (`camera`, `music`, `film`, `circle-chevron-down`, `circle-chevron-up`) son de Lucide (licencia
ISC, `assets/iconos/LICENSE-lucide.txt`); el resto son propios.
