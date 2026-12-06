# REQ-006 — Arquitectura de la interfaz: librería y paquete por pantalla

| Campo | Valor |
|-------|-------|
| **ID** | REQ-006 |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Caso de uso base** | Transversal |
| **Pantalla / módulo afectado** | `gui/` completo |
| **Captura de referencia** | `01_fuente/SPEC.md` §6 (componentes) |
| **Estándar** | Spec-Driven Development (SDD) |
| **Estado** | DRAFT (D-01 cerrada; quedan D-02…D-04) |
| **Prioridad** | Alta — condiciona todos los REQ de pantalla (007 a 026) |
| **Tipo** | refactor / migración |
| **Origen** | plan v2.0 fase F1; `CLAUDE.md` §14 D-04 (cerrada: dividir `gui/app.py`) |
| **Depende de** | REQ-004 |

---

## 1. Contexto
Toda la interfaz es una clase `App` de unas 3.800 líneas en `gui/app.py`. La SPEC describe una
aplicación WPF con controles que CustomTkinter y ttk no ofrecen.

## 2. Problemas (verificados en código)
### PROB-01 — Un archivo, una clase
`gui/app.py`: 8 pantallas armadas por métodos `_armar_*` de la misma clase (`:192`).
### PROB-02 — Controles que la SPEC pide y la librería actual no tiene
| SPEC | Control | Hoy |
|------|---------|-----|
| §4.5 | Fila con casilla o candado, icono de tipo, texto en cursiva tachada, fondo por grupo | `ttk.Treeview` con un solo estilo por fila y la casilla como carácter de texto (`:2065`) |
| §4.3 | Tabla agrupada por unidad con barra de ocupación y botones conmutadores por celda | `ttk.Treeview` de texto (`:597`) |
| §5.3 | Menú con iconos, submenús, casillas y rótulos en cursiva | `tk.Menu` de texto (`:2891`) |
| §5.1 | Vista de miniaturas | No existe |
| §4.5 | Paneles acoplables con divisor | Simulado con `tk.PanedWindow` (REQ-001) |
| §4.8 | Celda con barra de medida | Texto |

## 3. Definición funcional
### CAMBIO-01 — Librería
Según D-01. Con la propuesta (PySide6): `QMainWindow`, `QTabBar` propio para la banda de
pestañas, `QSplitter`, vistas modelo/vista (`QTreeView`/`QTableView` con delegados) y hojas de
estilo generadas desde `design-tokens.json`.
### CAMBIO-02 — Paquete por pantalla
```
gui/
  ventana.py            ventana principal y navegación (REQ-008)
  tema.py               tokens → estilos (REQ-007)
  componentes/          cabecera, botón, subpestaña, insignia, barra de medida…
  pantallas/            inicio.py, criterios.py, ubicacion.py, buscando.py,
                        duplicados.py, carpetas.py, eliminar.py, herramientas.py, opciones.py
  estado.py             estado compartido: resultado, marcas, protegidas, opciones
```
Ninguna pantalla importa a otra; se comunican por `estado.py`.
### CAMBIO-03 — Migración por pantalla
La interfaz vieja y la nueva conviven hasta que la última pantalla esté migrada. `main.py`
arranca la nueva cuando está completa; mientras, las demos abren pantallas nuevas sueltas.
### CAMBIO-04 — Hilos
El motor sigue en un hilo de trabajo; la interfaz recibe progreso por una cola o señal, nunca
se toca desde ese hilo.

## 4. Diseño técnico
### 4.1 `core/` no cambia
La interfaz nueva consume `core.engine` y `core.seleccion` (REQ-004) tal como están.
### 4.2 Contratos
`ui.json` se conserva con las mismas claves; lo que no aplique a la interfaz nueva se ignora.
### 4.3 Cache
Sin cambio.
### 4.4 Sin cambios
Motor, formatos en disco, consola `imgdupe.py`.

## 5. Decisiones
| ID | Decisión | Resolución |
|----|----------|------------|
| D-01 | Librería de interfaz | **CERRADA** (usuario 2026-12-06): **PySide6** |
| D-02 | Con PySide6, ¿arrastrar-soltar pasa a ser nativo de Qt y se retira `tkinterdnd2`? | ABIERTA — propuesta: sí |
| D-03 | ¿Se mantiene `gui/app.py` hasta el final o se borra pantalla a pantalla? | ABIERTA — propuesta: se mantiene íntegro hasta que arranque la ventana nueva; después se borra en un solo commit |
| D-04 | Tamaño del `.exe` con Qt | ABIERTA — informativo: se mide al compilar la primera pantalla y se reporta |

## 6. Plan de pruebas (automatizadas)
- **Arquitectura**: ninguna pantalla importa a otra; `gui/pantallas/*` no importa `imgdupe`
  directamente salvo tipos.
- **Unit `tests/test_estado.py`**: marcar, proteger y cambiar resultado notifican a los suscriptores.
- **Humo de GUI**: ventana vacía con la banda de pestañas abre y cierra con código 0.

## 7. Validación manual (demo)
| # | Comando / paso | Esperado |
|---|----------------|----------|
| 1 | `demos\ver.bat 10` | Ventana nueva vacía, se redimensiona y cierra sin errores |

## 8. Notas de versión
Sin cambios visibles por sí solo; habilita REQ-007 en adelante.
