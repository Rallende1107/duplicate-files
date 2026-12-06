# REQ-001 — Panel acoplado redimensionable en "Archivos duplicados"

| Campo | Valor |
|-------|-------|
| **ID** | REQ-001 |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Caso de uso base** | CU04 Archivos duplicados (sin escribir) |
| **Pantalla / módulo afectado** | Archivos duplicados — `gui/app.py` |
| **Captura de referencia** | `originall-lista de duplicados.png` (vista el 2026-12-06; hoy falta en `01_fuente/capturas_dcp/`) |
| **Estándar** | Spec-Driven Development (SDD) |
| **Estado** | IMPLEMENTADA (2026-12-06, `main` sin commit, tests 0/0) — **retroactivo** |
| **Prioridad** | Alta — el Asistente dejaba poco espacio para los nombres |
| **Tipo** | paridad visual |
| **Origen** | indicación del usuario 2026-12-06 |
| **Depende de** | — |

---

## 1. Contexto
El Asistente era un frame de ancho fijo (280) y la vista previa otro (290) a la derecha. No se
podían achicar ni cerrar. En DCP es un panel acoplado con tira de iconos y divisor.

## 2. Problemas
### PROB-01 — Asistente de ancho fijo
No se podía mover ni reducir; con nombres y rutas largos la lista quedaba sin espacio.
### PROB-02 — La ventana podía nacer más grande que la pantalla
Tamaño inicial 1280×860 y mínimo 1150×740 sin considerar el escalado de Windows.

## 3. Definición funcional
### CAMBIO-01 — Panel con divisor
`tk.PanedWindow` horizontal: panel | lista. Ancho mínimo del panel 150, de la lista 300.
### CAMBIO-02 — Tira de iconos y cierre
Tira izquierda con Asistente y Vista previa. Clic en el icono activo, en la `✕` o en el botón
"Asistente de Seleccion" de la barra superior oculta el panel; la lista ocupa todo.
### CAMBIO-03 — Secciones plegables
"Seleccionar por grupo" (abierta), "por patron de texto" y "por ubicacion" (cerradas).
### CAMBIO-04 — Estado recordado
Ancho, panel visible y secciones se guardan en `ui.json` y se restauran al abrir.
### CAMBIO-05 — Funciones nuevas
"Deshacer la ultima seleccion" y casilla "Dejar marcas existentes sin cambios".
### CAMBIO-06 — Ajustes de la vista
Contador de marcados en la barra superior; botones del pie compactos; barra horizontal en la
lista y columnas base más angostas; ventana inicial acotada a la pantalla.

## 4. Diseño técnico
### 4.1 `gui/app.py`
`_armar_resultados` (`:1445`), `_ui_cargar` (`:1717`), `_ui_guardar` (`:1740`), `_seccion`
(`:1748`), `_dock_mostrar` (`:1783`), `_dock_ocultar` (`:1806`), `_dock_al_soltar` (`:1823`),
`_deshacer_seleccion` (`:1994`), `_center` (`:145`).
### 4.2 Contratos
Nuevo `ui.json` (`03_contratos/contratos_v1.0.md` §2).
### 4.3 Cache
Sin cambio.
### 4.4 Sin cambios
`core/`, `imgdupe.py`, visor F4, acciones del pie.

## 5. Decisiones
| ID | Decisión | Resolución |
|----|----------|------------|
| D-01 | ¿La vista previa pasa de columna fija a contenido del panel? | **CERRADA** (usuario 2026-12-06, al aprobar el plan) |
| D-02 | ¿Agregar los otros iconos de la tira de DCP (audio/video, buscar, ayuda)? | ABIERTA — propuesta: después de tener captura de cada panel |

## 6. Plan de pruebas (automatizadas)
- **Unit / integración:** ninguna. Deuda: REQ-004.
- **Humo de GUI:** `demos/demo.py 0 --foto --cerrar` termina en 0 (corrido el 2026-12-06).

## 7. Validación manual (demo)
| # | Comando / paso | Esperado |
|---|----------------|----------|
| 1 | `demos\ver.bat 0`, arrastrar el divisor | El panel se achica hasta 150 y la lista crece |
| 2 | Clic en `✕`, luego en el icono de la tira | Se oculta y vuelve con el mismo ancho |
| 3 | Plegar secciones, cerrar y reabrir la demo | Se conserva ancho y secciones |
| 4 | Marcar por grupo → Desmarcar todo → Deshacer | Vuelven las marcas |

Pendiente del usuario: pasos 1 a 4, y probar con escalado de Windows al 175 %.

## 8. Notas de versión
Entra en 2.5.0. Falta reflejarlo en `codigo_fuente/README.md`.
