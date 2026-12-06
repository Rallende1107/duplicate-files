# REQ-023 — Eliminar archivo: vincular archivos

| Campo | Valor |
|-------|-------|
| **ID** | REQ-023 |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Caso de uso base** | CU07 Eliminar archivo (sin escribir) |
| **Pantalla / módulo afectado** | `gui/pantallas/eliminar.py`, `core/engine.py` |
| **Captura de referencia** | `SPEC.md` §4.7; `screenshots/10d-eliminar-vincular.png` |
| **Estándar** | Spec-Driven Development (SDD) |
| **Estado** | DRAFT |
| **Prioridad** | Baja — función nueva, la más delicada del plan |
| **Tipo** | función nueva |
| **Origen** | plan v2.0 fase F6 |
| **Depende de** | REQ-022 |

---

## 1. Contexto
DCP reemplaza cada duplicado marcado por un vínculo al archivo que se conserva: acceso directo
de Windows, enlace simbólico (NTFS, requiere administrador) o enlace duro (NTFS, mismo
volumen). La SPEC no lo ejecutó.

## 2. Problemas (verificados en código)
### PROB-01 — No existe
No hay función de vínculo en `core/engine.py` ni subpestaña en `gui/app.py:3319`.

## 3. Definición funcional
### CAMBIO-01 — Subpestaña
Texto explicativo · casilla Protección · tres bloques con título, nota en cursiva y botón:
"Crear accesos directos de Windows" · "Crear enlaces simbólicos" · "Crear enlaces duros".
### CAMBIO-02 — Operación por archivo marcado
1. Elegir el destino del vínculo: el archivo no marcado de su grupo (si hay varios, D-01).
2. Enviar el duplicado a la Papelera.
3. Crear el vínculo en su lugar (acceso directo: mismo nombre + `.lnk`).
4. Anotar en el undo.
Si el paso 3 falla, el archivo se restaura desde el undo y la acción se detiene.
### CAMBIO-03 — Comprobaciones previas
Grupo sin archivo no marcado: se salta e informa. Enlace duro entre volúmenes distintos o
sistema de archivos que no es NTFS: el botón informa cuáles no se pueden y pide confirmar el
resto. Enlace simbólico sin privilegio: se informa cómo obtenerlo y no arranca.
### Casos borde
Tras crear enlaces duros, un nuevo análisis los vería como duplicados: se resuelve con
"Excluir archivos enlazados" (REQ-011 D-03).

## 4. Diseño técnico
### 4.1 `core/engine.py`
`vincular(victims, conservados, tipo, …)` en el punto único de acciones destructivas.
### 4.2 Contratos
`_undo_*.json`: hoy es una lista de `{"from","to"}`. Vincular necesita registrar además el
vínculo creado. Propuesta (D-02): entrada con clave extra `"link"`; `deshacer` de versiones
anteriores ignora claves que no conoce, y la versión nueva sigue leyendo los archivos viejos.
Se documenta en `03_contratos/contratos_v1.1.md`.
### 4.3 Cache
Sin cambio.
### 4.4 Sin cambios
Eliminar, mover, renombrar.

## 5. Decisiones
| ID | Decisión | Resolución |
|----|----------|------------|
| D-01 | Destino cuando el grupo tiene varios no marcados | ABIERTA — propuesta: el que elegirían las reglas del Asistente como "conservado" |
| D-02 | Formato del undo para vínculos | ABIERTA — propuesta: clave aditiva `"link"`; el archivo original se recupera de la Papelera a mano si el undo no puede (se informa) |
| D-03 | ¿Se hace este REQ? Es la única función que reemplaza archivos del usuario por otra cosa | **CERRADA** (usuario 2026-12-06): sí entra |
| D-04 | Mover a la Papelera antes de vincular (DCP no documenta si lo hace) | ABIERTA — propuesta: sí, por la política de datos |

## 6. Plan de pruebas (automatizadas)
Sobre carpetas temporales.
- **Integración `tests/test_vincular.py`**: enlace duro creado apunta al mismo contenido y el
  duplicado ya no ocupa espacio propio; volúmenes distintos se rechazan; grupo sin conservado
  se salta; fallo simulado en el paso 3 restaura el archivo; acceso directo `.lnk` creado;
  enlace simbólico se omite del test si el entorno no tiene privilegio (se reporta como omitido).
- **Humo de GUI**: `demos/demo.py 19 --foto --cerrar` en la subpestaña.

## 7. Validación manual (demo)
| # | Comando / paso | Esperado |
|---|----------------|----------|
| 1 | `demos\ver.bat 19` → Vincular, junto a `10d-eliminar-vincular.png` | Tres bloques con nota y botón |
| 2 | "Crear enlaces duros" sobre la muestra | Los archivos siguen abriendo; el espacio ocupado baja |

## 8. Notas de versión
Reemplazar duplicados por vínculos.
