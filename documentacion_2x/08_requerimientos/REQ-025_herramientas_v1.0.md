# REQ-025 — Herramientas: carpetas vacías, hash y unidades

| Campo | Valor |
|-------|-------|
| **ID** | REQ-025 |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Caso de uso base** | CU08 Herramientas (sin escribir) |
| **Pantalla / módulo afectado** | `gui/pantallas/herramientas.py`, `core/engine.py` |
| **Captura de referencia** | `SPEC.md` §4.8; `screenshots/11a-herramientas-carpetas-vacias.png`, `11a2`, `11b-herramientas-hash.png`, `11c-herramientas-unidades.png` |
| **Estándar** | Spec-Driven Development (SDD) |
| **Estado** | DRAFT |
| **Prioridad** | Baja |
| **Tipo** | paridad visual + función nueva |
| **Origen** | plan v2.0 fase F7 |
| **Depende de** | REQ-007, REQ-008 |

---

## 1. Contexto
DCP: cabecera azul, subpestañas verticales con barra `#008B8B` y tres herramientas con tabla.

## 2. Problemas (verificados en código)
### PROB-01 — Listas de texto
`gui/app.py:3537` (`_armar_herramientas`): resultados en cajas de texto, sin tablas ni
botones de pie.
### PROB-02 — Borrado de carpetas vacías
A verificar al implementar: por dónde pasa el borrado de carpetas vacías
(`core/engine.py:737`, `carpetas_vacias`, solo lista) y si va a la Papelera.

## 3. Definición funcional
### CAMBIO-01 — Eliminar carpetas vacías
Campo "Ruta" + examinar · "Analizar ahora" · "Cancelar" · línea de resultado ("Análisis
terminado – N encontrados.") · tabla "Ruta". Pie: "Eliminar todo de la lista" · "Mostrar
carpeta en el Explorador de Windows" · "Eliminar carpetas vacías (N)" · "Ver archivo de
eventos (log)". El borrado pasa por `core/engine.py` y envía a la Papelera.
### CAMBIO-02 — Herramienta hash
Desplegable "Hash" (MD5 por defecto; los métodos de REQ-010) · "Actualizar lista" · casilla
"Agrupar por hash" · "Cancelar" · tabla "Nombre de archivo | Ruta | Hash | Tamaño" (D-01).
Pie: "Seleccionar archivo(s)" · "Añadir ruta" · "Analizar subcarpetas" · "Eliminar todo de la
lista" · "Copiar: hash" · "Copiar: hash, nombre de archivo" · "Mostrar carpeta en el
Explorador". Recibe archivos desde "Enviar a Herramienta hash" (REQ-018).
### CAMBIO-03 — Unidades
Título con recuento · "Actualizar lista" · tabla "Nombre | Unidad | Espacio libre | Tamaño |
Mapeada | Tipo | Id". "Espacio libre" con cifra y barra de 50×18: `#228B22`, o `#FF6347` si
queda poco (D-02). Filas alternas `#F9F9F9`.
### CAMBIO-04 — Se conserva
"Buscar por nombre" (mejora propia), como cuarta subpestaña.
### Casos borde
Carpeta que deja de estar vacía entre el análisis y el borrado: se vuelve a comprobar y se
salta. Unidad sin medio (lector vacío): fila sin tamaños. Hash de archivo ilegible: celda con
el error, sigue con el resto.

## 4. Diseño técnico
### 4.1 `core/`
`core/unidades.py` (nuevo) lista unidades con stdlib/ctypes. El hash usa las funciones de
REQ-010. Trabajo largo en hilo, con cancelación.
### 4.2 Contratos
Sin cambio.
### 4.3 Cache
La herramienta hash no escribe en `cache.db`.
### 4.4 Sin cambios
Motor de búsqueda.

## 5. Decisiones
| ID | Decisión | Resolución |
|----|----------|------------|
| D-01 | La tabla de DCP repite la columna "Hash" dos veces (SPEC §4.8) | ABIERTA — propuesta: es un defecto de DCP; aquí Nombre, Ruta, Hash, Tamaño |
| D-02 | Umbral de "unidad casi llena" (no documentado) | ABIERTA — propuesta: menos del 10 % libre |
| D-03 | ¿Carpetas vacías incluye las que solo contienen carpetas vacías? | ABIERTA — propuesta: sí (comportamiento actual, `core/engine.py:738`) |

## 6. Plan de pruebas (automatizadas)
- **Integración**: árbol temporal con vacías anidadas → lista esperada; carpeta que recibe un
  archivo antes de borrar se salta; borrado va a la Papelera (con `send2trash` simulado).
- **Unit**: agrupar por hash; texto de "Copiar: hash, nombre"; color de la barra en el umbral.
- **Humo de GUI**: `demos/demo.py 20 --foto --cerrar` en las cuatro subpestañas.

## 7. Validación manual (demo)
| # | Comando / paso | Esperado |
|---|----------------|----------|
| 1 | `demos\ver.bat 20` junto a `11a`, `11b`, `11c` | Mismas tablas y botones de pie |
| 2 | Hash: añadir la carpeta de muestra, "Agrupar por hash" | Los duplicados quedan juntos |

## 8. Notas de versión
Herramientas con tablas; nueva vista de unidades.
