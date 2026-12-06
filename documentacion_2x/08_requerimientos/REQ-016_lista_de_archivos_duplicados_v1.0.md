# REQ-016 — Archivos duplicados: lista, marcas, bandas por grupo, vistas y barra superior

| Campo | Valor |
|-------|-------|
| **ID** | REQ-016 |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Caso de uso base** | CU05 Archivos duplicados (sin escribir) |
| **Pantalla / módulo afectado** | `gui/pantallas/duplicados.py`, `gui/estado.py` |
| **Captura de referencia** | `SPEC.md` §4.5, §5.1, §12.3; `screenshots/08-archivos-duplicados.png`, `08b-archivos-menu-vista.png`, `13-prueba-archivos-duplicados.png`, `13d-prueba-seleccion-por-grupo.png` |
| **Estándar** | Spec-Driven Development (SDD) |
| **Estado** | DRAFT |
| **Prioridad** | Alta — es la pantalla donde se trabaja |
| **Tipo** | paridad visual |
| **Origen** | plan v2.0 fase F4 |
| **Depende de** | REQ-004, REQ-007, REQ-008 |

---

## 1. Contexto
DCP muestra una lista plana: una fila por archivo, grupos alternados en blanco y `#ADD8E6`
separados por una línea negra de 1 px.

## 2. Problemas (verificados en código)
### PROB-01 — Árbol por grupo
`gui/app.py:1601` y `:2006` (`_pintar_resultados`): `ttk.Treeview` con una fila padre por
grupo y los archivos como hijos; 5 columnas.
### PROB-02 — Marca como texto
`gui/app.py:2065` (`_refrescar_fila`): la casilla es un carácter; no hay cursiva tachada ni
candado como icono.
### PROB-03 — Sin menú Vista ni vista de miniaturas
SPEC §5.1.

## 3. Definición funcional
### CAMBIO-01 — Barra superior
Rótulo "Archivos duplicados" (`#4682B4`) · botón "Asistente de Selección" (conmutador, activo
`#FFFFBB`) · tres botones de modo de lista · "Vista ▾" · "Filtros ▾" (REQ-017) · mensaje de
estado: "No hay archivos marcados para eliminar." o "N archivo(s) marcado(s) (tamaño)" ·
botón "Deshacer la última operación de selección" cuando la hay (ya existe, `:1994`).
### CAMBIO-02 — Filas
Lista plana, 22 px por fila. Primera celda: casilla; si el archivo está en carpeta protegida,
candado rojo `#CD5C5C` y no se puede marcar. Luego icono de tipo y nombre; icono de carpeta y
ruta. Fila marcada: aspa negra ✕ en vez de casilla, nombre y ruta en *cursiva tachada*. Fila
seleccionada: `#FFFFBB`.
### CAMBIO-03 — Grupos
Fondo alterno por grupo y línea negra de 1 px entre grupos.
### CAMBIO-04 — Columnas
"Nombre de archivo" y "Ruta" primero; el resto según D-01. Ordenar por cabecera mantiene los
grupos juntos (ordena los grupos por el valor de su primera fila y las filas dentro del grupo).
### CAMBIO-05 — Menú Vista
Vista de detalles (marcada) · Vista de miniaturas · — · Sombreado alterno de filas ·
Sombreado alterno de grupos (marcada).
### CAMBIO-06 — Rendimiento
La lista usa un modelo virtual: 100.000 filas se muestran sin congelar la ventana.
### Casos borde
Sin resultados: la pestaña no existe (REQ-008). Grupo que queda con un archivo tras quitar
filas: sale de la lista si la opción de huérfanos está activa (REQ-026). Clic en la casilla
con "dejar siempre 1 por grupo" activo: no deja marcar el último (regla en `core/seleccion.py`).

## 4. Diseño técnico
### 4.1 Modelo
Con PySide6: `QAbstractTableModel` sobre el resultado de `estado.py` y un delegado que pinta
casilla/aspa/candado, tachado y fondo de grupo. Las marcas viven en `estado.py`; la lista,
Carpetas Duplicadas y Eliminar las leen de ahí.
### 4.2 Contratos
`ui.json`: vista, sombreados, columnas visibles y anchos. Aditivo.
### 4.3 Cache
Sin cambio.
### 4.4 Sin cambios
Reglas de marcado (`core/seleccion.py`). Panel acoplado del Asistente (REQ-001) se rehace con
el divisor de la librería nueva conservando el comportamiento.

## 5. Decisiones
| ID | Decisión | Resolución |
|----|----------|------------|
| D-01 | Columnas más allá de "Ruta" (SPEC §11: no vistas) | ABIERTA — propuesta: Tamaño, Fecha de modificación, Fecha de creación, Tipo, Grupo, Dimensiones (imagen/vídeo), Duración (audio/vídeo), Similitud, Hash; elegibles con clic derecho en la cabecera |
| D-02 | Los tres botones de modo de lista (SPEC: solo se vio el primero) | ABIERTA — propuesta: detalle · detalle compacto sin ruta · miniaturas |
| D-03 | Vista de miniaturas (no explorada) | ABIERTA — propuesta: cuadrícula por grupo con miniatura, nombre y casilla; solo imágenes y vídeo tienen miniatura, el resto icono de tipo |
| D-04 | Icono por tipo de archivo | ABIERTA — propuesta: el icono que Windows asocia a la extensión |

## 6. Plan de pruebas (automatizadas)
- **Unit `tests/test_modelo_lista.py`**: orden por columna mantiene grupos; fondo alterno
  cambia en cada grupo; fila protegida no admite marca; mensaje de estado con 0 y N marcas.
- **Rendimiento**: armar el modelo con 100.000 filas en menos de 2 s.
- **Humo de GUI**: `demos/demo.py 17 --foto --cerrar`.

## 7. Validación manual (demo)
| # | Comando / paso | Esperado |
|---|----------------|----------|
| 1 | `demos\ver.bat 17` junto a `13-prueba-archivos-duplicados.png` | Filas planas, bandas, línea entre grupos |
| 2 | Marcar una fila | Aspa y cursiva tachada; mensaje con recuento y tamaño |
| 3 | Vista ▾ → Vista de miniaturas | Cuadrícula por grupo |

## 8. Notas de versión
Lista de resultados nueva, con vista de miniaturas.
