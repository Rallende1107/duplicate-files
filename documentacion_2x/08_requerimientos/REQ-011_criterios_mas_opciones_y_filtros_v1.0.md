# REQ-011 — Criterios de análisis: "Más opciones de búsqueda" y "Filtros de búsqueda"

| Campo | Valor |
|-------|-------|
| **ID** | REQ-011 |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Caso de uso base** | CU02 Criterios de análisis (sin escribir) |
| **Pantalla / módulo afectado** | `gui/pantallas/criterios.py`, `core/engine.py`, `core/filtros_busqueda.py` (nuevo) |
| **Captura de referencia** | `SPEC.md` §4.2 (tablas "Más opciones de búsqueda" y "Filtros de búsqueda"); `screenshots/02-criterios.png` |
| **Estándar** | Spec-Driven Development (SDD) |
| **Estado** | DRAFT |
| **Prioridad** | Media |
| **Tipo** | paridad visual + función nueva |
| **Origen** | plan v2.0 fase F2 |
| **Depende de** | REQ-010 |

---

## 1. Contexto
Dos paneles con cabecera `#4682B4`, comunes a los cuatro modos; filas separadas por línea gris
con icono a la izquierda.

## 2. Problemas (verificados en código)
### PROB-01 — Más opciones
`gui/app.py:498`: 4 casillas. DCP tiene seis filas (Nombre, Tamaño, Fechas, Unidad, Carpetas,
Texto).
### PROB-02 — Filtros
`gui/app.py:520`: extensiones y tamaño. Faltan fecha, dimensión y enlaces.

## 3. Definición funcional
### CAMBIO-01 — Más opciones de búsqueda (todas desmarcadas por defecto)
| Fila | Controles |
|------|-----------|
| Nombre | Mismo nombre de archivo · Misma extensión · Nombre de archivo similar · Ignorar la parte "- Copy" del nombre (se habilita con "Mismo nombre") |
| Tamaño (imagen, audio, vídeo) | Mismo tamaño + tolerancia numérica y unidad |
| Fechas | Misma fecha de creación · Misma fecha de modificación; cada una con "Coincidir solo fecha (día, mes, año)" |
| Unidad | Misma unidad |
| Carpetas | Mismo nombre de carpeta, con profundidad: "todas las carpetas" / "profundidad desde arriba" N / "desde la raíz de búsqueda" · Ignorar grupos duplicados dentro de la misma carpeta |
| Texto | Distinguir mayúsculas y minúsculas · Tolerancia de textos similares (3) |
### CAMBIO-02 — Filtros de búsqueda
| Fila | Controles | Por defecto |
|------|-----------|-------------|
| Extensiones | Todas las extensiones (con el modo entre paréntesis en modos especiales) | marcada |
| Tamaño | Cualquier tamaño · Excluir archivos de tamaño cero | marcada · desmarcada |
| Fecha | Cualquier fecha | marcada |
| Dimensión | Cualquier dimensión (solo imagen y vídeo) | marcada |
| Enlaces | según D-03 | — |
### CAMBIO-03 — Campos de detalle
Al desmarcar "Todas/Cualquier" aparecen los campos (D-01).
### Casos borde
Mínimo mayor que máximo: el campo se marca en rojo y Buscando avisa. Archivo sin fecha de
creación legible: no cumple "misma fecha de creación" y se registra.

## 4. Diseño técnico
### 4.1 `core/`
Los criterios extra son una clave adicional de agrupado aplicada después del contenido: dos
archivos de igual contenido solo quedan en el mismo grupo si coinciden en cada criterio
marcado. Los filtros descartan archivos antes de calcular nada. Todo en `core/`, probado sin GUI.
### 4.2 Contratos
`ui.json`: claves nuevas para cada opción, con valor por defecto. Aditivo.
### 4.3 Cache
Sin cambio.
### 4.4 Sin cambios
Cálculo de hashes.

## 5. Decisiones
| ID | Decisión | Resolución |
|----|----------|------------|
| D-01 | Campos al desmarcar "cualquier…" (SPEC: no probado) | ABIERTA — propuesta: extensiones → incluir/excluir como hoy más un desplegable de ajustes predefinidos (REQ-026); tamaño → mín./máx. con unidad; fecha → desde/hasta sobre modificación; dimensión → ancho y alto mínimos y máximos |
| D-02 | "Nombre de archivo similar": algoritmo | ABIERTA — propuesta: distancia de edición ≤ tolerancia sobre el nombre sin extensión |
| D-03 | Fila "Enlaces" (contar enlaces duros, excluir enlazados) | ABIERTA — propuesta: solo "Excluir archivos enlazados", necesaria tras REQ-023 para que dos enlaces duros al mismo archivo no aparezcan como duplicados |
| D-04 | "Raw image support" | **CERRADA** (usuario 2026-12-06): entra, en REQ-032 |

## 6. Plan de pruebas (automatizadas)
- **Unit `tests/test_criterios_extra.py`**: un test por criterio (mismo nombre, extensión,
  similar con tolerancia, "- Copy", fechas con y sin "solo fecha", unidad, carpeta en cada
  modalidad de profundidad, misma carpeta ignorada, mayúsculas).
- **Unit `tests/test_filtros_busqueda.py`**: extensión incluida/excluida, tamaño cero, rangos
  de tamaño, fecha y dimensión.
- **Humo de GUI**: `demos/demo.py 14 --foto --cerrar`.

## 7. Validación manual (demo)
| # | Comando / paso | Esperado |
|---|----------------|----------|
| 1 | `demos\ver.bat 14` junto a `02-criterios.png` | Mismas filas y orden en los dos paneles |
| 2 | Marcar "Mismo nombre de archivo" y analizar la muestra | Solo quedan grupos con nombre igual |
| 3 | Desmarcar "Cualquier tamaño" | Aparecen mínimo y máximo |

## 8. Notas de versión
Nuevos criterios y filtros de búsqueda.
