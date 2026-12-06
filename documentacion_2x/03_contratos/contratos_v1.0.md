# Contratos — v1.0

| Campo | Valor |
|-------|-------|
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Programa** | 2.4.0 + REQ-001/002/003 |
| **Origen** | Leído del código; rutas relativas a `codigo_fuente/` |

## 1. `_undo_*.json` — registro para deshacer

- **Lo escriben:** `core/engine.py:622` (`mover`), `core/engine.py:680` (`renombrar`) y la consola (`imgdupe.py:912`).
- **Lo lee:** `core/engine.py:794` (`deshacer`) y `imgdupe.py --undo`.
- **Nombre:** `_undo_AAAAMMDD_HHMMSS.json`. Al mover queda en la carpeta destino; al renombrar,
  en la carpeta del primer archivo renombrado.
- **Formato:** UTF-8, lista de objetos:

```json
[
  {"from": "G:\\fotos\\a.png", "to": "G:\\_dupes\\G\\fotos\\a.png"}
]
```

- **Deshacer:** mueve cada `to` de vuelta a `from`, recreando la carpeta si falta.
- **Compatibilidad:** las claves `from` y `to` no se renombran ni se quitan. Solo se pueden agregar claves.
- Eliminar no deja undo: va a la Papelera de Windows.

## 2. `ui.json` — estado de la interfaz

- **Ruta:** `%APPDATA%\Duplicate Files\ui.json` (`gui/app.py`, constante `_UI_JSON`).
- **Lo leen y escriben:** `_ui_cargar` / `_ui_guardar` en `gui/app.py`.

```json
{
  "ancho": 300,
  "visible": true,
  "panel": "asistente",
  "secciones": {"grupo": true, "texto": false, "ubicacion": false},
  "preview_modo": "imagen",
  "reglas": [
    {"id": "mod", "on": true, "op": "Fechas de modificacion mas antiguas",
     "campo": "Nombre de archivo", "texto": ""}
  ]
}
```

| Clave | Valores | Por defecto |
|-------|---------|-------------|
| `ancho` | ancho del panel acoplado, 150 a 900 | 300 |
| `visible` | panel abierto o cerrado | `true` |
| `panel` | `asistente` / `preview` | `asistente` |
| `secciones` | secciones del Asistente abiertas | solo `grupo` |
| `preview_modo` | `imagen` / `grupo` | `imagen` |
| `reglas` | orden y estado de las reglas de "Seleccionar por grupo"; ids `mod`, `crea`, `tam`, `nombre`, `ruta`, `alfa`, `texto` | lista vacía = orden base, todas apagadas |

- **Compatibilidad:** archivo ausente, ilegible, con claves de más o de menos → se usan los
  valores por defecto; nunca impide arrancar.
- `op` guarda el texto visible de la opción: si se cambia un texto, el valor guardado deja de
  reconocerse y vuelve al por defecto (anotado en el backlog).

## 3. `cache.db` — caché de huellas de imagen

- **Ruta:** `~\.imgdupe\cache.db` (`core/engine.py:203`). SQLite.
- **Clase:** `imgdupe.py:347` (`Cache`).

```sql
CREATE TABLE IF NOT EXISTS f(
  path TEXT PRIMARY KEY, size INT, mtime_ns INT,
  w INT, h INT, sha TEXT, dh TEXT, ph TEXT, nvar INT)
```

- `dh` y `ph`: hashes en hexadecimal separados por coma, uno por variante (rotaciones). `nvar`: cuántas variantes hay.
- **Validez de una entrada:** mismo `size` y `mtime_ns`, y `nvar` suficiente; si no, se recalcula.
- **Sin número de versión de esquema.** Si cambia el cálculo de los hashes, las entradas viejas
  se reutilizarían como válidas (anotado en el backlog).
- Si no se puede abrir, el programa sigue sin caché.

## 4. CSV de resultados

- `core/engine.py:779` (`exportar_csv`). UTF-8 con BOM, separador `;`.
- Columnas: `grupo;marcado;ruta;bytes;modificado;detalle`. `marcado` es `SI` o `no`;
  `modificado` es `AAAA-MM-DD HH:MM`.
- Cambios permitidos: agregar columnas al final.

## 5. Informe HTML

- `imgdupe.py:632` (`write_html`). Archivo autónomo con miniaturas. Sin formato estable
  prometido: es para leer, no para procesar.

## 6. Consola `imgdupe.py`

- `imgdupe.py:690` (`main`). Manual en `codigo_fuente/LEEME.md`.
- Argumentos que no se quitan ni se renombran: `--keep`, `--prefer`,
  `--html`, `--undo`, `--apply`.
