# REQ-012 — Criterios de análisis: modos de imagen, audio y vídeo

| Campo | Valor |
|-------|-------|
| **ID** | REQ-012 |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Caso de uso base** | CU02 Criterios de análisis (sin escribir) |
| **Pantalla / módulo afectado** | `gui/pantallas/criterios.py`, `core/media.py` |
| **Captura de referencia** | `SPEC.md` §4.2; `screenshots/03-criterios-imagen.png`, `04-criterios-audio.png`, `05-criterios-video.png` |
| **Estándar** | Spec-Driven Development (SDD) |
| **Estado** | DRAFT |
| **Prioridad** | Media |
| **Tipo** | paridad visual + función nueva |
| **Origen** | plan v2.0 fase F2 |
| **Depende de** | REQ-010 |

---

## 1. Contexto
Cada modo de DCP tiene un desplegable de coincidencia, casillas propias y una lista editable
de etiquetas (metadatos) que se pueden mostrar como columnas o usar para comparar.

## 2. Problemas (verificados en código)
### PROB-01 — Un desplegable por modo
`gui/app.py:399` (Imagen), `:434` (Audio), `:455` (Vídeo): sin duración, tolerancia ni etiquetas.
### PROB-02 — Niveles de imagen propios
Los niveles del motor visual (incluido "Exactitud visual") y "girado/volteado" son mejoras
propias que no existen en DCP y deben conservarse (plan §6).

## 3. Definición funcional
### CAMBIO-01 — Modo de imagen
Desplegable "Fotografía similar" con los niveles propios, encabezado por "Coincidencia exacta";
casillas propias de girado/volteado; "Usar ajustes de imagen en caché" (marcada). Hora de
captura, GPS y RAW según D-01.
### CAMBIO-02 — Modo de audio
Desplegable de coincidencia (por defecto "Compara los primeros 2 minutos") · "Coincidir
duración" (desmarcada) · "Tolerancia (h:m:s)" 00:00:05, habilitada solo con la casilla.
### CAMBIO-03 — Modo de vídeo
Desplegable (por defecto "Coincidir miniaturas") · "Coincidir duración" (marcada) ·
"Tolerancia" 00:00:00.000.
### CAMBIO-04 — Etiquetas
Lista editable por modo: [✕] [campo ▾] [uso ▾] y "+ Agregar". Alcance según D-02.
### Casos borde
FFmpeg no disponible: los modos de audio y vídeo muestran una línea informativa y Buscando
avisa. Archivo sin duración legible: no cumple "coincidir duración" y se registra.

## 4. Diseño técnico
### 4.1 `core/media.py`
Duración como criterio adicional de agrupado con tolerancia.
### 4.2 Contratos
`ui.json`: claves nuevas, aditivas.
### 4.3 Cache
Si la duración se guarda en caché, columna nueva con migración declarada al implementar; si
no, sin cambio.
### 4.4 Sin cambios
Algoritmos de huella de imagen, audio y vídeo.

## 5. Decisiones
| ID | Decisión | Resolución |
|----|----------|------------|
| D-01 | Hora de captura, GPS, RAW incrustado | **CERRADA** (usuario 2026-12-06): entran, en REQ-032 |
| D-04 | Valores por defecto y niveles propios | **CERRADA** (usuario 2026-12-06, plan DC-07): por defecto los de DCP ("Coincidencia exacta" en imagen). El nivel propio "Exactitud visual" se añade después; **a confirmar** si "después" es dentro de este REQ (como opción extra del desplegable, propuesta) o en un REQ posterior. El motor visual no se elimina en ningún caso |
| D-02 | Etiquetas (metadatos): la SPEC solo vio el uso "Solo mostrar" | ABIERTA — propuesta: solo "Solo mostrar" (columnas extra en la lista, REQ-016), con los campos que Pillow y FFmpeg entregan; comparar por etiqueta queda fuera |
| D-03 | Contenido de los desplegables de audio y vídeo (SPEC: solo el valor por defecto) | ABIERTA — propuesta: los niveles que el motor ya ofrece, con el nombre de DCP para el que coincida |

## 6. Plan de pruebas (automatizadas)
- **Unit**: tolerancia de duración (dentro, en el límite, fuera; sin duración).
- **Integración** (requiere FFmpeg; si falta, se reporta como omitida): dos audios iguales con
  distinta duración se separan con "Coincidir duración".
- **Humo de GUI**: `demos/demo.py 14 --foto --cerrar` en cada modo.

## 7. Validación manual (demo)
| # | Comando / paso | Esperado |
|---|----------------|----------|
| 1 | `demos\ver.bat 14`, modo imagen, junto a `03-criterios-imagen.png` | Misma disposición; niveles propios presentes |
| 2 | Modo audio: marcar "Coincidir duración" | Se habilita la tolerancia |

## 8. Notas de versión
Coincidencia por duración en audio y vídeo; etiquetas como columnas.
