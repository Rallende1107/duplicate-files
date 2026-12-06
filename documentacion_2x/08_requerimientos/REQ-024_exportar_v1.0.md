# REQ-024 — Eliminar archivo: exportar

| Campo | Valor |
|-------|-------|
| **ID** | REQ-024 |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Caso de uso base** | CU07 Eliminar archivo (sin escribir) |
| **Pantalla / módulo afectado** | `gui/pantallas/eliminar.py`, `core/engine.py` |
| **Captura de referencia** | `SPEC.md` §4.7; `screenshots/10e-eliminar-exportar.png` |
| **Estándar** | Spec-Driven Development (SDD) |
| **Estado** | DRAFT |
| **Prioridad** | Baja |
| **Tipo** | paridad visual + función nueva |
| **Origen** | plan v2.0 fase F6 |
| **Depende de** | REQ-022, REQ-021 (CSV de carpetas) |

---

## 1. Contexto
DCP: cuatro bloques separados por línea; cada botón lleva una insignia verde `#90EE90` con el
recuento de lo que exportaría.

## 2. Problemas (verificados en código)
### PROB-01 — Un solo CSV
`gui/app.py:3270`–`:3274` y `core/engine.py:779` (`exportar_csv`): exporta toda la lista. No
hay "solo marcados", carpetas ni archivo por lotes.
### PROB-02 — Aspecto
`gui/app.py:3423`: sin insignias de recuento.

## 3. Definición funcional
### CAMBIO-01 — Bloques
| Botón | Insignia | Contenido |
|-------|----------|-----------|
| Exportar marcados a CSV | N marcados | Solo filas marcadas |
| Exportar lista de archivos a CSV | N archivos | Toda la lista (comportamiento actual) |
| Exportar carpetas duplicadas a CSV | N grupos de carpetas | Grupo, ruta, tamaño, marcada |
| Crear archivo por lotes | N marcados | Un `.bat` con una línea por archivo marcado según la plantilla |
### CAMBIO-02 — Plantilla del archivo por lotes
Campo de texto con variables `/file` (nombre de archivo) y `/folder` (carpeta). El programa
**solo escribe** el `.bat`; nunca lo ejecuta.
### CAMBIO-03 — Se conserva (mejoras propias)
Informe HTML (`gui/app.py:3292`, `imgdupe.write_html`) y "Deshacer un movimiento/renombrado…"
(`:3433`), en un quinto bloque.
### Casos borde
Insignia en 0: botón deshabilitado. Rutas con `%`, `&` o comillas en el `.bat`: se escapan.
Con filtros activos se exporta según REQ-017 D-02.

## 4. Diseño técnico
### 4.1 `core/engine.py`
`exportar_csv` gana `solo_marcados=False`; nuevas `exportar_csv_carpetas` y `escribir_lote`.
### 4.2 Contratos
CSV de archivos: mismas columnas y separador (`grupo;marcado;ruta;bytes;modificado;detalle`).
CSV de carpetas y `.bat`: formatos nuevos, documentados en `03_contratos/contratos_v1.1.md`.
### 4.3 Cache
Sin cambio.
### 4.4 Sin cambios
Informe HTML.

## 5. Decisiones
| ID | Decisión | Resolución |
|----|----------|------------|
| D-01 | Plantilla por defecto del lote (la SPEC no transcribe el valor del campo) | ABIERTA — propuesta: `REM "/folder\/file"` (inofensiva hasta que el usuario la cambie) |
| D-02 | Codificación del `.bat` | ABIERTA — propuesta: UTF-8 con `chcp 65001` en la primera línea |

## 6. Plan de pruebas (automatizadas)
- **Unit `tests/test_exportar.py`**: CSV de marcados solo trae marcados; CSV completo idéntico
  byte a byte al ejemplo de `03_contratos/` para el mismo resultado; CSV de carpetas; lote con
  ruta que contiene espacios, `&` y `%`.
- **Humo de GUI**: `demos/demo.py 19 --foto --cerrar` en la subpestaña.

## 7. Validación manual (demo)
| # | Comando / paso | Esperado |
|---|----------------|----------|
| 1 | `demos\ver.bat 19` → Exportar, junto a `10e-eliminar-exportar.png` | Cuatro bloques con insignia verde |
| 2 | Exportar marcados a una carpeta temporal y abrir | Solo los marcados |

## 8. Notas de versión
Exportar marcados, carpetas duplicadas y archivo por lotes.
