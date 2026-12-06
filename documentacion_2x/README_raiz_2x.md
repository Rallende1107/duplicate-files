# Duplicate Files — índice maestro

Buscador de archivos duplicados (regular, imagen, audio, video) con interfaz copiada de
Duplicate Cleaner Pro (DCP). Este folder es el **repositorio de documentación**; el código vive
en `codigo_fuente/` con su propio git. Método de trabajo: SDD, definido en `CLAUDE.md`.

## Estructura

| Carpeta | Contenido | Estado |
|---------|-----------|--------|
| `CLAUDE.md` | Esquema de trabajo SDD adaptado a este proyecto (reglas vinculantes para Claude) | Vigente |
| `01_fuente/` | Qué construir: `SPEC.md` (DCP 5.28), `design-tokens.json`, `screenshots/` (51 capturas) y `paridad_dcp_v2.0.md` | SPEC vigente; paridad v2.0 en borrador |
| `02_casos_de_uso/` | Una spec por pantalla o flujo (CU01…) | Vacía (se escriben en REQ-027) |
| `03_contratos/` | Formatos que persisten o salen del programa (`contratos_v1.0.md`) | Vigente |
| `07_desarrollo/` | Esquema SDD original, build, cómo correr demos | Vigente |
| `08_requerimientos/` | Specs REQ-001…027, plan maestro v2.0, índice y backlog | Vigente |
| `09_archivo/` | Material superado (`PLAN-v3.md`) | Histórico |
| `10_commits_mensaje/` | Un archivo por commit con su mensaje, sin firma | Vigente |
| `codigo_fuente/` | Repo de código (git propio, rama `main`, remoto `origin` en GitHub) | Vigente |

No existen `04_datos`, `05_integraciones` ni `06_formulario`: no aplican a una aplicación de
escritorio sin base de datos ni integraciones (ver `CLAUDE.md` §13).

## Jerarquía de fuentes de verdad

1. `01_fuente/` — SPEC de DCP, tokens, capturas y documento de paridad.
2. `03_contratos/` — formatos persistidos y CLI.
3. `08_requerimientos/REQ-*.md` — decisiones y alcance de cada cambio.
4. `02_casos_de_uso/CU*.md` — specs por pantalla.
5. Código en `codigo_fuente/`.

## Orden de lectura

1. `CLAUDE.md` — cómo se trabaja.
2. `01_fuente/SPEC.md` — cómo es DCP, pantalla por pantalla.
3. `01_fuente/paridad_dcp_v2.0.md` — qué se copia, qué no y qué REQ lo cubre.
4. `08_requerimientos/PLAN_paridad_dcp_v2.0.md` — fases y decisiones del plan.
5. `08_requerimientos/README.md` — índice de REQ, decisiones que bloquean y backlog.
6. `codigo_fuente/README.md` — estado real del programa.

## Versiones vigentes (2026-12-06)

| Artefacto | Versión |
|-----------|---------|
| Programa | 2.4.0 (`codigo_fuente/main.py`) |
| Fuente | SPEC de DCP 5.28.0.0 |
| Plan maestro | v2.0 |
| Contratos | v1.0 |
| Documento de paridad | v2.0 (borrador, sin aprobar) |
| Esquema SDD | 1.0-python |
