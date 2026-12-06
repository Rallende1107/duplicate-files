# 08_requerimientos — specs SDD

Todo cambio de código nace de una spec de esta carpeta (`../CLAUDE.md` §1 y §6).

## Convenciones

- `REQ-NNN_<slug>_vX.Y.md`: numeración correlativa, sin reutilizar. Versión nueva = archivo nuevo.
- Dentro de cada spec: `PROB-NN`, `CAMBIO-NN`, `D-NN` (`ABIERTA` / `CERRADA (quién, fecha)`).
- Estados: `DRAFT → READY → IN PROGRESS → IMPLEMENTADA (fecha, rama, tests N/N) → DONE (mergeado)`.
- `PLAN_<programa>_vX.Y.md`: planes maestros. `PROMPT_<tarea>.md`: prompts reutilizables.
- Rutas de código relativas a `../codigo_fuente/`. Las líneas citadas son las del 2026-12-06.
- Las capturas de `../01_fuente/screenshots/` muestran rutas reales del equipo: se citan por
  nombre de archivo, no se copian a specs, demos ni commits.

## Fuentes, en orden de autoridad

1. `../01_fuente/` (`SPEC.md`, `design-tokens.json`, `screenshots/`, `paridad_dcp_v2.0.md`) ·
2. `../03_contratos/` · 3. estos REQ · 4. `../02_casos_de_uso/` · 5. código.

## Reparto

Claude redacta specs, código, tests, demos y contratos. El usuario mantiene la fuente, cierra
las `D-NN`, valida con las demos y aprueba cada commit.

## Planes maestros

- [PLAN_version_3_desde_cero_v3.0](PLAN_version_3_desde_cero_v3.0.md) — **vigente**. Versión 3 escrita desde cero siguiendo la SPEC; fases F1…F9, decisiones `DC-10…DC-13`. **Manda sobre lo que diga este índice más abajo**: de REQ-006…035 valen la definición funcional (§3) y las decisiones (§5); "Problemas", referencias a código 2.x y "se conserva" quedan sin efecto. Cada REQ se reescribe como v2.0 antes de implementarlo.
- [PLAN_paridad_dcp_v2.0](PLAN_paridad_dcp_v2.0.md) — superado por v3.0 (2026-12-06).
- [PLAN_paridad_dcp_v1.0](PLAN_paridad_dcp_v1.0.md) — superado por v2.0 (2026-12-06).

## Índice

| REQ | Título | Pantalla / módulo | Fase | Prioridad | Estado |
|-----|--------|-------------------|------|-----------|--------|
| [REQ-001](REQ-001_panel_acoplado_redimensionable_v1.0.md) | Panel acoplado redimensionable | Archivos duplicados | — | Alta | **DONE** (2026-12-06, `main` `7b14d78`, tests 0/0, demo 0) |
| [REQ-002](REQ-002_vista_previa_lateral_v1.0.md) | Vista previa lateral (dos variantes) | Archivos duplicados | — | Alta | **DONE** (2026-12-06, `main` `7b14d78`, tests 0/0, demo 1) — D-01 abierta, pasa a REQ-020 |
| [REQ-003](REQ-003_asistente_reglas_seleccion_grupo_v1.0.md) | Asistente: reglas de "Seleccionar por grupo" | Archivos duplicados | — | Alta | **DONE** (2026-12-06, `main` `7b14d78`, tests 0/0, demo 3) — decisiones abiertas, pasan a REQ-019 |
| [REQ-004](REQ-004_tests_y_reglas_de_seleccion_en_core_v1.0.md) | Suite de tests y reglas de selección en `core/` | `core/`, `tests/` (2.x) | — | — | **RETIRADA** (usuario 2026-12-06: la 2.x es legacy y no se mantiene) |
| [REQ-005](REQ-005_dependencias_con_version_exacta_v1.0.md) | Dependencias con versión exacta | build | F0 | Media | DRAFT |
| [REQ-006](REQ-006_base_del_proyecto_v3_v2.0.md) | Base del proyecto versión 3, desde cero (v2.0; la [v1.0](REQ-006_arquitectura_de_interfaz_v1.0.md) queda superada; absorbe REQ-005) | proyecto | F1 | Alta | **IMPLEMENTADA** (2026-12-06, `codigo_fuente_v3` `main`, tests 2/2, demo 10) — sin commit |
| [REQ-007](REQ-007_sistema_visual_dcp_v1.0.md) | Sistema visual de DCP: tema, tokens, componentes | `gui/tema.py`, componentes | F1 | Alta | DRAFT |
| [REQ-008](REQ-008_ventana_principal_y_navegacion_v1.0.md) | Ventana principal: banda de pestañas y barra de estado | ventana | F1 | Alta | DRAFT |
| [REQ-009](REQ-009_inicio_v1.0.md) | Inicio: asistentes, guardar y cargar análisis | Inicio | F2 | Media | DRAFT |
| [REQ-010](REQ-010_criterios_modo_regular_y_metodos_hash_v1.0.md) | Criterios: Modo Regular y métodos de hash | Criterios | F2 | Media | DRAFT |
| [REQ-011](REQ-011_criterios_mas_opciones_y_filtros_v1.0.md) | Criterios: más opciones y filtros de búsqueda | Criterios | F2 | Media | DRAFT |
| [REQ-012](REQ-012_criterios_imagen_audio_video_v1.0.md) | Criterios: imagen, audio y vídeo | Criterios | F2 | Media | DRAFT |
| [REQ-013](REQ-013_ubicacion_de_busqueda_v1.0.md) | Ubicación: árbol y tabla de rutas por unidad | Ubicación | F3 | Alta | DRAFT |
| [REQ-014](REQ-014_opciones_avanzadas_y_lista_de_ignorados_v1.0.md) | Opciones avanzadas y lista de ignorados | Ubicación | F3 | Media | DRAFT |
| [REQ-015](REQ-015_buscando_v1.0.md) | Buscando: resumen, fases, pausa | Buscando | F3 | Alta | DRAFT |
| [REQ-016](REQ-016_lista_de_archivos_duplicados_v1.0.md) | Lista: filas, marcas, bandas, vistas | Archivos duplicados | F4 | Alta | DRAFT |
| [REQ-017](REQ-017_filtros_de_resultados_v1.0.md) | Menú Filtros de resultados | Archivos duplicados | F4 | Media | DRAFT |
| [REQ-018](REQ-018_menu_contextual_y_atajos_v1.0.md) | Menú contextual y atajos | Archivos duplicados | F4 | Media | DRAFT |
| [REQ-019](REQ-019_asistente_y_proteccion_de_carpetas_v1.0.md) | Asistente (ajustes) y proteger carpeta | Archivos duplicados | F4 | Alta | DRAFT |
| [REQ-020](REQ-020_paneles_laterales_v1.0.md) | Paneles: vista previa, reproductor, búsqueda | Archivos duplicados | F4 | Media | DRAFT — bloqueado: faltan capturas |
| [REQ-021](REQ-021_carpetas_duplicadas_v1.0.md) | Carpetas Duplicadas | pestaña nueva | F5 | Media | DRAFT |
| [REQ-022](REQ-022_eliminar_mover_copiar_renombrar_v1.0.md) | Eliminar, mover/copiar, renombrar | Eliminar archivo | F6 | Alta | DRAFT |
| [REQ-023](REQ-023_vincular_archivos_v1.0.md) | Vincular archivos | Eliminar archivo | F6 | Baja | DRAFT |
| [REQ-024](REQ-024_exportar_v1.0.md) | Exportar | Eliminar archivo | F6 | Baja | DRAFT |
| [REQ-025](REQ-025_herramientas_v1.0.md) | Herramientas: carpetas vacías, hash, unidades | Herramientas | F7 | Baja | DRAFT |
| [REQ-026](REQ-026_opciones_v1.0.md) | Opciones y registro de eventos | Opciones | F7 | Media | DRAFT |
| [REQ-027](REQ-027_cierre_y_publicacion_v1.0.md) | Cierre: documentación, versión 3.0.0, `.exe`, tag | transversal | F8 | Media | DRAFT |
| [REQ-028](REQ-028_carpetas_virtuales_v1.0.md) | Carpetas virtuales | Inicio, Ubicación | F9 | Baja | DRAFT — faltan capturas |
| [REQ-029](REQ-029_buscar_en_archivos_zip_v1.0.md) | Buscar dentro de archivos comprimidos | Ubicación, motor | F9 | Baja | DRAFT |
| [REQ-030](REQ-030_modo_regular_contenido_similar_v1.0.md) | Modo Regular: Contenido Similar | Criterios, motor | F9 | Baja | DRAFT — faltan capturas |
| [REQ-031](REQ-031_importar_csv_v1.0.md) | Importar CSV | Inicio | F9 | Baja | DRAFT |
| [REQ-032](REQ-032_imagen_metadatos_gps_raw_etiquetas_v1.0.md) | Hora de captura, GPS, RAW, etiquetas | Criterios, motor | F9 | Baja | DRAFT |
| [REQ-033](REQ-033_idiomas_v1.0.md) | Idiomas (español por defecto) | transversal | F9 (catálogo de textos desde F1) | Baja | DRAFT |
| [REQ-034](REQ-034_registro_licencia_y_actualizaciones_v1.0.md) | Registro, licencia y actualizaciones | Inicio, Opciones | F9 | Baja | DRAFT — bloqueado por D-01 y D-02 |
| [REQ-035](REQ-035_sonidos_barra_de_herramientas_y_zoom_v1.0.md) | Sonidos, barra de herramientas, zoom | Opciones | F9 | Baja | DRAFT — falta captura de la barra |

REQ-001/002/003 son **retroactivos** (implementados el 2026-12-06 antes de adoptar el esquema;
sin rama ni tests). REQ-004…027 se redactaron el 2026-12-06 a partir de `SPEC.md`; los
candidatos que el plan v1.0 llamaba REQ-004…009 no llegaron a tener spec y quedan absorbidos:
ventana Previsualizar → REQ-020, lista como DCP → REQ-016/017, dividir `gui/app.py` → REQ-006,
cierre → REQ-027.

Orden recomendado: F0 → F1 → F4 → F3 → F2 → F6 → F5 → F7 → F9 → F8.

## Decisiones del plan cerradas (usuario, 2026-12-06)

PySide6 (DC-02) · versión final 3.0.0 (DC-01) · solo tema claro de DCP, el oscuro después
(DC-03) · nada de DCP queda fuera: REQ-028…035 (DC-05) · español correcto por defecto (DC-06)
· valores por defecto de DCP, "Exactitud visual" después (DC-07) · se commitea lo acumulado
(DC-08) · vincular archivos entra (REQ-023 D-03).

## Pendiente

| Qué | Dónde | Bloquea |
|-----|-------|---------|
| Gráfico circular de Buscando: ¿vuelve? (se quitó en `6d0b808`) | PLAN DC-04 / REQ-015 D-01 | Alcance de REQ-015 |
| Capturas de vista previa, reproductor y búsqueda | REQ-020 | REQ-020 (el usuario las aporta al llegar) |
| Capturas de carpetas virtuales, Contenido Similar, barra de herramientas, usos de etiqueta | REQ-028, 030, 035, 032 | Esos REQ |
| Qué significan licencia y actualización en un programa propio | REQ-034 D-01, D-02 | REQ-034 |
| `D-NN` propias de cada REQ | cada spec | Pasar ese REQ a READY |

## Backlog detectado

| Pantalla / módulo | Hallazgo | Severidad |
|-------------------|----------|-----------|
| `core/engine.py:656` `borrar` | Si `send2trash` no se importa, borra **definitivo** con solo un aviso en el log | 🔴 → REQ-022 |
| `core/engine.py:641`, `:673`, `:698` | Un error en mover/borrar/renombrar no detiene la acción (el esquema pide fallo duro) | 🟡 → REQ-022 |
| `imgdupe.py:347` `Cache` | `cache.db` sin versión de esquema: un cambio en el cálculo de hashes reutilizaría huellas viejas | 🟡 (vigilar en REQ-010 y REQ-012) |
| `gui/app.py:1844` reglas | `ui.json` guarda el texto visible de cada opción; renombrar un texto pierde el valor guardado | 🟡 → REQ-019 |
| `gui/app.py:1939`, `:1973`, `:2109` | Reglas de selección y marcado dentro de la GUI | 🟠 REQ-004 |
| `gui/app.py` | ~3.800 líneas en una clase | 🟠 REQ-006 |
| `gui/app.py:46` | Importa nombre y versión desde `main.py` | 🟠 REQ-004 |
| `requirements.txt` | Versiones con `>=` | 🟠 REQ-005 |
| `.venv` | Movido de carpeta: `pip.exe` / `pyinstaller.exe` guardan la ruta vieja; usar `python -m` | 🔵 → REQ-005 |
| Panel acoplado | No probado con escalado de Windows al 175 % | 🟡 (se rehace en REQ-016/019) |
| SPEC §11 | Zonas no exploradas: paneles laterales, columnas tras "Ruta", submenú Desmarcar, diálogos ⚙, análisis largo (Pausa/Cancelar) | 🟡 — `D-NN` abiertas en REQ-015…020 |
| Funciones de DCP antes propuestas como fuera de alcance | Pasan a requerimiento (PLAN DC-05) | 🟠 REQ-028…035 |
| Tema oscuro | Se añade después del plan (PLAN DC-03) | 🟠 REQ futuro |
| Nivel propio "Exactitud visual" | Se añade después de dejar los valores de DCP (PLAN DC-07) | 🟠 REQ-012 D-04 |
| Gráfico circular de Buscando | Quitado a pedido del usuario (`6d0b808`); sin confirmar si vuelve | 🟡 PLAN DC-04 |
| `CLAUDE.md` §0 | Dice "textos de la interfaz sin tildes"; DC-06 fija español correcto | 🟡 REQ-033 D-03 |
