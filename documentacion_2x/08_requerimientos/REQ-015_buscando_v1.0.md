# REQ-015 — Buscando: resumen, fases, pausa y resultado

| Campo | Valor |
|-------|-------|
| **ID** | REQ-015 |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Caso de uso base** | CU04 Buscando (sin escribir) |
| **Pantalla / módulo afectado** | `gui/pantallas/buscando.py`, `core/engine.py` |
| **Captura de referencia** | `SPEC.md` §4.4, §12.2; `screenshots/07-buscando.png`, `07b-buscando-en-curso.png`, `07c-buscando-terminado.png` |
| **Estándar** | Spec-Driven Development (SDD) |
| **Estado** | DRAFT |
| **Prioridad** | Alta |
| **Tipo** | paridad visual + función nueva |
| **Origen** | plan v2.0 fase F3 |
| **Depende de** | REQ-007, REQ-008, REQ-013 |

---

## 1. Contexto
DCP: fondo `#EFEFEF`, columna izquierda con resumen y controles, columna derecha con el
resultado y la lista de fases.

## 2. Problemas (verificados en código)
### PROB-01 — Una columna
`gui/app.py:939` (`_armar_analizar`) y `:986` (`_armar_progreso`) son dos vistas sucesivas.
### PROB-02 — Sin pausa
El motor admite cancelar (`core/engine.py:148`) pero no pausar.
### PROB-03 — Fases
`gui/app.py:1084` (`_prog_pintar_pasos`): pasos propios, sin barra y contador por fase.

## 3. Definición funcional
### CAMBIO-01 — Columna izquierda
Cabecera `#008B8B` con ▷, icono y nombre del modo. Resumen: "N carpetas de inicio en las
siguientes unidades", modo y método, filtro de extensiones. Casillas: Buscar carpetas
duplicadas (marcada; efecto en REQ-021) · Impedir la suspensión de Windows durante el análisis
· Ir a la pestaña de resultados al finalizar. Botones: **Analizar ahora** (40 px) · Pausa ·
Cancelar · "?".
### CAMBIO-02 — Validación
Caja con borde `#CD5C5C` por cada problema: ruta no válida, sin rutas incluidas, "Ignorar
contenido" sin criterios, FFmpeg ausente. Con avisos bloqueantes el botón no arranca.
### CAMBIO-03 — Columna derecha
Cabecera de resultado ("Analizando…" / ✓ "Análisis terminado" / "Cancelado"); resumen con
icono por línea (archivos analizados en N carpetas y tamaño · grupos · archivos con duplicados
y tamaño · grupos de carpetas · ⓘ siguiente paso); "Tiempo total empleado"; lista de fases.
### CAMBIO-04 — Fases
Una línea por fase: icono, nombre, barra fina `#119393` y contador "hecho / total" en
monoespaciado. Las nuevas se apilan arriba; las terminadas se atenúan a `#80C5C5` y texto gris.
### CAMBIO-05 — Pausa
"Pausa" detiene el trabajo entre archivos y pasa a "Reanudar"; el tiempo deja de contar.
Cancelar durante la pausa cancela.
### CAMBIO-06 — Sin resultados
"No se encontraron archivos duplicados con los criterios de análisis actuales." y la banda de
pestañas pasa a la forma amplia (REQ-008).
### Casos borde
Archivo ilegible: se registra y sigue (fallo blando). Cerrar la ventana durante el análisis:
se cancela primero.

## 4. Diseño técnico
### 4.1 `core/engine.py`
Evento de pausa consultado donde ya se consulta la cancelación. El progreso se publica como
`(fase, hecho, total)`; los nombres de fase los define el motor.
### 4.2 Contratos
`ui.json`: tres casillas nuevas. Aditivo.
### 4.3 Cache
Sin cambio.
### 4.4 Sin cambios
Algoritmos de comparación.

## 5. Decisiones
| ID | Decisión | Resolución |
|----|----------|------------|
| D-01 | Gráfico circular "Tipo de archivo" y pestañas de gráficos | ABIERTA — propuesta: no (plan DC-04; se quitó a pedido del usuario en `6d0b808`). En su lugar, el resumen numérico |
| D-02 | Aspecto de Pausa y Cancelar habilitados y del progreso a medias (SPEC §11: no visto) | ABIERTA — propuesta: botones estándar; se ajusta si el usuario aporta captura de un análisis largo |
| D-03 | Nombres de fase: DCP lista las suyas (hash parcial, caché…) | ABIERTA — propuesta: las fases reales del motor propio, con la misma presentación |
| D-04 | "Ir a resultados al finalizar": valor por defecto | ABIERTA — propuesta: marcada (comportamiento actual) |

## 6. Plan de pruebas (automatizadas)
- **Integración**: pausar deja de avanzar el contador y reanudar termina con los mismos grupos
  que sin pausa; cancelar en pausa termina; el progreso publicado nunca supera el total;
  validación devuelve los avisos esperados para cada configuración inválida.
- **Humo de GUI**: `demos/demo.py 16 --foto --cerrar` (antes, durante con retardo artificial
  en la demo, y después).

## 7. Validación manual (demo)
| # | Comando / paso | Esperado |
|---|----------------|----------|
| 1 | `demos\ver.bat 16` junto a `07-buscando.png` | Dos columnas, botón principal de 40 px |
| 2 | Analizar la muestra | Fases apiladas con barra y contador; resumen como `07c` |
| 3 | Pausa y Reanudar | El contador se detiene y continúa |

## 8. Notas de versión
El análisis se puede pausar; nueva pantalla de progreso.
