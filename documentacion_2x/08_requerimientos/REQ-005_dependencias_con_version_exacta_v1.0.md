# REQ-005 — Dependencias con versión exacta

| Campo | Valor |
|-------|-------|
| **ID** | REQ-005 |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Caso de uso base** | Transversal |
| **Pantalla / módulo afectado** | `requirements.txt`, `.venv`, `DuplicateFiles.spec` |
| **Captura de referencia** | No aplica |
| **Estándar** | Spec-Driven Development (SDD) |
| **Estado** | DRAFT |
| **Prioridad** | Media — build reproducible antes de publicar |
| **Tipo** | build |
| **Origen** | `CLAUDE.md` §14 brecha 7 |
| **Depende de** | REQ-004 (dependencias de desarrollo), REQ-006 D-01 (librería de interfaz) |

---

## 1. Contexto
`requirements.txt` usa `>=`. La compilación del 2026-12-06 tomó numpy 2.5.5, imageio-ffmpeg
0.8.2 y tkinterdnd2 0.7.0 donde la anterior llevaba 2.4.6, 0.6.0 y 0.6.2, sin que nadie lo
decidiera.

## 2. Problemas
### PROB-01 — Versiones abiertas
`requirements.txt`: las seis dependencias con `>=`.
### PROB-02 — Entorno movido
`.venv` se movió de carpeta el 2026-12-06; `pip.exe` y `pyinstaller.exe` guardan la ruta vieja.

## 3. Definición funcional
### CAMBIO-01 — Versiones fijas
`requirements.txt` con `==` para ejecución; `requirements-dev.txt` para pytest y PyInstaller.
### CAMBIO-02 — Entorno recreado
Borrar y recrear `.venv` en `codigo_fuente/` desde esos archivos.
### CAMBIO-03 — Guía
`07_desarrollo/README.md`: cómo recrear el entorno y cómo actualizar una dependencia (cambia
el número, corre la suite, se anota en el commit).

## 4. Diseño técnico
### 4.1 Versiones de partida
Las instaladas hoy, que ya pasaron las demos. Si REQ-006 cambia la librería de interfaz, se
agregan ahí.
### 4.2 Contratos
Sin cambio.
### 4.3 Cache
Sin cambio. Riesgo a vigilar: una versión distinta de Pillow o numpy podría alterar hashes;
el test de hashes estables de REQ-004 lo detecta.
### 4.4 Sin cambios
Código del programa.

## 5. Decisiones
| ID | Decisión | Resolución |
|----|----------|------------|
| D-01 | ¿Fijar también las dependencias transitivas (archivo de bloqueo completo)? | ABIERTA — propuesta: sí, `pip freeze` a `requirements.lock` |

## 6. Plan de pruebas (automatizadas)
- Suite completa en verde con el entorno recreado.
- Humo de GUI: las demos existentes terminan en 0.

## 7. Validación manual (demo)
| # | Comando / paso | Esperado |
|---|----------------|----------|
| 1 | Recrear `.venv` y compilar | `.exe` generado; abre y analiza la carpeta de muestra |

## 8. Notas de versión
README: sección de instalación y compilación actualizada (hoy cita un comando distinto del `.spec`).
