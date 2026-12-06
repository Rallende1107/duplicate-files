# REQ-019 — Asistente de Selección (ajustes) y protección de carpetas desde el menú

| Campo | Valor |
|-------|-------|
| **ID** | REQ-019 |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Caso de uso base** | REQ-001, REQ-003 |
| **Pantalla / módulo afectado** | `gui/pantallas/duplicados.py` (panel Asistente), `core/seleccion.py`, `core/rutas.py` |
| **Captura de referencia** | `SPEC.md` §4.5, §12.3, §12.4; `screenshots/08-archivos-duplicados.png`, `13b`, `13c-prueba-carpeta-protegida.png`, `13d` |
| **Estándar** | Spec-Driven Development (SDD) |
| **Estado** | DRAFT |
| **Prioridad** | Alta |
| **Tipo** | paridad visual + corrección |
| **Origen** | plan v2.0 fase F4 |
| **Depende de** | REQ-004, REQ-016 |

---

## 1. Contexto
REQ-001 y REQ-003 ya dieron al Asistente el panel acoplado y las reglas. Falta el aspecto de
DCP, cerrar las decisiones pendientes de REQ-003 con la SPEC en la mano, y la protección desde
el menú contextual.

## 2. Problemas (verificados en código)
### PROB-01 — Aspecto
`gui/app.py:1748` (`_seccion`) y `:1844` (`_reglas_armar`): tema oscuro; rótulo y secciones
sin los colores de DCP.
### PROB-02 — Textos de las reglas
`gui/app.py:71` (`_REGLAS`): REQ-003 dejó D-01…D-05 abiertas sobre los textos. La SPEC §4.5
los fija.
### PROB-03 — Protección
`gui/app.py:3125` (`_proteger_carpeta`) y `:2054` (`_es_protegido`): a verificar al
implementar si protege también las subcarpetas, como observó la SPEC §12.4.

## 3. Definición funcional
### CAMBIO-01 — Panel
Columna de 5 iconos (Asistente, vista previa, reproductor, búsqueda, ayuda; los tres centrales
en REQ-020). Rótulo `#008B8B` con "?" y "✕". Tres secciones plegables. Al pie: "Desmarcar
todo" · "Invertir marcas de selección".
### CAMBIO-02 — Seleccionar por grupo
Desplegable "Todos menos un archivo en cada grupo". Reglas, cada una con casilla, desplegable
de sentido y ▲▼: Fechas de modificación más antiguas · Fechas de creación más antiguas · Los
archivos más pequeños de cada grupo · Nombre de archivo más largo · Nombre de ruta más larga ·
Nombre de archivo [Menor/vacío ▾] [+] · Nombre de archivo [Contiene ▾] [texto] [+].
"Restablecer" · "Dejar marcas existentes sin cambios" · "Seleccionar por grupo".
### CAMBIO-03 — Proteger / Desproteger carpeta
Desde el menú contextual: protege la carpeta del archivo **y sus subcarpetas**, sin diálogo.
Sus filas cambian a candado, pierden la marca si la tenían y no se pueden marcar. El Asistente
marca siempre la copia no protegida. No altera la columna "Protegido" de Ubicación.
### CAMBIO-04 — Se conserva
"Dejar siempre 1 archivo por grupo" (mejora propia) y "Deshacer la última operación de selección".
### Casos borde
Grupo con todas sus copias protegidas: no se marca nada. Desproteger una subcarpeta de una
carpeta protegida: ver D-03.

## 4. Diseño técnico
### 4.1 `core/`
Carpetas protegidas desde el menú = lista propia en `estado.py`, persistida; `core/rutas.py`
responde "¿está protegido?" combinando esa lista y la columna de Ubicación.
### 4.2 Contratos
`ui.json`: clave `protegidas` (lista de rutas). A verificar al implementar si ya existe con
otro nombre; si es así se lee la antigua.
### 4.3 Cache
Sin cambio.
### 4.4 Sin cambios
Lógica de reglas de REQ-003, salvo textos y sentidos.

## 5. Decisiones
| ID | Decisión | Resolución |
|----|----------|------------|
| D-01 | Textos de las reglas (cierra REQ-003 D-01…D-05) | ABIERTA — propuesta: los de la SPEC §4.5 tal cual |
| D-02 | Dónde se ve la lista de carpetas protegidas desde el menú (DCP no tiene pantalla: SPEC §12.4) | ABIERTA — propuesta: sección "Carpetas protegidas" dentro de "Seleccionar por ubicación", con quitar; es una mejora propia |
| D-03 | Desproteger una subcarpeta de una protegida | ABIERTA — propuesta: se desprotege la carpeta protegida que la contiene (no hay excepciones parciales) |
| D-04 | Secciones "por patrón de texto" y "por ubicación" (SPEC: plegadas, no exploradas) | ABIERTA — propuesta: mantener el contenido que hoy tiene el programa, con el aspecto nuevo |
| D-05 | Contenido de los desplegables de alcance y de sentido (no desplegados en la SPEC) | ABIERTA — propuesta: los alcances actuales (`_ALCANCES`, `gui/app.py:68`) y, por regla, el sentido contrario |

## 6. Plan de pruebas (automatizadas)
- **Unit `tests/test_seleccion.py`**: proteger carpeta cubre subcarpetas; carpeta hermana con
  mismo prefijo no; el Asistente nunca marca un protegido; grupo todo protegido queda sin
  marcas; proteger quita la marca existente.
- **Humo de GUI**: `demos/demo.py 3 --foto --cerrar` (demo existente, adaptada a la interfaz nueva).

## 7. Validación manual (demo)
| # | Comando / paso | Esperado |
|---|----------------|----------|
| 1 | `demos\ver.bat 3` junto a `08-archivos-duplicados.png` | Mismo panel, textos y colores |
| 2 | Clic derecho → Proteger carpeta | Candado rojo en sus filas y en las de subcarpetas |
| 3 | "Seleccionar por grupo" | Se marca siempre la copia no protegida |

## 8. Notas de versión
Proteger carpeta desde la lista; el Asistente toma el aspecto y los textos de DCP.
