# REQ-026 — Opciones: general, ajustes predefinidos, tema, acerca de y registro de eventos

| Campo | Valor |
|-------|-------|
| **ID** | REQ-026 |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Caso de uso base** | CU09 Opciones (sin escribir) |
| **Pantalla / módulo afectado** | `gui/pantallas/opciones.py`, `core/registro.py` (nuevo), `core/opciones.py` (nuevo) |
| **Captura de referencia** | `SPEC.md` §4.9; `screenshots/12-opciones.png`, `12b-opciones-ajustes-predefinidos.png`, `12c-opciones-tema.png`, `12d-opciones-acerca-de.png` |
| **Estándar** | Spec-Driven Development (SDD) |
| **Estado** | DRAFT |
| **Prioridad** | Media — varias pantallas leen estas opciones |
| **Tipo** | paridad visual + función nueva |
| **Origen** | plan v2.0 fase F7 |
| **Depende de** | REQ-007, REQ-008 |

---

## 1. Contexto
DCP: cuatro subpestañas (General, Ajustes predefinidos – Filtro de archivos, Tema, Acerca de).

## 2. Problemas (verificados en código)
### PROB-01 — Dos bloques
`gui/app.py:3761` (`_armar_opciones`): caché y Acerca de.
### PROB-02 — Sin registro de eventos en archivo
El log del análisis vive solo en la ventana. DCP ofrece "Ver archivo de eventos (log)" desde
Inicio, Eliminar, Herramientas y Opciones.
### PROB-03 — Opciones repartidas
`gui/app.py:1717`/`:1740` (`_ui_cargar`, `_ui_guardar`) leen y escriben `ui.json` desde la GUI.

## 3. Definición funcional
### CAMBIO-01 — General
| Opción | Por defecto | Efecto |
|--------|-------------|--------|
| Confirmar al salir | no | Pregunta al cerrar |
| Omitir todos los mensajes de confirmación | no | No aplica al borrado definitivo (REQ-022 D-01) |
| Mostrar los resultados de la última búsqueda al iniciar | sí | REQ-009 D-02 |
| Eliminar automáticamente los huérfanos de grupo | sí | Grupo que queda con 1 archivo sale de la lista |
| Permitir la eliminación directa desde las listas (Supr o menú) | no | Habilita "Eliminar ⟨archivo⟩" de REQ-018 |
| Usar visores internos al hacer doble clic | sí | Si no, abre con el programa del sistema |
| Usar archivos hash en caché | sí | + "Borrar caché" · "Mostrar carpeta en el Explorador" |
| Registro de eventos al archivo | sí | CAMBIO-04 |
| Registro ampliado | no | Añade una línea por archivo procesado |
| Nombre de archivo (del registro) | ruta por defecto | + "Seleccionar archivo" · "Ver archivo de eventos (log)" |
| Restablecer todos los ajustes y datos | — | Con confirmación; borra `ui.json`, caché y análisis guardados; no toca `ignorados.txt` ni archivos del usuario (D-03) |
### CAMBIO-02 — Ajustes predefinidos – Filtro de archivos
Tabla "Nombre | Incluido(s) | Excluido(s)" con Documentos, Imágenes, Audio / Música, Vídeo,
Todo (`*`); "Nuevo" y "Eliminar filtro". Los usan REQ-011 (extensiones) y REQ-017.
### CAMBIO-03 — Tema
Desplegable ("DCP claro", "Oscuro") + "Aplicar" (REQ-007).
### CAMBIO-04 — Registro de eventos
Archivo de texto con fecha, nivel y mensaje: inicio y fin de cada análisis, archivos omitidos
o ilegibles, cada acción de eliminar/mover/copiar/renombrar/vincular con su recuento y la
ruta del undo, errores.
### CAMBIO-05 — Acerca de
Nombre, versión (de `main.py`/`version.py`) y arquitectura; sección plegable "Atribuciones y
créditos" con las librerías usadas y sus licencias. Pie de página en monoespaciado con la
versión.
### Casos borde
Ruta del registro no escribible: se avisa una vez y el programa sigue sin registro. `ui.json`
corrupto: arranca con valores por defecto y conserva una copia del archivo dañado.

## 4. Diseño técnico
### 4.1 `core/opciones.py` y `core/registro.py`
Lectura y escritura de `ui.json` con valores por defecto en código, fuera de la GUI. Registro
con `logging` y rotación por tamaño.
### 4.2 Contratos
`ui.json`: claves nuevas, aditivas. **Nuevo:** `%APPDATA%\Duplicate Files\eventos.log` y los
ajustes predefinidos (dentro de `ui.json`). Se documentan en `03_contratos/contratos_v1.1.md`.
### 4.3 Cache
"Borrar caché" elimina `~\.imgdupe\cache.db`; el esquema no cambia.
### 4.4 Sin cambios
Ubicación de `ui.json` y `cache.db` (brecha 10 de `CLAUDE.md` §14, informativa).

## 5. Decisiones
| ID | Decisión | Resolución |
|----|----------|------------|
| D-01 | Idioma, barra de herramientas, sonidos, comprobar versiones, umbral Zip, zoom, licencia y registro del producto | **CERRADA** (usuario 2026-12-06): entran — idioma REQ-033; licencia, registro y versiones REQ-034; sonidos, barra y zoom REQ-035; umbral Zip REQ-029. El desplegable de tema ofrece solo "DCP claro" por ahora (REQ-007 D-01) |
| D-02 | Extensiones de cada ajuste predefinido (la SPEC no las transcribe) | ABIERTA — propuesta: las listas que hoy usa el programa por modo; "Imágenes (RAW)" fuera |
| D-03 | Alcance de "Restablecer todos los ajustes y datos" | ABIERTA — propuesta: el de la tabla; los `_undo_*.json` en carpetas del usuario no se tocan |
| D-04 | ¿El registro guarda rutas completas de archivos del usuario? | ABIERTA — propuesta: sí (es local y es lo que permite auditar una acción); tamaño máximo 5 MB con una copia anterior |

## 6. Plan de pruebas (automatizadas)
- **Unit `tests/test_opciones.py`**: clave faltante toma el valor por defecto; clave
  desconocida se conserva al guardar; archivo corrupto no rompe; un `ui.json` de ejemplo de
  `03_contratos/` (versión 2.4.0) carga sin pérdida.
- **Unit `tests/test_registro.py`**: una acción escribe su línea; ruta no escribible no lanza;
  rotación.
- **Unit**: huérfanos se retiran o no según la opción.
- **Humo de GUI**: `demos/demo.py 21 --foto --cerrar` en las cuatro subpestañas.

## 7. Validación manual (demo)
| # | Comando / paso | Esperado |
|---|----------------|----------|
| 1 | `demos\ver.bat 21` junto a `12-opciones.png` | Misma disposición, sin las opciones fuera de alcance |
| 2 | Tema → "Oscuro" → Aplicar | Toda la ventana cambia |
| 3 | Analizar la muestra y "Ver archivo de eventos (log)" | Inicio y fin del análisis registrados |

## 8. Notas de versión
Nueva pantalla de Opciones; registro de eventos en archivo; cambio de tema.
