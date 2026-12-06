# REQ-030 — Modo Regular: Contenido Similar

| Campo | Valor |
|-------|-------|
| **ID** | REQ-030 |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Caso de uso base** | CU02 Criterios de análisis |
| **Pantalla / módulo afectado** | `gui/pantallas/criterios.py`, `core/similar.py` (nuevo) |
| **Captura de referencia** | `SPEC.md` §4.2 ("Contenido Similar — No explorado"), §4.1 (asistente "Find PDFs similar"); `screenshots/02-criterios.png`. Opciones: **sin captura** |
| **Estándar** | Spec-Driven Development (SDD) |
| **Estado** | DRAFT — faltan capturas |
| **Prioridad** | Baja |
| **Tipo** | función nueva |
| **Origen** | indicación del usuario 2026-12-06 (plan DC-05) |
| **Depende de** | REQ-010 |

---

## 1. Contexto
Segunda de las tres opciones del Modo Regular: "Coincidencia por contenido similar". La SPEC
no la seleccionó, así que no se conocen sus controles.

## 2. Problemas
### PROB-01 — No existe
`core/engine.py:437` (`buscar_regular`) solo compara por igualdad.
### PROB-02 — Fuente insuficiente
Faltan los controles que aparecen al elegir la opción.

## 3. Definición funcional
### CAMBIO-01 — Opción
Tercer radio del Modo Regular, entre "Contenido exacto" e "Ignorar contenido", como en DCP.
### CAMBIO-02 — Controles y algoritmo
Según D-01 y D-02.
### Casos borde
Archivos binarios grandes: límite de tamaño (D-03). Columna "Similitud" en la lista (REQ-016).

## 4. Diseño técnico
### 4.1 `core/similar.py`
Se define al cerrar D-02.
### 4.2 Contratos
`ui.json`: claves nuevas.
### 4.3 Cache
Las huellas de similitud, si se guardan, van en tabla propia versionada.
### 4.4 Sin cambios
Contenido exacto; motor de imagen.

## 5. Decisiones
| ID | Decisión | Resolución |
|----|----------|------------|
| D-01 | Controles de la opción | ABIERTA — **necesita captura** de Criterios con "Contenido Similar" elegido |
| D-02 | Algoritmo | ABIERTA — propuesta a confirmar con la captura: para texto y documentos, extraer el texto y comparar por porcentaje de coincidencia (umbral configurable); para el resto, coincidencia por bloques |
| D-03 | Tipos soportados y límite de tamaño | ABIERTA — propuesta: texto plano, PDF y Office con texto extraíble; límite 50 MB por archivo |

## 6. Plan de pruebas (automatizadas)
Se define al cerrar D-02. Mínimo: dos textos con una línea cambiada forman grupo al 90 % y no
al 100 %; dos textos distintos no.

## 7. Validación manual (demo)
| # | Comando / paso | Esperado |
|---|----------------|----------|
| 1 | `demos\ver.bat 14`, elegir "Contenido Similar" | Controles como en la captura que se aporte |

## 8. Notas de versión
Búsqueda por contenido similar.
