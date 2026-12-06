# REQ-027 — Cierre del plan v2.0: documentación, versión, `.exe` y tag

| Campo | Valor |
|-------|-------|
| **ID** | REQ-027 |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Caso de uso base** | `PLAN_paridad_dcp_v2.0.md` §8 |
| **Pantalla / módulo afectado** | transversal: `main.py`, `DuplicateFiles.spec`, README, LEEME, `02_casos_de_uso/`, `03_contratos/` |
| **Captura de referencia** | Todas las de `01_fuente/screenshots/` (repaso final) |
| **Estándar** | Spec-Driven Development (SDD) |
| **Estado** | DRAFT |
| **Prioridad** | Media |
| **Tipo** | build + documentación |
| **Origen** | plan v2.0 fase F8 |
| **Depende de** | REQ-004 a REQ-026 en DONE (o declarados fuera) |

---

## 1. Contexto
Al terminar las fases quedan la interfaz vieja en el repo, documentación escrita antes de los
cambios y un `.exe` de la versión 2.4.0.

## 2. Problemas
### PROB-01 — Interfaz vieja
`gui/app.py` y `gui/theme.py` siguen en el repo hasta este REQ (REQ-006 D-03).
### PROB-02 — Documentación
`codigo_fuente/README.md` describe el programa anterior (`CLAUDE.md` §14 brecha 8).
`02_casos_de_uso/` solo tiene el README.
### PROB-03 — Dependencias que sobran
Si se adoptó PySide6: `customtkinter` y `tkinterdnd2` dejan de usarse.

## 3. Definición funcional
### CAMBIO-01 — Retirar la interfaz vieja
Borrar `gui/app.py`, `gui/theme.py` y las dependencias sin uso; el test de arquitectura
comprueba que nada las importa.
### CAMBIO-02 — Documentación
`codigo_fuente/README.md` (pantallas, atajos, build, tabla "Estado actual"), `LEEME.md`,
`02_casos_de_uso/CU01…CU09` (una por pestaña, derivadas de los REQ cerrados),
`03_contratos/contratos_v1.1.md` consolidado, `01_fuente/paridad_dcp_v2.0.md` con el estado
final por sección, índice de `08_requerimientos/` y `CLAUDE.md` §14.
### CAMBIO-03 — Repaso de paridad
Una demo por pantalla contra su captura; las diferencias que queden se anotan en el backlog
como ⚪ (aceptada) o 🟠 (REQ futuro).
### CAMBIO-04 — Versión y build
Bump de `__version__` (plan DC-01) en commit aparte · recompilar con
`.\.venv\Scripts\python.exe -m PyInstaller --noconfirm DuplicateFiles.spec` con la app
cerrada · tag `vX.Y.Z` sobre `main`.

## 4. Diseño técnico
### 4.1 `DuplicateFiles.spec`
Recursos nuevos (tema, iconos) y exclusión de módulos sin uso.
### 4.2 Contratos
Sin cambios nuevos; se verifica que un `ui.json`, un `_undo_*.json` y un `cache.db` escritos
por 2.4.0 funcionan con la versión final.
### 4.3 Cache
Sin cambio.
### 4.4 Sin cambios
Funcionalidad.

## 5. Decisiones
| ID | Decisión | Resolución |
|----|----------|------------|
| D-01 | Número de versión | **CERRADA** (usuario 2026-12-06): 3.0.0. Este REQ depende también de REQ-028…035 |
| D-02 | ¿Se conserva el `.exe` 2.4.0 en `dist/`? | ABIERTA — propuesta: sí, hasta que el usuario valide el nuevo |
| D-03 | ¿Remoto para el repo (`push`)? | ABIERTA — propuesta: decisión del usuario; hoy no hay remoto |

## 6. Plan de pruebas (automatizadas)
- Suite completa en verde, cobertura ≥ 70 % sobre `imgdupe.py` y `core/`.
- **Compatibilidad**: los tres archivos de ejemplo de 2.4.0 cargan.
- **Humo de GUI**: todas las demos con `--foto --cerrar` terminan en 0.
- **Humo del `.exe`**: arranca y cierra (se reporta si no se pudo recompilar).

## 7. Validación manual (demo)
| # | Comando / paso | Esperado |
|---|----------------|----------|
| 1 | Cada `demos\ver.bat N` junto a su captura | Paridad aceptada por el usuario pantalla por pantalla |
| 2 | Abrir el `.exe` nuevo sobre la carpeta de muestra y recorrer el flujo 1 de la SPEC §8 | Analiza, marca, mueve y deshace |

## 8. Notas de versión
Resumen de todo el plan para el README: interfaz nueva, pestañas nuevas, funciones nuevas,
qué se conservó y qué quedó fuera.
