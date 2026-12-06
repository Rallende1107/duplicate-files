# PLAN — Versión 3: Duplicate Files desde cero, siguiendo la SPEC de DCP

| Campo | Valor |
|-------|-------|
| **Versión** | 3.0 |
| **Fecha** | 2026-12-06 |
| **Reemplaza a** | `PLAN_paridad_dcp_v2.0.md` (cambio de criterio) |
| **Fuente** | `01_fuente/SPEC.md` (DCP 5.28.0.0), `design-tokens.json`, `screenshots/` |
| **Meta** | Programa 3.0.0 escrito desde cero que implementa la SPEC maestra de DCP |

## 1. Criterio (usuario, 2026-12-06)

> "Es hacer las especificaciones del spec maestro de DCP. No reutilizaremos código, se inicia
> de 0, siguiendo las especificaciones."

- **No se reutiliza código** de la versión 2.4.0: ni interfaz, ni `core/`, ni `imgdupe.py`.
- **La SPEC manda**: se construye lo que describe, con sus valores por defecto. Lo que la SPEC
  marca "no explorado" (§11) se pide como captura; no se inventa.
- **Mejoras propias de 2.x** (motor "Exactitud visual", resaltar diferencias, informe HTML,
  buscar por nombre, consola `imgdupe`): no entran en la 3.0.0; se añaden después, cada una
  con su REQ.
- **Nada de sobreingeniería** (`CLAUDE.md` §1.11).
- Se mantiene la política de datos: las pruebas y demos no tocan carpetas reales, y eliminar
  va a la Papelera por defecto, como en DCP.

## 2. Qué pasa con lo anterior

| Elemento | Estado |
|----------|--------|
| Plan v2.0 | Superado. Sus decisiones DC-01, 02, 03, 05, 06, 07 siguen cerradas y valen aquí |
| REQ-001/002/003 | Históricos de 2.x |
| REQ-004 (tests sobre el código 2.x) | Implementado en una rama sin commit; **no forma parte de la 3.0**. Destino en DC-11 |
| REQ-005 (dependencias fijas) | Absorbido por REQ-006: el proyecto nuevo nace con versiones fijas |
| REQ-006…035 | Su **definición funcional (§3) y sus decisiones (§5) valen**: salen de la SPEC. Quedan **sin efecto** las secciones "Problemas" (citan código 2.x), toda referencia a módulos existentes en "Diseño técnico" y todo "se conserva". Cada REQ se reescribe como v2.0 justo antes de implementarlo |

## 3. Estructura del código nuevo

Lo mínimo, dos capas:

```
codigo_fuente/
├── main.py          arranque, nombre y versión
├── core/            sin interfaz: recorrer, comparar, agrupar, marcar, acciones
├── gui/             PySide6: ventana, tema, una pantalla por archivo
├── tests/           pytest, se escribe con cada REQ
├── demos/           una demo por pantalla (`demo.py N --foto --cerrar`)
└── requirements.txt versiones exactas
```

`core/` no importa `gui/` ni PySide6. Cada regla que decide qué se marca, mueve o elimina vive
en `core/` y tiene test.

## 4. Fases

Primero una ventana comparable con DCP; después el flujo completo en Modo Regular; luego el
resto. Cada fase termina con tests en verde y una demo.

| Fase | Contenido | REQ |
|------|-----------|-----|
| F1 | **Base**: proyecto PySide6, tema claro desde `design-tokens.json`, componentes, ventana con la banda de pestañas | 006, 007, 008 |
| F2 | **Flujo mínimo, Modo Regular**: Criterios (contenido exacto, métodos hash) → Ubicación → Buscando → lista de Archivos duplicados | 010, 013, 015, 016 |
| F3 | **Revisar**: Asistente y protección, menú contextual y atajos, filtros, paneles laterales | 019, 018, 017, 020 |
| F4 | **Actuar**: eliminar, mover/copiar, renombrar, vincular, exportar | 022, 023, 024 |
| F5 | **Carpetas Duplicadas** | 021 |
| F6 | **Resto de Criterios**: más opciones y filtros, imagen, audio, vídeo, metadatos, Contenido Similar | 011, 012, 032, 030 |
| F7 | **Resto de Ubicación e Inicio**: opciones avanzadas e ignorados, Zip, Inicio, importar CSV, carpetas virtuales | 014, 029, 009, 031, 028 |
| F8 | **Herramientas y Opciones**: herramientas, opciones y registro, idiomas, licencia/actualizaciones, sonidos/barra/zoom | 025, 026, 033, 034, 035 |
| F9 | **Cierre**: documentación, 3.0.0, `.exe`, tag | 027 |

## 5. Decisiones

| ID | Decisión | Resolución |
|----|----------|------------|
| DC-10 | Dónde vive el código nuevo | **CERRADA** (usuario 2026-12-06): "el fuente actual se va a git como está, se crea uno nuevo para la versión nueva". Proyecto nuevo en `codigo_fuente_v3/` con git propio; `codigo_fuente/` (2.x) no se toca más |
| DC-11 | Rama `feature/REQ-004-…` (tests sobre 2.x, sin commit) | **CERRADA** (usuario 2026-12-06): "no se mantiene el código viejo, eso ya es legacy". No se commitea; rama borrada, cambios en un `git stash`. `codigo_fuente/` queda en `main` = `origin/main`, sin más trabajo |
| DC-12 | Archivos de 2.x en el equipo (`ui.json`, `cache.db`, `_undo_*.json`) | ABIERTA — propuesta: la 3.0 no los lee ni los toca; usa su propia carpeta de datos. `03_contratos/` se reescribe con los formatos nuevos a medida que aparezcan |
| DC-13 | Comparación de imagen, audio y vídeo (F6): la SPEC describe los controles, no los algoritmos de DCP | ABIERTA — propuesta: algoritmos estándar escritos de nuevo (hash perceptual, huella de audio decodificado, miniaturas de vídeo); se detalla en REQ-012 v2.0 |
| DC-04 | Gráfico circular de Buscando | ABIERTA — está en la SPEC §12.2, así que con el criterio de este plan **entra** salvo que el usuario diga lo contrario |

## 6. Criterio de éxito

- Cada pantalla de la SPEC tiene su demo validada por el usuario contra su captura.
- Suite en verde, cobertura ≥ 70 % sobre `core/`.
- Ningún archivo de 2.x en la rama de la 3.0.0.
