# REQ-002 — Vista previa lateral con dos variantes

| Campo | Valor |
|-------|-------|
| **ID** | REQ-002 |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Caso de uso base** | CU04 Archivos duplicados (sin escribir) |
| **Pantalla / módulo afectado** | Archivos duplicados > panel Vista previa — `gui/app.py` |
| **Captura de referencia** | sin captura: supuestos en D-01 |
| **Estándar** | Spec-Driven Development (SDD) |
| **Estado** | IMPLEMENTADA (2026-12-06, `main` sin commit, tests 0/0) — **retroactivo**; D-01 abierta |
| **Prioridad** | Alta — "no se parece en nada al de DCP" (usuario 2026-12-06) |
| **Tipo** | paridad visual |
| **Origen** | indicación del usuario 2026-12-06 |
| **Depende de** | REQ-001 |

---

## 1. Contexto
La vista previa era una miniatura fija de 260×210 con texto. No hay captura del panel de DCP,
así que se implementaron dos variantes para que el usuario elija mirando la demo.

## 2. Problemas
### PROB-01 — Miniatura fija
No aprovechaba el ancho del panel ni permitía comparar archivos del grupo.

## 3. Definición funcional
### CAMBIO-01 — Variante "Imagen"
Una imagen que llena el panel y se redibuja al cambiar su tamaño; deslizador de zoom (1× a 8×,
desde el centro); nombre, peso, dimensiones, fecha y carpeta debajo. Doble clic abre el visor F4.
### CAMBIO-02 — Variante "Comparar grupo"
Una tarjeta por archivo del grupo, en tantas columnas como quepan: miniatura, nombre, peso,
dimensiones, fecha. Borde azul = seleccionado, verde = conservado o protegido, rojo = marcado.
Clic en una tarjeta selecciona ese archivo en la lista.
### CAMBIO-03 — Conmutador
Botones "Imagen" / "Comparar grupo" y "F4" en la cabecera del panel. La variante elegida se
guarda en `ui.json` (`preview_modo`).
### Casos borde
Archivo que no es imagen o ilegible → texto "(sin vista previa: .ext)". Sin selección →
"(clic en un archivo)". Panel cerrado → no se carga ninguna imagen.

## 4. Diseño técnico
### 4.1 `gui/app.py`
`_preview_modo` (`:2235`), `_preview_mostrar` (`:2265`), `_preview_pintar` (`:2298`),
`_preview_pintar_grupo` (`:2327`), `_preview_bordes` (`:2376`).
### 4.2 Contratos
`ui.json`: clave nueva `preview_modo` (aditiva).
### 4.3 Cache
Sin cambio.
### 4.4 Sin cambios
Ventana Previsualizar (F4): se ajusta en un REQ aparte cuando se cierre D-01.

## 5. Decisiones
| ID | Decisión | Resolución |
|----|----------|------------|
| D-01 | ¿Cuál variante corresponde al panel de DCP y qué le falta o sobra? | ABIERTA — la responde el usuario con `demos\ver.bat 1`; idealmente con captura de DCP |
| D-02 | ¿Se conserva la variante descartada como opción? | ABIERTA — propuesta: no, se elimina para no mantener dos |

## 6. Plan de pruebas (automatizadas)
- **Unit / integración:** ninguna. Deuda: REQ-004.
- **Humo de GUI:** `demos/demo.py 1 --foto --cerrar` termina en 0 y deja dos capturas (corrido el 2026-12-06).

## 7. Validación manual (demo)
| # | Comando / paso | Esperado |
|---|----------------|----------|
| 1 | `demos\ver.bat 1`, botón "Imagen", agrandar el panel | La imagen crece con el panel |
| 2 | Mover el zoom | Amplía desde el centro |
| 3 | Botón "Comparar grupo", clic en otra tarjeta | Cambia la selección en la lista y el borde azul |
| 4 | Marcar un archivo con Espacio | Su tarjeta queda con borde rojo y ☒ |

Pendiente del usuario: pasos 1 a 4 y responder D-01.

## 8. Notas de versión
Entra en 2.5.0.
