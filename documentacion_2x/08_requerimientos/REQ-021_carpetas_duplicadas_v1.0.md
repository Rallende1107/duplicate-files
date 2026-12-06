# REQ-021 — Carpetas Duplicadas

| Campo | Valor |
|-------|-------|
| **ID** | REQ-021 |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Caso de uso base** | CU06 Carpetas Duplicadas (sin escribir) |
| **Pantalla / módulo afectado** | `gui/pantallas/carpetas.py`, `core/carpetas.py` (nuevo) |
| **Captura de referencia** | `SPEC.md` §4.6, §12.3; `screenshots/09-carpetas-duplicadas.png`, `13e-prueba-carpetas-duplicadas.png` |
| **Estándar** | Spec-Driven Development (SDD) |
| **Estado** | DRAFT |
| **Prioridad** | Media |
| **Tipo** | función nueva |
| **Origen** | plan v2.0 fase F5 |
| **Depende de** | REQ-016, REQ-019 |

---

## 1. Contexto
DCP agrupa carpetas cuyo contenido completo está duplicado y permite marcarlas enteras. La
lista está vinculada a la de archivos: marcar una carpeta marca sus archivos.

## 2. Problemas (verificados en código)
### PROB-01 — No existe
Ni la pantalla ni el cálculo existen en `gui/app.py`, `core/` o `imgdupe.py`.

## 3. Definición funcional
### CAMBIO-01 — Cálculo
Tras el análisis de archivos (si "Buscar carpetas duplicadas" está marcada, REQ-015): dos
carpetas forman grupo según la definición de D-01. Fase propia en Buscando ("Comparando
duplicados – grupos de carpetas").
### CAMBIO-02 — Pantalla
- Barra: rótulo "Carpetas Duplicadas" · estado ("✕ No hay carpetas duplicadas marcadas." /
  "✕ N carpeta(s) duplicada(s) marcada(s). (M archivos – tamaño)") · actualizar.
- Línea ⓘ: la lista está vinculada a la de archivos duplicados.
- Izquierda: Asistente reducido — "Todas las carpetas menos una en cada grupo", regla "Nombre
  de ruta más larga de cada grupo", Restablecer, "Dejar marcas existentes sin cambios",
  "Seleccionar por grupo", "Seleccionar por patrón de texto", "Desmarcar todo", "Invertir
  marcas de selección".
- Centro: casilla "Marcar automáticamente carpetas con un clic" (marcada) · paginador arriba
  y abajo · árbol de grupos: "Grupo de carpeta N" + tamaño; debajo cada carpeta con
  casilla/aspa/candado, icono de unidad, icono de carpeta, ruta y tamaño.
- Derecha: "Información sobre la carpeta seleccionada" con tabla "Nombre de archivo / Tamaño".
- Barra de estado `#008B8B` (REQ-008).
### CAMBIO-03 — Vínculo con las marcas
Marcar una carpeta marca todos sus archivos en `estado.py`; desmarcar un archivo suelto en la
lista de archivos deja la carpeta sin aspa. Carpeta protegida: candado, no se puede marcar.
### Casos borde
No se pueden marcar todas las carpetas de un grupo si "dejar siempre 1 por grupo" está activo.
Carpetas anidadas duplicadas: se muestra el grupo del nivel más alto. Sin grupos: pestaña con
subtítulo "Ningún grupo".

## 4. Diseño técnico
### 4.1 `core/carpetas.py`
Función pura `agrupar(grupos_de_archivos, rutas) -> grupos_de_carpetas`, a partir de una firma
por carpeta (conjunto ordenado de identificadores de grupo de sus archivos).
### 4.2 Contratos
El análisis guardado (REQ-009) no guarda los grupos de carpetas: se recalculan al cargar.
### 4.3 Cache
Sin cambio.
### 4.4 Sin cambios
Motor de archivos.

## 5. Decisiones
| ID | Decisión | Resolución |
|----|----------|------------|
| D-01 | Definición de carpeta duplicada (la SPEC muestra el resultado, no la regla) | ABIERTA — propuesta: dos carpetas son duplicadas si todos los archivos de cada una, incluidas subcarpetas, tienen su duplicado en la otra y no sobra ninguno; los nombres de archivo no tienen que coincidir |
| D-02 | Rutas "en cursiva gris" de la captura (SPEC no explica) | ABIERTA — propuesta: subcarpetas contenidas en una carpeta ya listada en el grupo; se confirma con el usuario |
| D-03 | Paginador | ABIERTA — propuesta: 100 grupos por página |
| D-04 | Nota de advertencia del panel derecho y menú Filtros de esta pestaña (texto no transcrito / no explorado) | ABIERTA — propuesta: nota propia ("al marcar una carpeta se marcan todos sus archivos"); Filtros: marcadas / no marcadas / protegidas |

## 6. Plan de pruebas (automatizadas)
- **Unit `tests/test_carpetas.py`**: dos carpetas gemelas con subcarpetas forman un grupo;
  una con un archivo extra no; tres gemelas forman un grupo de tres; anidadas dan solo el
  nivel alto; marcar carpeta marca sus archivos; protegida no se marca.
- **Integración**: la estructura de la SPEC §12 (dos carpetas gemelas con `overlay` y
  `phone/overlay`) da 1 grupo de carpetas.
- **Humo de GUI**: `demos/demo.py 18 --foto --cerrar`.

## 7. Validación manual (demo)
| # | Comando / paso | Esperado |
|---|----------------|----------|
| 1 | `demos\ver.bat 18` junto a `09-carpetas-duplicadas.png` | Tres zonas, árbol de grupos, barra verde azulada |
| 2 | "Seleccionar por grupo" | Una carpeta por grupo con aspa y tachada; en Archivos duplicados sus archivos quedan marcados |

## 8. Notas de versión
Nueva pestaña Carpetas Duplicadas.
