# PLAN — Paridad con DCP y adopción del esquema SDD — v1.0

> **SUPERADO** el 2026-12-06 por [PLAN_paridad_dcp_v2.0](PLAN_paridad_dcp_v2.0.md). Se conserva
> como histórico. Los candidatos REQ-004…009 de este plan no tuvieron spec; la numeración
> vigente es la del plan v2.0.

| Campo | Valor |
|-------|-------|
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Reemplaza a** | `09_archivo/PLAN-v3.md` (2026-09-07) y el plan de demos aprobado el 2026-12-06 |
| **Meta** | Vista "Archivos duplicados" copia de DCP, publicada como 2.5.0, con el proyecto cumpliendo `CLAUDE.md` |

## Método

Cada fase termina en una **demo real** (`demos\ver.bat N`) que el usuario mira y compara con
DCP. Donde no hay captura de DCP, la demo trae dos variantes para elegir.

## Fases

| Fase | Contenido | REQ | Estado |
|------|-----------|-----|--------|
| F0 | Base de demos + panel acoplado | REQ-001 | Implementada 2026-12-06; falta validación del usuario |
| F1 | Vista previa lateral, dos variantes | REQ-002 | Implementada 2026-12-06; falta elegir variante |
| F2 | Reglas del Asistente | REQ-003 | Implementada 2026-12-06; faltan confirmar textos |
| F3 | **Adopción del esquema**: estructura de carpetas, git en `codigo_fuente/`, contratos | — | Hecha 2026-12-06 |
| F4 | Tests + reglas a `core/` + test de arquitectura | REQ-004 (candidato) | Pendiente — siguiente |
| F5 | Dependencias con versión exacta | REQ-005 (candidato) | Pendiente |
| F6 | Ventana Previsualizar según F1 | REQ-006 (candidato) | Bloqueada por REQ-002 D-01 |
| F7 | Lista como DCP: bandas, tres vistas, Vista, Filtros | REQ-007 (candidato) | Pendiente |
| F8 | Dividir `gui/app.py` por pantallas | REQ-008 (candidato) | Después de F4 |
| F9 | README, versión 2.5.0, `.exe`, tag | REQ-009 (candidato) | Cierre |

Heredado de PLAN-v3 y fuera de este plan: bloque 3 (árbol de carpetas en Ubicación), "Buscar
únicos" y "Grupos de carpetas".

## Decisiones del plan

| ID | Decisión | Resolución |
|----|----------|------------|
| DC-01 | Validar con demos reales en vez de esperar capturas | **CERRADA** (usuario 2026-12-06) |
| DC-02 | Estructura del esquema en la raíz y código en `codigo_fuente/` | **CERRADA** (usuario 2026-12-06) |
| DC-03 | Qué hacer con los cambios sin commit del repo (los de hoy y los anteriores) | ABIERTA — propuesta: un commit "estado previo a SDD" con lo anterior al 2026-12-06 y un commit por REQ-001/002/003; hoy están mezclados en los mismos archivos, así que la alternativa realista es **un solo commit** que cite los tres REQ |
| DC-04 | ¿F4 (tests) antes que seguir con paridad (F6, F7)? | ABIERTA — propuesta: sí; el esquema exige `N/N` para cerrar cualquier REQ |

## Riesgos

| Riesgo | Mitigación |
|--------|------------|
| Sin capturas de DCP se copia de memoria | Demos con variantes; cada supuesto queda como `D-NN` abierta |
| Mover reglas a `core/` sin tests previos rompe el marcado | F4 escribe primero los tests sobre el comportamiento actual y después mueve |
| `.exe` desactualizado respecto del código | Recompilar solo en F9 o cuando el usuario lo pida, y decirlo |

## Criterio de éxito

- Demos 0 a N validadas por el usuario contra DCP.
- Suite pytest en verde con cobertura ≥ 70 % sobre `imgdupe.py` y `core/`.
- REQ-001…009 en `DONE`, `main` con un commit por REQ y tag `v2.5.0`.
