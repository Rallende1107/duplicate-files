# REQ-018 — Archivos duplicados: menú contextual y atajos de teclado

| Campo | Valor |
|-------|-------|
| **ID** | REQ-018 |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Caso de uso base** | CU05 Archivos duplicados (sin escribir) |
| **Pantalla / módulo afectado** | `gui/pantallas/duplicados.py`, `core/seleccion.py` |
| **Captura de referencia** | `SPEC.md` §5.3, §9; `screenshots/08d-archivos-menu-contextual.png`, `08e`, `08f`, `08g`, `08h` |
| **Estándar** | Spec-Driven Development (SDD) |
| **Estado** | DRAFT |
| **Prioridad** | Media |
| **Tipo** | paridad visual + función nueva |
| **Origen** | plan v2.0 fase F4 |
| **Depende de** | REQ-016, REQ-014 (ignorados), REQ-017 (filtros) |

---

## 1. Contexto
El menú de DCP tiene 27 entradas con icono, atajo y cinco submenús.

## 2. Problemas (verificados en código)
### PROB-01 — Menú incompleto
`gui/app.py:2885` (`_menu_resultados`): 15 entradas, sin iconos ni submenús.

## 3. Definición funcional
### CAMBIO-01 — Entradas y atajos
| Entrada | Atajo |
|---------|-------|
| Abrir ⟨archivo⟩ | Enter |
| Previsualizar | F4 |
| Eliminar ⟨archivo⟩ (solo si Opciones lo permite, REQ-026; va a la Papelera) | Supr |
| Marcar ▸ · Desmarcar ▸ · Desmarcar todo · Invertir marcas de selección | |
| Proteger carpeta · Desproteger carpeta (REQ-019) | |
| Carpetas superiores ▸ | |
| *Filtros*: por la selección · por ruta · por grupo · por tipo de archivo (REQ-017) | |
| Lista de ignorados ▸: añadir los archivos seleccionados · añadir esta carpeta (REQ-014) | |
| Eliminar seleccionados de la lista | Mayús+Supr |
| Eliminar marcados de la lista | Ctrl+Supr |
| Quitar este árbol de carpetas de la lista | Ctrl+Mayús+Supr |
| Copiar al portapapeles ▸: ruta + nombre (F6) · ruta (Ctrl+F6) · nombre (Mayús+F6) | |
| Mostrar carpeta en el Explorador de Windows | Ctrl+Enter |
| Enviar a Herramienta hash (REQ-025) | Ctrl+H |
| Renombrar archivo | F2 |
| Actualizar lista (quita los archivos que ya no existen) | F5 |
| Propiedades | Ctrl+P |
### CAMBIO-02 — Submenú Marcar
Todos los archivos de este tipo · de esta carpeta · de este árbol de carpetas · de esta unidad
· — · fuera de esta carpeta con duplicado dentro · fuera de este árbol con duplicado dentro ·
de esta carpeta con duplicado en otro lugar · de este árbol con duplicado en otro lugar.
### CAMBIO-03 — "Quitar de la lista" no toca el disco
Las tres entradas de quitar solo sacan filas del resultado.
### Casos borde
Selección múltiple: "Abrir", "Renombrar" y "Propiedades" se deshabilitan. Toda regla de
marcado respeta protección y "dejar siempre 1 por grupo". Los atajos solo actúan con el foco
en la lista.

## 4. Diseño técnico
### 4.1 `core/seleccion.py`
Las nueve reglas de "Marcar" y sus inversas son funciones puras con test.
### 4.2 Contratos
Renombrar con F2 pasa por `core.engine.renombrar` y deja `_undo_*.json` como hoy.
### 4.3 Cache
Sin cambio.
### 4.4 Sin cambios
Acciones masivas (REQ-022).

## 5. Decisiones
| ID | Decisión | Resolución |
|----|----------|------------|
| D-01 | Submenú "Desmarcar" (no capturado) | ABIERTA — propuesta: espejo de "Marcar" |
| D-02 | Niveles interiores de "Carpetas superiores" (no explorados) | ABIERTA — propuesta: por cada nivel: marcar todo en ese árbol · desmarcar · proteger · filtrar por esa ruta · abrir en el Explorador |
| D-03 | "Propiedades" | ABIERTA — propuesta: el diálogo de propiedades de Windows |
| D-04 | Atajos propios actuales que DCP no tiene | ABIERTA — propuesta: se conservan si no chocan con los de la tabla; se listan al implementar |

## 6. Plan de pruebas (automatizadas)
- **Unit `tests/test_seleccion.py`** (ampliación): un test por regla de "Marcar", con carpeta
  protegida y con protección de grupo.
- **Unit**: quitar seleccionados/marcados/árbol devuelve el resultado esperado y retira huérfanos.
- **Integración**: F2 renombra en carpeta temporal y `deshacer` lo revierte.
- **Humo de GUI**: `demos/demo.py 17 --foto --cerrar` con el menú abierto.

## 7. Validación manual (demo)
| # | Comando / paso | Esperado |
|---|----------------|----------|
| 1 | `demos\ver.bat 17`, clic derecho, junto a `08d-archivos-menu-contextual.png` | Mismas entradas, orden, iconos y atajos |
| 2 | Marcar ▸ "todos los archivos de esta carpeta" | Marcados solo los de esa carpeta, dejando 1 por grupo |
| 3 | F6 y pegar en un editor | Ruta completa del archivo |

## 8. Notas de versión
Menú contextual completo y atajos de DCP.
