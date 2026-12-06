# REQ-035 — Sonidos de notificación, barra de herramientas y zoom

| Campo | Valor |
|-------|-------|
| **ID** | REQ-035 |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Caso de uso base** | CU09 Opciones |
| **Pantalla / módulo afectado** | `gui/pantallas/opciones.py`, `gui/ventana.py`, `gui/tema.py` |
| **Captura de referencia** | `SPEC.md` §4.9 (General y Tema); `screenshots/12-opciones.png`, `12c-opciones-tema.png`. Barra de herramientas visible: **sin captura** (§11) |
| **Estándar** | Spec-Driven Development (SDD) |
| **Estado** | DRAFT |
| **Prioridad** | Baja |
| **Tipo** | función nueva |
| **Origen** | indicación del usuario 2026-12-06 (plan DC-05) |
| **Depende de** | REQ-007, REQ-008, REQ-026 |

---

## 1. Contexto
Tres opciones de DCP que REQ-026 dejaba sin mostrar.

## 2. Problemas
### PROB-01 — No existen
Ninguna de las tres está en `gui/app.py:3761`.

## 3. Definición funcional
### CAMBIO-01 — Sonidos de notificación (por defecto: sí)
Sonido del sistema al terminar un análisis, al terminar una acción y ante un error.
### CAMBIO-02 — Mostrar barra de herramientas (por defecto: no)
Según D-01.
### CAMBIO-03 — Zoom
Deslizador en Opciones > Tema con valor "(0)" por defecto; cada paso agranda o reduce
tipografía y controles de toda la interfaz. Se aplica con "Aplicar".
### Casos borde
Zoom combinado con el escalado de Windows (175 %): la ventana no excede la pantalla. Equipo
sin dispositivo de sonido: sin error.

## 4. Diseño técnico
### 4.1 Zoom
Factor multiplicado sobre las medidas de los tokens (REQ-007 §4.1).
### 4.2 Contratos
`ui.json`: `sonidos`, `barra_herramientas`, `zoom`. Aditivo.
### 4.3 Cache
Sin cambio.
### 4.4 Sin cambios
Tema de colores.

## 5. Decisiones
| ID | Decisión | Resolución |
|----|----------|------------|
| D-01 | Contenido y posición de la barra de herramientas | ABIERTA — **necesita captura** de DCP con la opción marcada |
| D-02 | Rango y paso del zoom (la SPEC solo vio "(0)") | ABIERTA — propuesta: de −3 a +5, 10 % por paso |
| D-03 | Qué sonidos | ABIERTA — propuesta: los del sistema (información, error), sin archivos propios |

## 6. Plan de pruebas (automatizadas)
- **Unit**: zoom N produce el factor esperado y las medidas de componentes se escalan; con
  sonidos desactivados no se llama al reproductor.
- **Humo de GUI**: `demos/demo.py 21 --foto --cerrar` con zoom +2.

## 7. Validación manual (demo)
| # | Comando / paso | Esperado |
|---|----------------|----------|
| 1 | `demos\ver.bat 21` → Tema, mover el zoom y Aplicar | Toda la interfaz crece sin cortes |

## 8. Notas de versión
Sonidos, barra de herramientas opcional y zoom.
