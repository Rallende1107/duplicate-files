# REQ-009 — Inicio: identidad, nuevo análisis, asistentes y guardar/cargar análisis

| Campo | Valor |
|-------|-------|
| **ID** | REQ-009 |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Caso de uso base** | CU01 Inicio (sin escribir) |
| **Pantalla / módulo afectado** | `gui/pantallas/inicio.py`, `core/analisis_guardado.py` (nuevo) |
| **Captura de referencia** | `SPEC.md` §4.1; `screenshots/01-inicio.png` |
| **Estándar** | Spec-Driven Development (SDD) |
| **Estado** | DRAFT |
| **Prioridad** | Media |
| **Tipo** | paridad visual + función nueva |
| **Origen** | plan v2.0 fase F2 |
| **Depende de** | REQ-007, REQ-008 |

---

## 1. Contexto
DCP: dos columnas separadas por una línea `#4682B4`; identidad a la izquierda y cuatro bloques
a la derecha.

## 2. Problemas (verificados en código)
### PROB-01 — Dos bloques de cuatro
`gui/app.py:281` ("Nueva busqueda") y `:290` ("Asistente"). Faltan "Cargar y guardar
análisis" y "Carpetas virtuales".
### PROB-02 — Asistentes
`:247`: 7 perfiles propios. DCP instala 13 (SPEC §4.1).
### PROB-03 — Columna de identidad
`:261`–`:268`: emoji, nombre y versión. Faltan Ayuda y "Ver archivo de eventos (log)".

## 3. Definición funcional
### CAMBIO-01 — Columna izquierda
Logotipo propio, "Versión X.Y.Z", botón Ayuda (abre `LEEME.md`/README), botón "Ver archivo de
eventos (log)" (REQ-026).
### CAMBIO-02 — Nuevo análisis
Botón "Nuevo análisis" + casilla "Configuración de análisis predeterminada" (marcada: además
de borrar ubicaciones y resultados, devuelve los criterios a sus valores por defecto).
### CAMBIO-03 — Asistentes
Desplegable + "OK". Lista según D-01. Aplicar un asistente precarga los criterios y lleva a
Ubicación de búsqueda (comportamiento actual, `:319`).
### CAMBIO-04 — Cargar y guardar análisis
Desplegable de análisis guardados · "Cargar análisis" · "Guardar análisis" · "Eliminar".
Guardar escribe criterios, rutas, grupos, marcas y carpetas protegidas. Al cargar, los
archivos que ya no existen se quitan y se informa cuántos.
### Casos borde
Cargar un análisis de otro modo cambia el modo activo. Guardar sin resultado: botón
deshabilitado. Archivo guardado ilegible: mensaje y la lista no cambia.

## 4. Diseño técnico
### 4.1 `core/analisis_guardado.py`
`guardar(nombre, cfg, resultado, marcas, protegidas)` y `cargar(nombre)`.
### 4.2 Contratos
**Nuevo:** `%APPDATA%\Duplicate Files\analisis\<nombre>.json`, con número de versión de
formato. Se documenta en `03_contratos/contratos_v1.1.md`.
### 4.3 Cache
Sin cambio.
### 4.4 Sin cambios
Motor de búsqueda.

## 5. Decisiones
| ID | Decisión | Resolución |
|----|----------|------------|
| D-01 | Lista de asistentes: ¿los 7 propios, o equivalentes de los 13 de DCP que el motor puede cumplir? | ABIERTA — propuesta: los de DCP que tienen equivalente (exactos, exactos en carpetas distintas, rápidos, imagen exacta, imagen simple, pares de imágenes, vídeo por pista de audio, vídeo por fotogramas) más los propios que no estén cubiertos. La SPEC no vio el desplegable, solo los nombres de archivo |
| D-02 | "Mostrar los resultados de la última búsqueda al iniciar" (SPEC §4.9) usa este mismo guardado | ABIERTA — propuesta: sí, como análisis reservado `_ultimo` |
| D-03 | Registro, idioma, insignia de licencia, Carpetas virtuales, "CSV Importar" | **CERRADA** (usuario 2026-12-06): entran, cada uno en su REQ — registro y licencia REQ-034, idioma REQ-033, carpetas virtuales REQ-028, importar CSV REQ-031. Esta pantalla reserva su lugar |

## 6. Plan de pruebas (automatizadas)
- **Unit `tests/test_analisis_guardado.py`**: guardar y cargar devuelve lo mismo; archivo
  faltante se descarta del grupo; grupo que queda con un solo archivo se elimina; versión de
  formato desconocida se rechaza con error claro.
- **Unit**: cada asistente deja los criterios esperados.
- **Humo de GUI**: `demos/demo.py 13 --foto --cerrar`.

## 7. Validación manual (demo)
| # | Comando / paso | Esperado |
|---|----------------|----------|
| 1 | `demos\ver.bat 13` junto a `01-inicio.png` | Misma disposición de columnas y bloques |
| 2 | Analizar, "Guardar análisis", cerrar, abrir, "Cargar análisis" | Mismos grupos y marcas |
| 3 | "Nuevo análisis" con la casilla marcada | Rutas y resultados vacíos, criterios por defecto |

## 8. Notas de versión
Se pueden guardar y recuperar análisis.
