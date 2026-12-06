# PLAN — Actualización v2.0: paridad completa con Duplicate Cleaner Pro 5.28

> **SUPERADO** el 2026-12-06 por [PLAN_version_3_desde_cero_v3.0](PLAN_version_3_desde_cero_v3.0.md):
> el usuario fijó que la versión 3 se escribe desde cero, sin reutilizar código. Las decisiones
> DC-01, 02, 03, 05, 06 y 07 de abajo siguen valiendo; las fases y todo lo que dice "se
> conserva" ya no.

| Campo | Valor |
|-------|-------|
| **Versión** | 2.0 |
| **Fecha** | 2026-12-06 |
| **Reemplaza a** | `PLAN_paridad_dcp_v1.0.md` (cambio de criterio: ahora hay fuente completa) |
| **Fuente** | `01_fuente/SPEC.md` (DCP 5.28.0.0, tema "Default light", español), `design-tokens.json`, `screenshots/` |
| **Meta** | Que el programa reproduzca las 9 pestañas de DCP en estructura, aspecto y comportamiento, conservando las mejoras propias |
| **Punto de partida** | Programa 2.4.0 + REQ-001/002/003 implementados sin commit ni tests |

## 1. Qué cambió respecto del plan v1.0

El plan v1.0 trabajaba con una sola captura y demos de dos variantes. La SPEC documenta 22
pantallas, tres menús, el sistema visual completo y una prueba funcional. Consecuencias:

- El alcance pasa de la vista "Archivos duplicados" a **toda la aplicación**.
- Aparecen funciones que no existen: Carpetas Duplicadas, lista de ignorados, vincular
  archivos, cargar/guardar análisis, filtros de resultados, registro de eventos.
- El **aspecto** cambia de raíz: DCP es claro y plano (`#6CA0C3`, `#4682B4`, `#FFFFBB`); el
  programa es oscuro (`gui/theme.py:2`).
- Los candidatos REQ-004…009 del plan v1.0 se renumeran aquí (no tenían spec).

## 2. Brecha por pantalla (SPEC contra código)

| SPEC | Pantalla | Estado hoy (`gui/app.py`) | REQ |
|------|----------|---------------------------|-----|
| §2, §6, §7 | Ventana, pestañas, sistema visual | Barra de 8 botones de texto, tema oscuro (`:164`) | 006, 007, 008 |
| §4.1 | Inicio | Nueva búsqueda + 7 perfiles (`:247`, `:257`) | 009 |
| §4.2 | Criterios: Regular | 2 opciones, 7 métodos, por defecto SHA-256 (`:361`) | 010 |
| §4.2 | Criterios: más opciones y filtros | 4 casillas, extensiones y tamaño (`:498`, `:520`) | 011 |
| §4.2 | Criterios: imagen, audio, vídeo | Un desplegable por modo (`:399`…`:474`) | 012 |
| §4.3 | Ubicación | Tabla de 4 columnas, sin árbol ni grupos por unidad (`:597`) | 013 |
| §4.3, §12.5 | Opciones avanzadas e ignorados | No existe | 014 |
| §4.4, §12.2 | Buscando | Una columna, sin Pausa (`:939`, `:986`) | 015 |
| §4.5, §12.3 | Lista de archivos duplicados | Árbol por grupo, 5 columnas (`:1601`) | 016 |
| §5.2 | Filtros de resultados | No existe | 017 |
| §5.3 | Menú contextual | 15 entradas de 27, sin submenús (`:2885`) | 018 |
| §4.5, §12.4 | Asistente y protección | REQ-003 + protección por tabla de rutas (`:3125`) | 019 |
| §4.5 | Paneles laterales (vista previa, reproductor, buscar) | REQ-002 con dos variantes | 020 |
| §4.6 | Carpetas Duplicadas | No existe | 021 |
| §4.7 | Eliminar, mover, copiar, renombrar | 4 subpestañas, pocas opciones (`:3319`) | 022 |
| §4.7 | Vincular archivos | No existe | 023 |
| §4.7 | Exportar | CSV, HTML, deshacer (`:3421`) | 024 |
| §4.8 | Herramientas | Listas de texto, sin tablas (`:3537`) | 025 |
| §4.9 | Opciones | Caché y Acerca de (`:3761`) | 026 |

## 3. Fases

Cada fase termina con suite en verde y una demo real (`demos\ver.bat N`).

| Fase | Contenido | REQ | Depende de |
|------|-----------|-----|------------|
| F0 | **Cimientos**: tests, reglas a `core/`, dependencias fijadas | 004, 005 | — |
| F1 | **Base de interfaz**: librería, paquete por pantalla, tema DCP, componentes, ventana principal | 006, 007, 008 | F0, DC-02 |
| F2 | **Configurar**: Inicio y Criterios | 009, 010, 011, 012 | F1 |
| F3 | **Ubicar y analizar**: Ubicación, ignorados, Buscando | 013, 014, 015 | F1 |
| F4 | **Revisar**: lista, filtros, menú contextual, Asistente, paneles | 016, 017, 018, 019, 020 | F1 |
| F5 | **Carpetas Duplicadas** | 021 | F4 |
| F6 | **Actuar**: eliminar/mover/renombrar, vincular, exportar | 022, 023, 024 | F4 |
| F7 | **Utilidades**: Herramientas y Opciones | 025, 026 | F1 |
| F9 | **Resto de DCP** (DC-05): carpetas virtuales, Zip, Contenido Similar, importar CSV, metadatos de imagen, idiomas, licencia/actualizaciones, sonidos/barra/zoom | 028–035 | F2, F3, F4, F7 |
| F8 | **Cierre**: README, versión 3.0.0, `.exe`, tag | 027 | todo, incluida F9 |

Orden recomendado dentro del plan: F0 → F1 → F4 → F3 → F2 → F6 → F5 → F7 → F9 → F8. F4 va antes
que F2 y F3 porque es donde se pasa el tiempo usando el programa y donde ya hay trabajo hecho.

## 4. Decisiones del plan

| ID | Decisión | Resolución |
|----|----------|------------|
| DC-01 | Versión del programa al cerrar el plan | **CERRADA** (usuario 2026-12-06): **3.0.0** |
| DC-02 | Librería de interfaz | **CERRADA** (usuario 2026-12-06): **PySide6 (Qt)**. Detalle en REQ-006 |
| DC-03 | Tema por defecto | **CERRADA** (usuario 2026-12-06): tema claro de DCP. El oscuro no entra en este plan; se añade después con un REQ propio |
| DC-04 | Gráfico circular de "Buscando" (SPEC §12.2) | ABIERTA — el usuario cerró DC-05 con "nada fuera de alcance", lo que lo incluiría (REQ-036); pero el commit `6d0b808` lo quitó a su pedido. **Pendiente de confirmar** |
| DC-05 | Funciones de DCP que quedaban fuera (lista en §5) | **CERRADA** (usuario 2026-12-06): **nada queda fuera; son requerimientos**. Se abren REQ-028…035 (fase F9) |
| DC-06 | Textos | **CERRADA** (usuario 2026-12-06): español correcto por defecto (sin las erratas de DCP). Otros idiomas: REQ-033 |
| DC-07 | Valores por defecto | **CERRADA** (usuario 2026-12-06): los de DCP en todo (MD5 en Modo Regular, "Coincidencia exacta" en imagen…). La mejora propia "Exactitud visual" se añade después, sobre los valores de DCP |
| DC-08 | Commit de lo acumulado antes de empezar | **CERRADA** (usuario 2026-12-06): el usuario hizo el commit él mismo (`7b14d78` "Initial commit- version 2.4.0") y lo subió a `origin/main` en GitHub. `main` limpio y sincronizado |
| DC-09 | Validar con demos reales | **CERRADA** (usuario 2026-12-06) |

## 5. Funciones de DCP que pasan a requerimiento (DC-05, usuario 2026-12-06: "nada fuera de alcance")

| Función de DCP | SPEC | REQ | Fuente disponible |
|----------------|------|-----|-------------------|
| Carpetas virtuales | §4.1, §4.3 | 028 | Solo los controles; comportamiento sin documentar |
| Buscar dentro de archivos Zip | §4.3 | 029 | Solo las casillas por formato |
| Modo Regular "Contenido Similar" | §4.2 | 030 | "No explorado" |
| Importar CSV | §4.1 | 031 | Solo el botón |
| Hora de captura, GPS, RAW, etiquetas | §4.2 | 032 | Controles y valores por defecto |
| Idiomas | §4.1, §4.9 | 033 | Desplegable no desplegado |
| Registro, licencia, comprobar actualizaciones | §4.1, §4.9 | 034 | Controles; diálogos no vistos |
| Sonidos, barra de herramientas, zoom | §4.9 | 035 | Solo las casillas |

Donde la fuente no alcanza, el REQ lleva `D-NN` abiertas y pide capturas: no se inventa el
comportamiento (`CLAUDE.md` §1.2).

## 6. Mejoras propias que se conservan

- Motor visual de imagen (dHash + pHash + SSIM + verificación local a 512 y 1024 px) y sus
  niveles, incluido "Exactitud visual".
- Buscar girado / volteado.
- Resaltar diferencias contra la imagen conservada.
- Casilla "Dejar siempre 1 archivo por grupo".
- `_undo_*.json` para mover y renombrar, y el botón Deshacer.
- Herramienta "Buscar por nombre" e informe HTML.
- Arrastrar carpetas desde el Explorador.

## 7. Riesgos

| Riesgo | Mitigación |
|--------|------------|
| Reescribir la interfaz sin red | F0 primero: tests sobre motor y reglas antes de tocar pantallas |
| La SPEC deja zonas sin explorar (§11) | Cada REQ las lista como `D-NN` abiertas; no se inventan |
| Cambio de librería a mitad de camino | DC-02 se cierra antes de F1; ningún REQ de pantalla empieza sin eso |
| Formatos en disco | `03_contratos/` manda: `_undo_*.json`, `cache.db` y CSV no cambian; `ui.json` crece de forma aditiva |
| Plan largo (24 REQ) | Cada fase deja el programa usable; se puede publicar al cerrar F4 |
| Las capturas muestran rutas reales del equipo | No se copian a specs, demos ni commits (SPEC §1) |

## 8. Criterio de éxito

- REQ-004…027 en `DONE`, un commit por REQ.
- Suite pytest en verde, cobertura ≥ 70 % sobre `imgdupe.py` y `core/`.
- Una demo por pantalla, validada por el usuario contra su captura de `01_fuente/screenshots/`.
- Colores tomados de `design-tokens.json`, sin valores HEX sueltos en las pantallas.
