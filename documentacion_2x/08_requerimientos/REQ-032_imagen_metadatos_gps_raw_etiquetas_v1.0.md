# REQ-032 — Metadatos: hora de captura, GPS, RAW y etiquetas para comparar

| Campo | Valor |
|-------|-------|
| **ID** | REQ-032 |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Caso de uso base** | CU02 Criterios de análisis |
| **Pantalla / módulo afectado** | `gui/pantallas/criterios.py`, `core/metadatos.py` (nuevo), `core/media.py`, `imgdupe.py` |
| **Captura de referencia** | `SPEC.md` §4.2 (modos de imagen, audio y vídeo; "Raw image support"); `screenshots/03-criterios-imagen.png`, `04`, `05` |
| **Estándar** | Spec-Driven Development (SDD) |
| **Estado** | DRAFT |
| **Prioridad** | Baja |
| **Tipo** | función nueva |
| **Origen** | indicación del usuario 2026-12-06 (plan DC-05) |
| **Depende de** | REQ-012 |

---

## 1. Contexto
REQ-012 deja las etiquetas en "Solo mostrar" y sin hora de captura, GPS ni RAW. Este REQ los
completa.

## 2. Problemas
### PROB-01 — Sin lectura de metadatos
El motor no lee EXIF ni etiquetas de audio/vídeo para agrupar (`imgdupe.py:323`, `Rec`).
### PROB-02 — RAW
Pillow no abre la mayoría de formatos RAW.

## 3. Definición funcional
### CAMBIO-01 — Agrupar por hora de captura
Casilla (desmarcada) + tolerancia (2 s): criterio adicional; dos imágenes solo coinciden si su
fecha de captura difiere menos que la tolerancia.
### CAMBIO-02 — Agrupar por ubicación GPS
Casilla (desmarcada) + distancia (1 m).
### CAMBIO-03 — RAW
"Raw image support" en Filtros (incluye extensiones RAW) y "Hacer coincidir imágenes RAW
similares usando el JPG incrustado [más rápido]" (marcada).
### CAMBIO-04 — Etiquetas con uso
El desplegable de uso de cada etiqueta gana, además de "Solo mostrar", los usos de comparación
(D-01).
### Casos borde
Imagen sin EXIF: no cumple un criterio de captura o GPS marcado, y se registra. RAW sin JPG
incrustado: se salta con aviso si no hay decodificador.

## 4. Diseño técnico
### 4.1 `core/metadatos.py`
EXIF con Pillow; etiquetas de audio y vídeo con FFmpeg (`ffprobe` no viene en
`imageio-ffmpeg`: D-03). RAW: extracción del JPG incrustado.
### 4.2 Contratos
`ui.json`: claves nuevas.
### 4.3 Cache
Columnas nuevas (fecha de captura, GPS) con versión de esquema; las entradas viejas se
recalculan, no se reutilizan (cierra el 🟡 del backlog sobre `cache.db` sin versión).
### 4.4 Sin cambios
Huellas visuales.

## 5. Decisiones
| ID | Decisión | Resolución |
|----|----------|------------|
| D-01 | Usos de una etiqueta además de "Solo mostrar" (desplegable no desplegado en la SPEC) | ABIERTA — **necesita captura** del desplegable; propuesta: "Debe coincidir" |
| D-02 | RAW sin JPG incrustado | ABIERTA — propuesta: librería `rawpy` fijada; si no se quiere la dependencia, se saltan |
| D-03 | Lectura de etiquetas de audio/vídeo | ABIERTA — propuesta: librería `mutagen` para audio; para vídeo, la salida de `ffmpeg -i` |

## 6. Plan de pruebas (automatizadas)
- **Unit `tests/test_metadatos.py`**: tolerancia de captura (dentro, límite, fuera, sin EXIF);
  distancia GPS; etiqueta que debe coincidir.
- **Integración**: imágenes generadas con EXIF distinto se separan con la casilla marcada.
- **Humo de GUI**: `demos/demo.py 14 --foto --cerrar`.

## 7. Validación manual (demo)
| # | Comando / paso | Esperado |
|---|----------------|----------|
| 1 | `demos\ver.bat 14`, modo imagen, junto a `03-criterios-imagen.png` | Todos los controles de la captura |

## 8. Notas de versión
Agrupar por hora de captura y GPS; soporte RAW.
