# REQ-013 — Ubicación de búsqueda: árbol de carpetas y tabla de rutas por unidad

| Campo | Valor |
|-------|-------|
| **ID** | REQ-013 |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Caso de uso base** | CU03 Ubicación de búsqueda (sin escribir) |
| **Pantalla / módulo afectado** | `gui/pantallas/ubicacion.py`, `core/rutas.py` (nuevo), `core/engine.py` |
| **Captura de referencia** | `SPEC.md` §4.3, §12.1; `screenshots/06-ubicacion.png`, `06b`, `06c`, `06d` |
| **Estándar** | Spec-Driven Development (SDD) |
| **Estado** | DRAFT |
| **Prioridad** | Alta — sin rutas no hay análisis |
| **Tipo** | paridad visual + función nueva |
| **Origen** | plan v2.0 fase F3 |
| **Depende de** | REQ-007, REQ-008 |

---

## 1. Contexto
DCP: dos paneles con divisor arrastrable y dos botones circulares (→ añadir, ← quitar).

## 2. Problemas (verificados en código)
### PROB-01 — Sin árbol de carpetas
`gui/app.py:580` (`_armar_ubicacion`): las rutas se agregan por diálogo o arrastrando.
### PROB-02 — Tabla de texto
`gui/app.py:597`: 4 columnas en un `ttk.Treeview`; los valores se cambian por menú
(`:800`, `_menu_rutas`). Sin grupos por unidad, sin "Estado" incluido/excluido, sin "Buscar
duplicados" ni "Mostrar archivos".

## 3. Definición funcional
### CAMBIO-01 — Carpetas disponibles (izquierda, ~415 px)
Campo de texto (Enter despliega el árbol hasta esa ruta y la resalta), árbol de carpetas con
carga perezosa, casilla "Mostrar ocultos", botón "Actualizar carpetas".
### CAMBIO-02 — Rutas de búsqueda (derecha)
Tabla agrupada por unidad; cabecera de grupo con icono, nombre, barra de ocupación y "tamaño
(N % espacio libre)". Columnas con botón conmutador por fila:
| Columna | Valores | Efecto |
|---------|---------|--------|
| Rutas de búsqueda | icono (carpeta, con candado, aviso si no existe) + ruta | — |
| Estado | ✓ Incluido(s) / ✕ Excluido(s) | La excluida se deja fuera del análisis aunque esté dentro de otra incluida; texto gris y oculta los otros conmutadores; al reincluir recupera sus valores |
| Protegido | Sí (candado rojo) / No | Sus archivos no se pueden marcar |
| Analizar subcarpetas | Sí / No | — |
| Buscar duplicados | según D-01 | — |
| Mostrar archivos | según D-01 | — |
### CAMBIO-03 — Barra inferior
"Eliminar esta carpeta de la lista" (deshabilitado sin selección) · "Eliminar todo de la
lista" · "Actualizar lista" · casilla "Agrupar unidades" (marcada) · contador de carpetas
incluidas.
### CAMBIO-04 — Se conserva
Arrastrar carpetas desde el Explorador (mejora propia).
### Casos borde
Ruta repetida: no se duplica, se resalta la existente. Ruta dentro de otra ya añadida: se
admite (sirve para excluir o proteger una subcarpeta). Unidad desconectada: icono de aviso y
Buscando lo informa. Carpeta sin permiso en el árbol: se muestra sin hijos.

## 4. Diseño técnico
### 4.1 `core/rutas.py`
Modelo `RutaBusqueda(ruta, incluida, protegida, subcarpetas, buscar_duplicados, mostrar_archivos)`
y la función que decide, para un archivo, qué ruta lo gobierna (la más específica). La usa el
motor al recorrer y `core/seleccion.py` para la protección.
### 4.2 Contratos
`ui.json`: la lista de rutas gana campos; una entrada antigua sin ellos toma los valores por
defecto (incluida, no protegida, con subcarpetas).
### 4.3 Cache
Sin cambio.
### 4.4 Sin cambios
Opciones avanzadas (REQ-014).

## 5. Decisiones
| ID | Decisión | Resolución |
|----|----------|------------|
| D-01 | "Buscar duplicados" (con desplegable ▾) y "Mostrar archivos": la SPEC solo vio "Sí" y "No", sin efecto observado | ABIERTA — propuesta: "Buscar duplicados" Sí/No = si los archivos de esa ruta pueden formar grupo entre sí o solo contra otras rutas; "Mostrar archivos" fuera hasta tener fuente |
| D-02 | Carpetas virtuales | **CERRADA** (usuario 2026-12-06): entran, en REQ-028 |
| D-03 | La protección hecha desde el menú contextual no aparece en esta tabla (SPEC §12.4) | ABIERTA — propuesta: igual que DCP aquí; la lista de carpetas protegidas se ve y edita según REQ-019 D-02 |

## 6. Plan de pruebas (automatizadas)
- **Unit `tests/test_rutas.py`**: ruta más específica gana; excluida dentro de incluida;
  protegida hereda a subcarpetas; sin subcarpetas; reincluir conserva valores; entrada antigua
  de `ui.json`.
- **Integración**: análisis con una subcarpeta excluida no lista sus archivos.
- **Humo de GUI**: `demos/demo.py 15 --foto --cerrar`.

## 7. Validación manual (demo)
| # | Comando / paso | Esperado |
|---|----------------|----------|
| 1 | `demos\ver.bat 15` junto a `06-ubicacion.png` | Dos paneles, tabla por unidad con barra |
| 2 | Escribir la ruta de la muestra y Enter; botón → | Árbol desplegado y fila nueva resaltada |
| 3 | Conmutar Estado | Fila gris, sin los otros conmutadores; el contador baja |

## 8. Notas de versión
Nueva pantalla de ubicación; se pueden excluir subcarpetas.
