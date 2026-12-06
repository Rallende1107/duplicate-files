# REQ-008 — Ventana principal: banda de pestañas y barra de estado

| Campo | Valor |
|-------|-------|
| **ID** | REQ-008 |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Caso de uso base** | Transversal |
| **Pantalla / módulo afectado** | `gui/ventana.py` |
| **Captura de referencia** | `SPEC.md` §2, §3, §12.6; `screenshots/01-inicio.png`, `08-archivos-duplicados.png`, `14e-analisis-con-ignorados.png` |
| **Estándar** | Spec-Driven Development (SDD) |
| **Estado** | DRAFT |
| **Prioridad** | Alta |
| **Tipo** | paridad visual |
| **Origen** | plan v2.0 fase F1 |
| **Depende de** | REQ-006, REQ-007 |

---

## 1. Contexto
DCP navega con una fila de 9 pestañas grandes sobre una banda `#6CA0C3`, sin barra de menú.

## 2. Problemas (verificados en código)
### PROB-01 — Barra de botones de texto
`gui/app.py:164`–`:173`: 8 botones con emoji y dos líneas de texto; la activa se pinta con el
acento (`:212`).
### PROB-02 — Falta la pestaña "Carpetas Duplicadas"
No está en `nav_def`.
### PROB-03 — La banda no cambia según haya resultados
SPEC §12.6: sin duplicados quedan 5 pestañas y las de solo icono muestran su nombre.
### PROB-04 — Sin barra de estado
SPEC §4.5: barra de 32 px con modo, recuento, tamaño, fecha y "N Seleccionado".

## 3. Definición funcional
### CAMBIO-01 — Banda de pestañas
69 px de alto, fondo `chrome.frame`. Pestañas de 60 px, esquinas superiores redondeadas, borde
`#C0C0C0`, separación 6 px; activa `#FFFFBB` y 4 px más alta; inactiva `#F5F5F5`. Marco de
10 px del mismo color a izquierda, derecha y abajo.
### CAMBIO-02 — Pestañas
Inicio · Criterios de análisis ("Qué encontrar") · Ubicación de búsqueda ("Dónde mirar") ·
Buscando · Archivos duplicados ("N archivos") · Carpetas Duplicadas ("N Grupos de Carpetas") ·
Eliminar archivo · Herramientas · Opciones.
### CAMBIO-03 — Forma compacta y forma amplia
- **Con resultados:** las 9 pestañas; Inicio, Buscando, Eliminar, Herramientas y Opciones
  solo con icono (63 px de ancho).
- **Sin resultados:** 5 pestañas (desaparecen Archivos duplicados, Carpetas Duplicadas y
  Eliminar); Buscando muestra "Analizar ahora" con el modo como subtítulo; Herramientas y
  Opciones muestran su nombre.
### CAMBIO-04 — Subtítulos dinámicos
Recuento de archivos y de grupos de carpetas tras cada análisis o cambio en la lista.
### CAMBIO-05 — Barra de estado
Solo en Archivos duplicados (`#4682B4`) y Carpetas Duplicadas (`#008B8B`): icono y nombre del
modo, recuento y tamaño en negrita, fecha del análisis, y a la derecha la caja "N Seleccionado".
### Casos borde
Ventana angosta: las pestañas no se cortan; si no caben, los subtítulos se ocultan antes que
los títulos. Análisis en curso: las pestañas de configuración se pueden mirar pero no editar.

## 4. Diseño técnico
### 4.1 `gui/ventana.py`
La ventana escucha `estado.py`: cambia de forma cuando el resultado pasa de vacío a con datos.
### 4.2 Contratos
Sin cambio.
### 4.3 Cache
Sin cambio.
### 4.4 Sin cambios
Contenido de cada pantalla.

## 5. Decisiones
| ID | Decisión | Resolución |
|----|----------|------------|
| D-01 | Tamaño inicial y mínimo de la ventana (la SPEC se midió maximizada a 1920×1032) | ABIERTA — propuesta: abrir maximizada como DCP; mínimo 1100×700 |
| D-02 | ¿Recordar tamaño y posición de la ventana en `ui.json`? | ABIERTA — propuesta: sí |

## 6. Plan de pruebas (automatizadas)
- **Unit**: con resultado vacío hay 5 pestañas y con resultado hay 9; los subtítulos reflejan
  los recuentos del estado.
- **Humo de GUI**: `demos/demo.py 12 --foto --cerrar` en las dos formas.

## 7. Validación manual (demo)
| # | Comando / paso | Esperado |
|---|----------------|----------|
| 1 | `demos\ver.bat 12` junto a `01-inicio.png` | Misma banda, colores y alturas |
| 2 | Cargar un resultado de muestra | Aparecen las 4 pestañas que faltaban y las de icono se compactan |
| 3 | Vaciar el resultado | Vuelve a la forma amplia |

## 8. Notas de versión
Navegación nueva; aparece la pestaña Carpetas Duplicadas (vacía hasta REQ-021).
