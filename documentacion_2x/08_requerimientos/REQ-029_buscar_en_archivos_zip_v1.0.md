# REQ-029 — Buscar dentro de archivos comprimidos

| Campo | Valor |
|-------|-------|
| **ID** | REQ-029 |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Caso de uso base** | CU03 Ubicación de búsqueda |
| **Pantalla / módulo afectado** | `gui/pantallas/ubicacion.py`, `core/comprimidos.py` (nuevo), `core/engine.py`, lista de resultados |
| **Captura de referencia** | `SPEC.md` §4.3 (Opciones avanzadas), §4.9 (umbral temporal), §5.2/§5.3 (entradas Zip); `screenshots/06-ubicacion.png`. Resultados con Zip: **sin captura** |
| **Estándar** | Spec-Driven Development (SDD) |
| **Estado** | DRAFT |
| **Prioridad** | Baja |
| **Tipo** | función nueva |
| **Origen** | indicación del usuario 2026-12-06 (plan DC-05) |
| **Depende de** | REQ-014, REQ-016, REQ-018, REQ-026 |

---

## 1. Contexto
DCP: "Buscar en archivos Zip (Tratar como carpetas)" con casillas por formato (.zip, .gz,
.rar, .bz2, .tgz, .7z, .tar, .jar), deshabilitadas mientras la principal esté desmarcada.
Opciones tiene "Umbral de espacio (MB) temporal para archivos Zip" (4.096). El menú contextual
tiene "Marcar todos los archivos que se encuentran en este archivo Zip" y "Filtrar por archivo
comprimido".

## 2. Problemas
### PROB-01 — No existe
El motor solo recorre el sistema de archivos (`core/engine.py:148`, `:437`).

## 3. Definición funcional
### CAMBIO-01 — Opción y formatos
Casilla principal (desmarcada) + una por formato.
### CAMBIO-02 — Análisis
Cada comprimido se recorre como una carpeta; sus entradas participan en el análisis con una
ruta `archivo.zip\ruta\interna`.
### CAMBIO-03 — Resultados
Las entradas internas se muestran en la lista; se habilitan "Marcar los de este archivo Zip" y
"Filtrar por archivo comprimido".
### CAMBIO-04 — Acciones
Según D-01.
### CAMBIO-05 — Umbral temporal
Opción en REQ-026: si extraer para calcular hashes superaría el umbral, el comprimido se salta
y se registra.
### Casos borde
Comprimido dañado o con contraseña: se registra y sigue. Comprimido dentro de comprimido: D-03.

## 4. Diseño técnico
### 4.1 `core/comprimidos.py`
`.zip`, `.jar`, `.tar`, `.gz`, `.tgz`, `.bz2` con stdlib (lectura por flujo, sin extraer a
disco para el hash). `.7z` y `.rar` según D-02.
### 4.2 Contratos
`ui.json`: claves nuevas. CSV: la ruta interna va en la columna `ruta` (aditivo).
### 4.3 Cache
Las entradas internas no se guardan en `cache.db` (propuesta) o se guardan con la clave del
comprimido; se decide al implementar y se declara.
### 4.4 Sin cambios
Archivos normales.

## 5. Decisiones
| ID | Decisión | Resolución |
|----|----------|------------|
| D-01 | ¿Se puede eliminar o mover una entrada dentro de un comprimido? (DCP: no observado) | ABIERTA — propuesta: no; las entradas internas se muestran con candado propio y solo sirven para decidir sobre archivos de fuera o sobre el comprimido entero. Reescribir un comprimido del usuario no es reversible |
| D-02 | `.7z` y `.rar` necesitan librerías (`py7zr`, `rarfile` + ejecutable externo) | ABIERTA — propuesta: `.7z` con `py7zr`; `.rar` solo si hay un `unrar` instalado, si no la casilla queda deshabilitada con explicación |
| D-03 | Comprimidos anidados | ABIERTA — propuesta: un nivel |

## 6. Plan de pruebas (automatizadas)
- **Integración `tests/test_comprimidos.py`**: un `.zip` y un `.tar.gz` generados con una copia
  de un archivo de fuera forman grupo; comprimido dañado se registra; umbral superado se salta;
  la entrada interna no es eliminable.
- **Humo de GUI**: `demos/demo.py 15 --foto --cerrar`.

## 7. Validación manual (demo)
| # | Comando / paso | Esperado |
|---|----------------|----------|
| 1 | `demos\ver.bat 15`, marcar la opción y analizar la muestra con un `.zip` | Aparecen filas con ruta dentro del `.zip` |

## 8. Notas de versión
Búsqueda dentro de archivos comprimidos.
