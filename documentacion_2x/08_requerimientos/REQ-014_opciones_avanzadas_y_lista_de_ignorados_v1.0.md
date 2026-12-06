# REQ-014 — Opciones avanzadas de búsqueda y lista de ignorados

| Campo | Valor |
|-------|-------|
| **ID** | REQ-014 |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Caso de uso base** | CU03 Ubicación de búsqueda (sin escribir) |
| **Pantalla / módulo afectado** | `gui/pantallas/ubicacion.py`, `core/ignorados.py` (nuevo), `core/engine.py` |
| **Captura de referencia** | `SPEC.md` §4.3, §12.5, §12.7; `screenshots/06-ubicacion.png`, `14c-lista-ignorados-editor.png`, `14e-analisis-con-ignorados.png` |
| **Estándar** | Spec-Driven Development (SDD) |
| **Estado** | DRAFT |
| **Prioridad** | Media |
| **Tipo** | función nueva |
| **Origen** | plan v2.0 fase F3 |
| **Depende de** | REQ-013 |

---

## 1. Contexto
DCP tiene un bloque "Opciones avanzadas de búsqueda" y una lista de ignorados en texto plano,
una ruta por línea, que solo se aplica si su casilla está marcada.

## 2. Problemas (verificados en código)
### PROB-01 — No existe
Ni el bloque ni la lista existen en `gui/app.py` ni en `core/`.

## 3. Definición funcional
### CAMBIO-01 — Opciones avanzadas
Omitir carpetas del sistema (marcada) · Omitir carpetas ocultas (marcada) · Omitir
archivos/carpetas de la lista de ignorados (desmarcada) + botón de lápiz · No seguir enlaces
ni puntos de unión NTFS (marcada). Zip según D-01.
### CAMBIO-02 — Lista de ignorados
Archivo `ignorados.txt`, una ruta por línea (archivo o carpeta; una carpeta cubre su
contenido). El lápiz lo abre en el editor de texto del sistema, como DCP.
### CAMBIO-03 — Efecto en el análisis
Con la casilla marcada, lo listado no se recorre. Al terminar, Buscando muestra ⓘ "Se
omitieron archivos o carpetas (consulte el registro)".
### CAMBIO-04 — Añadir desde resultados
Lo usa el menú contextual (REQ-018): al añadir, esos archivos salen de la lista al instante y
los grupos que quedan con un solo archivo se retiran (si la opción de huérfanos está activa,
REQ-026). Sin diálogo.
### Casos borde
Archivo inexistente: se crea vacío al abrirlo. Líneas vacías o repetidas se ignoran. Rutas con
distinta capitalización o barra final se tratan como iguales.

## 4. Diseño técnico
### 4.1 `core/ignorados.py`
`leer()`, `anadir(rutas)`, `cubre(ruta)`. El motor consulta `cubre` al recorrer.
### 4.2 Contratos
**Nuevo:** `%APPDATA%\Duplicate Files\ignorados.txt`, UTF-8, una ruta por línea. Se documenta
en `03_contratos/`. `ui.json`: cuatro claves nuevas.
### 4.3 Cache
Sin cambio.
### 4.4 Sin cambios
Protección de carpetas (es otra cosa: SPEC §12.7).

## 5. Decisiones
| ID | Decisión | Resolución |
|----|----------|------------|
| D-01 | Buscar dentro de archivos Zip | **CERRADA** (usuario 2026-12-06): entra, en REQ-029 |
| D-02 | Qué es "carpeta del sistema" | ABIERTA — propuesta: Windows, Program Files, ProgramData, `$Recycle.Bin`, System Volume Information y las que tengan el atributo de sistema |
| D-03 | Quitar una entrada de la lista (SPEC: no explorado) | ABIERTA — propuesta: editando el archivo, como DCP |

## 6. Plan de pruebas (automatizadas)
- **Unit `tests/test_ignorados.py`**: carpeta cubre subcarpetas; no cubre una carpeta hermana
  de nombre con el mismo prefijo; mayúsculas; líneas vacías; añadir no duplica.
- **Integración**: mismo análisis con y sin la casilla; ocultas y de sistema omitidas; un
  enlace a carpeta no se sigue.
- **Humo de GUI**: `demos/demo.py 15 --foto --cerrar`.

## 7. Validación manual (demo)
| # | Comando / paso | Esperado |
|---|----------------|----------|
| 1 | `demos\ver.bat 15`, pulsar el lápiz | Se abre `ignorados.txt` de la demo |
| 2 | Añadir una subcarpeta de la muestra, marcar la casilla, analizar | Menos archivos analizados y el aviso ⓘ |

## 8. Notas de versión
Lista de ignorados y opciones para omitir carpetas ocultas y del sistema.
