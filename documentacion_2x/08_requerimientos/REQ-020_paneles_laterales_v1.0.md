# REQ-020 — Paneles laterales: vista previa, reproductor y búsqueda

| Campo | Valor |
|-------|-------|
| **ID** | REQ-020 |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Caso de uso base** | REQ-002 |
| **Pantalla / módulo afectado** | `gui/pantallas/duplicados.py` (paneles) |
| **Captura de referencia** | **Sin captura**: SPEC §4.5 ("solo se vio el primero; el resto se deduce del icono") y §11 ("no explorado"). Supuestos en D-01…D-03 |
| **Estándar** | Spec-Driven Development (SDD) |
| **Estado** | DRAFT — **bloqueado por falta de fuente** |
| **Prioridad** | Media |
| **Tipo** | paridad visual |
| **Origen** | plan v2.0 fase F4; REQ-002 D-01 abierta |
| **Depende de** | REQ-016 |

---

## 1. Contexto
La columna de iconos de DCP tiene, además del Asistente, vista previa de imagen, reproductor y
búsqueda. La SPEC no abrió ninguno de los tres. REQ-002 dejó dos variantes de vista previa
("Imagen" y "Comparar grupo") esperando elección.

## 2. Problemas (verificados en código)
### PROB-01 — Dos variantes sin decidir
`gui/app.py:2235` (`_preview_modo`), `:2298` (`_preview_pintar`), `:2327`
(`_preview_pintar_grupo`).
### PROB-02 — Sin reproductor ni búsqueda en panel
El visor es una ventana aparte (`gui/app.py:2433`, `_visor_construir`).

## 3. Definición funcional
Según la regla 2 de `CLAUDE.md` §1 no se copia de memoria. Hasta tener capturas, este REQ solo
fija lo que no depende de DCP:
### CAMBIO-01 — Paneles en la misma columna de iconos
Cada icono abre su panel en el mismo lugar que el Asistente, con rótulo, "?" y "✕", y el
divisor arrastrable de REQ-001.
### CAMBIO-02 — Vista previa
Lleva la variante que se elija en D-01 a la interfaz nueva. F4 y "Previsualizar" la abren.
### CAMBIO-03 — Se conserva
Visor en ventana con zoom, arrastre y **resaltar diferencias** (mejora propia).
### CAMBIO-04 — Reproductor y búsqueda
Según D-02 y D-03.

## 4. Diseño técnico
### 4.1 Paneles
Un contenedor apilado junto a la lista; cada panel es un módulo propio.
### 4.2 Contratos
`ui.json`: `panel` y `preview_modo` ya existen; se conservan.
### 4.3 Cache
Sin cambio.
### 4.4 Sin cambios
Motor.

## 5. Decisiones
| ID | Decisión | Resolución |
|----|----------|------------|
| D-01 | Vista previa: ¿"Imagen" o "Comparar grupo"? (hereda REQ-002 D-01) | ABIERTA — necesita captura del panel de DCP con una imagen seleccionada, o que el usuario elija mirando `demos\ver.bat 1` |
| D-02 | Reproductor de audio/vídeo | ABIERTA — necesita captura. Propuesta mientras tanto: no hacerlo; doble clic abre el archivo con el programa del sistema |
| D-03 | Panel de búsqueda | ABIERTA — necesita captura. Propuesta mientras tanto: campo que filtra la lista por texto en nombre o ruta |

**Qué capturas faltan** (usuario 2026-12-06: las consigue cuando se llegue a este REQ): los tres paneles abiertos sobre un resultado
con imágenes y con audio o vídeo.

## 6. Plan de pruebas (automatizadas)
- **Humo de GUI**: `demos/demo.py 1 --foto --cerrar` adaptada.
- El resto se define al cerrar D-01…D-03.

## 7. Validación manual (demo)
| # | Comando / paso | Esperado |
|---|----------------|----------|
| 1 | `demos\ver.bat 1` | Panel de vista previa en la variante elegida, redimensionable |
| 2 | F4 sobre una imagen | Abre la vista previa |

## 8. Notas de versión
Se define al cerrar las decisiones.
