# Duplicate Files

Buscador de archivos duplicados para Windows. Implementa la especificacion de Duplicate
Cleaner Pro 5.28 (`../01_fuente/SPEC.md`). Specs y plan: `../08_requerimientos/`.

## Uso (desarrollo)

    py -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
    .\.venv\Scripts\python.exe main.py
    .\.venv\Scripts\python.exe -m pytest
    demos\ver.bat 10

## Estado actual (2026-12-07)

| Que | Valor |
|-----|-------|
| Version | 3.0.0.dev0 |
| Hecho | REQ-001: ventana vacia, tests, demos. REQ-002: tema claro de DCP y componentes comunes. REQ-003: banda de pestanas en sus dos formas. REQ-004: pagina Criterios (Modo Regular, contenido exacto, diez metodos de analisis; el metodo se recuerda). REQ-005: pagina Ubicacion de busqueda (arbol de carpetas, tabla de rutas por unidad con Estado, Protegido y Analizar Subcarpetas; las rutas se recuerdan; "Buscar duplicados" y "Mostrar archivos" aun deshabilitados). REQ-006: pagina Buscando (analisis de contenido exacto en un hilo: tamano, hash del primer tramo de 16 KiB y hash completo, o Byte-to-Byte; fases, pausa y cancelar, resumen del resultado y graficos por tipo de archivo y de duplicados; aun sin carpetas duplicadas). REQ-007: pagina Archivos duplicados (lista por grupos con las columnas de DCP, marcado a mano con candado en los protegidos, menu Vista con los dos sombreados, que se recuerdan, y barra de estado; Filtros, menu contextual y acciones aun no). REQ-008: Asistente de Seleccion (panel que se abre y se cierra, y se recuerda; tres estrategias de "Seleccionar por grupo" con reglas de preferencia por fechas, tamano, largo del nombre y de la ruta y texto en el nombre; "Dejar marcas existentes", desmarcar todo, invertir y deshacer la ultima operacion; las filas marcadas se tachan enteras; la cuarta estrategia, la regla 6 y las secciones por patron de texto y por ubicacion, aun deshabilitadas). REQ-009: menu contextual de fila y atajos (marcar y desmarcar por tipo, carpeta, arbol o unidad; proteger y desproteger una carpeta con sus subcarpetas, que se recuerda; quitar filas de la lista sin tocar el disco; "Actualizar lista"; copiar rutas; abrir el archivo, su carpeta o sus propiedades; menu corto con varias filas; los dos sombreados pasan a ser excluyentes; Previsualizar, eliminar, filtros, lista de ignorados, herramienta hash y renombrar, visibles y deshabilitados). REQ-010: filtros de la lista (menu Filtros con las siete casillas de marcas, rangos de grupos por numero y por tamano y de tamano de archivo con su dialogo, que se recuerdan, ajustes predefinidos, filtrar por la seleccion y mostrar los grupos enteros; filtrar por ruta, grupo, tipo y arbol desde el menu de fila; "Actualizar Filtros", "Limpiar otros filtros" y "N filtrados"; con filtro, el Asistente y el menu marcan solo lo que se ve) |
| Tests | 227/227 (cobertura de `core/` 98 %) |
| Demos | 10 ventana al arrancar, 11 galeria de componentes, 12 banda sin resultados, 13 banda con resultados, 14 Criterios, 15 Ubicacion, 16 Buscando (`--lento` para probar pausa y cancelar), 17 Archivos duplicados, 18 Asistente de Seleccion, 19 Menu de fila, 20 Filtros |

Iconos de `assets/iconos/`: `fingerprint`, `check`, `info`, `play` y los ocho de pestana (`house`, `search`, `folder`, `files`, `folders`, `trash`, `briefcase-business`, `settings`) y los de Criterios (`camera`, `music`, `film`, `circle-chevron-down`, `circle-chevron-up`) y los de Ubicacion (`lock`, `folder-lock`, `folder-tree`, `folder-x`, `folder-minus`, `folder-plus`, `x`, `triangle-alert`, `monitor`, `circle-arrow-right`, `circle-arrow-left`, `refresh-cw`, `eraser`) y los de Buscando (`pause`, `clock`, `layout-grid`, `funnel`, `chart-pie`) y el del Asistente (`undo-2`) y el de Filtros (`funnel-x`) son de Lucide (licencia
ISC, `assets/iconos/LICENSE-lucide.txt`); el resto son propios.
