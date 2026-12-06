# REQ-010 — Criterios de análisis: disposición, Modo Regular y métodos de hash

| Campo | Valor |
|-------|-------|
| **ID** | REQ-010 |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Caso de uso base** | CU02 Criterios de análisis (sin escribir) |
| **Pantalla / módulo afectado** | `gui/pantallas/criterios.py`, `core/engine.py` |
| **Captura de referencia** | `SPEC.md` §4.2; `screenshots/02-criterios.png`, `02b-criterios-regular-avanzada.png`, `02c-criterios-metodo-hash.png` |
| **Estándar** | Spec-Driven Development (SDD) |
| **Estado** | DRAFT |
| **Prioridad** | Media |
| **Tipo** | paridad visual + función nueva |
| **Origen** | plan v2.0 fase F2 |
| **Depende de** | REQ-007, REQ-008 |

---

## 1. Contexto
DCP: subpestañas de modo a la izquierda (activa con ✓ verde y fondo `#FFFFBB`), panel del modo
a la derecha, y abajo dos paneles lado a lado (REQ-011). El Modo Regular ofrece tres opciones
excluyentes y diez métodos de análisis.

## 2. Problemas (verificados en código)
### PROB-01 — Disposición
`gui/app.py:333` (`_armar_criterios`): los modos y sus opciones no siguen las tres zonas de DCP.
### PROB-02 — Opciones del Modo Regular
`gui/app.py:361`: dos opciones. Falta "Ignorar contenido" como opción propia y el expansor
"Configuración avanzada".
### PROB-03 — Métodos
`core/engine.py:418` (`METODOS_HASH`) y `gui/app.py:377`: 7 métodos, por defecto SHA-256. DCP:
Byte-to-Byte, MD5 (por defecto), SHA-1, SHA-256, SHA-384, SHA-512, Blake2b-256, Blake2b-512,
xxHash-64, CRC32.

## 3. Definición funcional
### CAMBIO-01 — Tres zonas
Columna de subpestañas (Modo Regular, Modo de imagen, Modo de audio, Modo de vídeo), panel del
modo, y los dos paneles inferiores.
### CAMBIO-02 — Opciones del Modo Regular
Radios con descripción: "Contenido exacto" (por defecto) · "Ignorar contenido" (compara solo
por los criterios de "Más opciones de búsqueda"; exige al menos uno marcado). La opción elegida
se resalta con `state.active`. "Contenido Similar" según D-01.
### CAMBIO-03 — Configuración avanzada
Expansor plegado bajo "Contenido exacto" con el desplegable "Método de análisis".
### CAMBIO-04 — Métodos
Completar la lista con los que falten de los diez de DCP. Los que ya existen conservan su
identificador interno.
### Casos borde
"Ignorar contenido" sin ningún criterio marcado: Buscando muestra el aviso de validación y no
arranca. Cambiar de método no invalida el caché de otros métodos.

## 4. Diseño técnico
### 4.1 `core/engine.py`
`METODOS_HASH` crece; Byte-to-Byte compara por bloques dentro de cada grupo de igual tamaño,
sin hash. xxHash-64 según D-03.
### 4.2 Contratos
`ui.json`: el método elegido ya se guarda; un valor desconocido cae al por defecto.
### 4.3 Cache
A verificar al implementar: si el caché de hashes del modo regular guarda el método junto al
valor. Si no, se versiona para que un hash MD5 no se lea como SHA-256.
### 4.4 Sin cambios
Motor de imagen, audio y vídeo.

## 5. Decisiones
| ID | Decisión | Resolución |
|----|----------|------------|
| D-01 | "Contenido Similar" (SPEC: no explorado) | **CERRADA** (usuario 2026-12-06): entra, en REQ-030. Aquí el radio se muestra deshabilitado hasta entonces |
| D-02 | Método por defecto | **CERRADA** (usuario 2026-12-06): MD5, como DCP (plan DC-07) |
| D-03 | xxHash-64 necesita la librería `xxhash` | ABIERTA — propuesta: agregarla fijada (REQ-005); si no se quiere la dependencia, se omite ese método |
| D-04 | ¿Se conservan los métodos propios que DCP no tiene? | ABIERTA — propuesta: sí, al final de la lista |

## 6. Plan de pruebas (automatizadas)
- **Unit**: cada método da el valor conocido para un archivo fijo; Byte-to-Byte agrupa iguales
  y separa dos archivos de igual tamaño y un byte distinto.
- **Integración**: `buscar_regular` con cada método da los mismos grupos sobre la carpeta de
  muestra; "Ignorar contenido" + mismo nombre agrupa archivos de contenido distinto.
- **Humo de GUI**: `demos/demo.py 14 --foto --cerrar`.

## 7. Validación manual (demo)
| # | Comando / paso | Esperado |
|---|----------------|----------|
| 1 | `demos\ver.bat 14` junto a `02-criterios.png` | Mismas zonas, subpestaña activa con ✓ |
| 2 | Abrir "Configuración avanzada" | Desplegable con los métodos, MD5 elegido |

## 8. Notas de versión
Más métodos de comparación; MD5 por defecto (si se cierra D-02 así).
