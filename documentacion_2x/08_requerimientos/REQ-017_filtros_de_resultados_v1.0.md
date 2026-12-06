# REQ-017 — Archivos duplicados: menú Filtros

| Campo | Valor |
|-------|-------|
| **ID** | REQ-017 |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Caso de uso base** | CU05 Archivos duplicados (sin escribir) |
| **Pantalla / módulo afectado** | `gui/pantallas/duplicados.py`, `core/filtros_resultado.py` (nuevo) |
| **Captura de referencia** | `SPEC.md` §5.2, §5.3 (bloque "Filtros"); `screenshots/08c-archivos-menu-filtros.png` |
| **Estándar** | Spec-Driven Development (SDD) |
| **Estado** | DRAFT |
| **Prioridad** | Media |
| **Tipo** | función nueva |
| **Origen** | plan v2.0 fase F4 |
| **Depende de** | REQ-016 |

---

## 1. Contexto
DCP filtra la lista ya calculada con un menú de casillas; el botón muestra cuántos filtros
están activos.

## 2. Problemas (verificados en código)
### PROB-01 — No existe
No hay filtrado de resultados en `gui/app.py` (`_armar_resultados`, `:1445`).

## 3. Definición funcional
### CAMBIO-01 — Entradas (todas desmarcadas por defecto)
- Marcado · No marcado · El grupo tiene marcas · El grupo no tiene marcas · El grupo tiene
  algunos pero no todos marcados · El grupo tiene todo marcado · Protegido.
- Grupos entre N y M archivos ⚙ (3 y 100) · Grupos entre tamaños ⚙ (10 MB y 100 GB) ·
  Tamaño del archivo entre ⚙ (100 MB y 100 GB).
- Ajustes predefinidos ▸ (Ninguno + los de REQ-026) · Filtrar por la selección – N seleccionado.
- Mostrar todos los archivos de los grupos filtrados · Limpiar otros filtros.
### CAMBIO-02 — Desde el menú contextual
Filtrar por ruta · por grupo · por tipo de archivo, tomando el valor de la fila (REQ-018).
### CAMBIO-03 — Contador
El botón "Filtros" muestra el número de filtros activos.
### CAMBIO-04 — Combinación
Los filtros activos se suman (Y). Filtrar solo oculta: las marcas de filas ocultas se
conservan y las acciones de Eliminar siguen actuando sobre todas las marcadas (D-02).
### Casos borde
Filtros que dejan la lista vacía: mensaje en la lista y "Limpiar otros filtros" disponible.
Un análisis nuevo limpia los filtros.

## 4. Diseño técnico
### 4.1 `core/filtros_resultado.py`
Función pura `visibles(grupos, marcas, protegidas, filtros) -> filas`.
### 4.2 Contratos
Los filtros no se guardan entre sesiones. Los rangos ⚙ sí, en `ui.json` (aditivo).
### 4.3 Cache
Sin cambio.
### 4.4 Sin cambios
Filtros de búsqueda (REQ-011), que actúan antes del análisis.

## 5. Decisiones
| ID | Decisión | Resolución |
|----|----------|------------|
| D-01 | Diálogo ⚙ de rango (no explorado) | ABIERTA — propuesta: ventana pequeña con mínimo, máximo y unidad |
| D-02 | ¿Las acciones actúan sobre marcas ocultas por el filtro? (no observado en DCP) | ABIERTA — propuesta: sí, y la pestaña Eliminar muestra el total real; el mensaje de la barra avisa "N marcados (M ocultos por filtros)" |
| D-03 | "Filtrar por archivo comprimido" | **CERRADA** (usuario 2026-12-06): entra, en REQ-029; aquí la entrada se muestra deshabilitada, como en DCP |

## 6. Plan de pruebas (automatizadas)
- **Unit `tests/test_filtros_resultado.py`**: un test por entrada; combinación de dos; "mostrar
  todos los archivos de los grupos filtrados"; rango en los límites; lista vacía.
- **Humo de GUI**: `demos/demo.py 17 --foto --cerrar` con el menú abierto.

## 7. Validación manual (demo)
| # | Comando / paso | Esperado |
|---|----------------|----------|
| 1 | `demos\ver.bat 17`, abrir Filtros ▾, junto a `08c-archivos-menu-filtros.png` | Mismas entradas y orden |
| 2 | Marcar por grupo y activar "Marcado" | Solo filas marcadas; contador "1" en el botón |

## 8. Notas de versión
Filtros sobre la lista de resultados.
