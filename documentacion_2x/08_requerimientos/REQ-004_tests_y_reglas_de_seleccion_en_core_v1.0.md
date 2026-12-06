# REQ-004 — Suite de tests y reglas de selección en `core/`

| Campo | Valor |
|-------|-------|
| **ID** | REQ-004 |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Caso de uso base** | Transversal (deuda de REQ-001/002/003) |
| **Pantalla / módulo afectado** | `core/`, `imgdupe.py`, `gui/app.py`, `tests/` (nuevo) |
| **Captura de referencia** | No aplica |
| **Estándar** | Spec-Driven Development (SDD) |
| **Estado** | **RETIRADA** (usuario 2026-12-06: "no se mantiene el código viejo, eso ya es legacy"). Se implementó sobre 2.x pero no se commiteó; el trabajo quedó en un `git stash` del repo `codigo_fuente` y la rama se borró |
| **Prioridad** | Alta — sin tests ningún REQ puede cerrarse con `N/N` |
| **Tipo** | refactor sin cambio funcional + pruebas |
| **Origen** | `CLAUDE.md` §14 brechas 1 y 2; plan v2.0 fase F0 |
| **Depende de** | — |

---

## 1. Contexto
No existe ningún test. Las reglas que deciden qué archivo se marca o se conserva viven en la
interfaz, así que no se pueden probar sin abrir una ventana, y se perderían al reescribir la
interfaz (REQ-006).

## 2. Problemas (verificados en código)
### PROB-01 — Sin suite
No hay carpeta `tests/` ni archivo `test_*.py` en `codigo_fuente/`.
### PROB-02 — Reglas de negocio en la GUI
`gui/app.py:1939` (`_regla_claves`), `:1973` (`_elegir_por_reglas`), `:2109`
(`_marcar_por_grupo`), `:2054` (`_es_protegido`), más `_proteger`, `_sanear_marcas`,
`_marcar_por_texto`, `_marcar_por_carpeta`, `_invertir_marcas`.
### PROB-03 — Capas sin candado
`gui/app.py:46` importa nombre y versión desde `main.py`; nada impide que `core/` importe tkinter.

## 3. Definición funcional
### CAMBIO-01 — `core/seleccion.py`
Funciones puras, sin tkinter, que reciben grupos, marcas actuales, carpetas protegidas y
opciones, y devuelven el nuevo conjunto de marcas: reglas de preferencia, alcance, marcar por
texto, por carpeta, invertir, protección de grupo, saneado. **El comportamiento no cambia.**
### CAMBIO-02 — La GUI delega
`gui/app.py` llama a `core/seleccion.py`; quedan en la GUI solo las variables de los controles
y el pintado.
### CAMBIO-03 — Suite pytest
`tests/` con unitarias, integración sobre carpeta temporal y humo de GUI.
### CAMBIO-04 — Test de arquitectura
`tests/test_arquitectura.py` falla si `imgdupe.py` importa `core`/`gui`/tkinter, o si `core/`
importa `gui`/tkinter/customtkinter.
### CAMBIO-05 — Nombre y versión
`__app_name__` y `__version__` pasan a un módulo sin efectos (`version.py`); `main.py`,
`gui/` y `DuplicateFiles.spec` los leen de ahí.

## 4. Diseño técnico
### 4.1 Orden de trabajo
Primero los tests sobre el comportamiento actual (llamando a la lógica tal como está), después
el traslado a `core/`, y la suite debe seguir en verde sin tocar los tests.
### 4.2 Contratos
Sin cambio. Los tests fijan `_undo_*.json` (ida y vuelta) y la tolerancia de `ui.json`.
### 4.3 Cache
Sin cambio. Los tests usan un caché en carpeta temporal, nunca `~\.imgdupe`.
### 4.4 Sin cambios
Aspecto y comportamiento de todas las pantallas. Motor de búsqueda.

## 5. Decisiones
| ID | Decisión | Resolución |
|----|----------|------------|
| D-01 | ¿`pytest` y `pytest-cov` como dependencias de desarrollo en un `requirements-dev.txt`? | **CERRADA** (usuario 2026-12-06): sí |
| D-02 | Cobertura mínima | **CERRADA** (usuario 2026-12-06): 70 % sobre `imgdupe.py` y `core/` |
| D-03 | ¿Corregir en este REQ el borrado definitivo cuando falta `send2trash` (`core/engine.py:652`)? | **CERRADA** (usuario 2026-12-06): no; REQ-022 lo cubre. Aquí un test que documenta el comportamiento actual |
| D-04 | CAMBIO-05 (mover nombre y versión a `version.py`) | **CERRADA** (Claude 2026-12-06, por la regla 11 "nada de sobreingeniería"): **recortado**. `main.py` no tiene efectos al importarse y `CLAUDE.md` §0 fija la versión ahí; el test de arquitectura admite `main` |

## Resultado (2026-12-06)

- `core/seleccion.py` (nuevo): `es_protegido`, `elegir_conservado`, `sanear`, `marcar_grupo`,
  `marcar_por_grupo`, `marcar_por_texto`, `marcar_por_carpeta`, `invertir`.
- `gui/app.py`: delega en `core.seleccion`; se eliminaron `_regla_claves`, `_elegir_por_reglas`
  y `_proteger`. Sin cambio de comportamiento.
- `tests/`: `test_seleccion.py` (27), `test_engine.py` (30), `test_cli_y_media.py` (9),
  `test_arquitectura.py` (2). **68/68**. Audio y vídeo corrieron (FFmpeg disponible).
- Cobertura: `core/seleccion.py` 98 %, `core/engine.py` 88 %, `imgdupe.py` 79 %,
  `core/media.py` 76 %; total **84 %** (umbral 70 %).
- Humo de GUI: `demos/demo.py 0`, `1` y `3` con `--foto --cerrar` terminan en 0; la demo 3
  ejercita además invertir, deshacer, por texto, por grupo y desmarcar.
- `pytest.ini`, `requirements-dev.txt`, `.coverage` en `.gitignore`.
- No se recompiló el `.exe` (sin cambio funcional).

## 6. Plan de pruebas (automatizadas)
- **Unit `tests/test_seleccion.py`**: cada regla y su contraria; dos reglas en orden; empate
  resuelto por la preferencia; regla de texto vacía se ignora; grupo con archivo protegido;
  alcance "todos"; "dejar marcas existentes"; protección de grupo desmarca uno; invertir;
  por texto; por carpeta.
- **Unit `tests/test_imgdupe.py`**: `pick_keeper` por cada modo; hashes estables para una
  imagen fija; `Cache` devuelve `None` si cambia tamaño o fecha.
- **Integración `tests/test_engine.py`**: carpeta temporal con duplicado exacto, recomprimido,
  reducido y variante sutil → grupos esperados por nivel; `buscar_regular` por cada método;
  `mover` + `deshacer` y `renombrar` + `deshacer` dejan todo como estaba; `exportar_csv`.
- **Arquitectura `tests/test_arquitectura.py`**: imports prohibidos.
- **Humo de GUI**: `demos/demo.py 0`, `1` y `3` con `--foto --cerrar` terminan en 0.

## 7. Validación manual (demo)
| # | Comando / paso | Esperado |
|---|----------------|----------|
| 1 | `demos\ver.bat 3`, repetir los pasos de REQ-003 §7 | Mismo resultado que antes del traslado |
| 2 | `.\.venv\Scripts\python.exe -m pytest` | Todo en verde, cobertura ≥ 70 % |

## 8. Notas de versión
Sin cambios visibles. `README.md` del repo gana la tabla "Estado actual" con el conteo de tests.
