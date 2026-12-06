# REQ-028 — Carpetas virtuales

| Campo | Valor |
|-------|-------|
| **ID** | REQ-028 |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Caso de uso base** | CU01 Inicio, CU03 Ubicación de búsqueda |
| **Pantalla / módulo afectado** | `gui/pantallas/inicio.py`, `gui/pantallas/ubicacion.py`, `core/virtuales.py` (nuevo) |
| **Captura de referencia** | `SPEC.md` §4.1 (bloque "Carpetas virtuales"), §4.3 (botón "Crear carpeta virtual"); `screenshots/01-inicio.png`, `06-ubicacion.png`. **Comportamiento sin captura**: supuestos en D-01…D-03 |
| **Estándar** | Spec-Driven Development (SDD) |
| **Estado** | DRAFT — faltan capturas |
| **Prioridad** | Baja |
| **Tipo** | función nueva |
| **Origen** | indicación del usuario 2026-12-06 (plan DC-05: nada fuera de alcance) |
| **Depende de** | REQ-009, REQ-013 |

---

## 1. Contexto
DCP muestra en Inicio un bloque "Carpetas virtuales" (desplegable ancho, "Añadir ruta",
"Crear carpeta virtual", "Importar", "Exportar", "Quitar ruta") y en Ubicación el botón "Crear
carpeta virtual". La SPEC no ejecutó ninguno.

## 2. Problemas
### PROB-01 — No existe
Ni en `gui/app.py` ni en `core/`.
### PROB-02 — Fuente insuficiente
No se sabe qué es una carpeta virtual en DCP ni cómo aparece en el árbol y en los resultados.

## 3. Definición funcional
### CAMBIO-01 — Controles
Los seis de Inicio y el botón de Ubicación, con los estados habilitado/deshabilitado de la SPEC.
### CAMBIO-02 — Comportamiento
Según D-01, una vez confirmado con capturas.

## 4. Diseño técnico
### 4.1 `core/virtuales.py`
Se define al cerrar D-01.
### 4.2 Contratos
Formato nuevo para guardar, importar y exportar carpetas virtuales (D-03).
### 4.3 Cache
Sin cambio previsto.
### 4.4 Sin cambios
Rutas de búsqueda reales (REQ-013).

## 5. Decisiones
| ID | Decisión | Resolución |
|----|----------|------------|
| D-01 | Qué es una carpeta virtual | ABIERTA — hipótesis a confirmar: una lista con nombre de rutas (por ejemplo, el índice de un disco desconectado o un conjunto de carpetas) que se añade a "Rutas de búsqueda" como una sola entrada. **Necesita capturas** de crear una, añadirle rutas y analizarla |
| D-02 | Cómo se ven sus archivos en la lista de resultados | ABIERTA — necesita captura |
| D-03 | Formato de Importar / Exportar | ABIERTA — necesita un archivo exportado por DCP de ejemplo |

## 6. Plan de pruebas (automatizadas)
Se define al cerrar D-01. Mínimo: guardar/cargar ida y vuelta; ruta inexistente dentro de una
carpeta virtual se informa sin romper el análisis.

## 7. Validación manual (demo)
| # | Comando / paso | Esperado |
|---|----------------|----------|
| 1 | `demos\ver.bat 13` | Bloque visible en Inicio como en `01-inicio.png` |

## 8. Notas de versión
Carpetas virtuales.
