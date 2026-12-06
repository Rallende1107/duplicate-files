# REQ-003 — Asistente: reglas de "Seleccionar por grupo" como DCP

| Campo | Valor |
|-------|-------|
| **ID** | REQ-003 |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Caso de uso base** | CU04 Archivos duplicados (sin escribir) |
| **Pantalla / módulo afectado** | Archivos duplicados > Asistente — `gui/app.py` |
| **Captura de referencia** | `originall-lista de duplicados.png` (vista el 2026-12-06; hoy falta en `01_fuente/capturas_dcp/`) |
| **Estándar** | Spec-Driven Development (SDD) |
| **Estado** | IMPLEMENTADA (2026-12-06, `main` sin commit, tests 0/0) — **retroactivo**; D-01…D-04 abiertas |
| **Prioridad** | Alta |
| **Tipo** | función nueva (paridad) |
| **Origen** | plan aprobado por el usuario 2026-12-06 |
| **Depende de** | REQ-001 |

---

## 1. Contexto
"Seleccionar por grupo" era un botón que conservaba según la preferencia de Criterios. DCP
ofrece un alcance y una lista ordenable de reglas de preferencia.

## 2. Problemas
### PROB-01 — Sin reglas configurables
No se podía decidir, por ejemplo, marcar los más antiguos y entre iguales los de ruta más larga.

## 3. Definición funcional
### CAMBIO-01 — Alcance
Desplegable: "Todos menos un archivo en cada grupo" / "Todos los archivos de cada grupo".
### CAMBIO-02 — Reglas
Siete filas con casilla, opción y flechas ▲▼ para ordenar:

| id | Opción inicial (marca primero) | Opción contraria |
|----|--------------------------------|------------------|
| `mod` | Fechas de modificacion mas antiguas | mas recientes |
| `crea` | Fechas de creacion mas antiguas | mas recientes |
| `tam` | Los archivos mas pequeños de cada grupo | mas grandes |
| `nombre` | Nombre de archivo mas largo en cada grupo | mas corto |
| `ruta` | Nombre de ruta mas larga de cada grupo | mas corta |
| `alfa` | campo (Nombre de archivo / Ruta) Menor/vacio | Mayor |
| `texto` | campo (Nombre de archivo / Ruta) Contiene + texto | No contiene |

"Restablecer" vuelve al orden base con todo apagado.
### CAMBIO-03 — Algoritmo
Las reglas activas se aplican en orden. Cada una descarta del grupo de candidatos a conservar
los archivos que más prefiere marcar; el archivo conservado sale de los que quedan. Empates y
el caso sin reglas activas: decide la preferencia de Criterios (`imgdupe.pick_keeper`).
### Casos borde
Regla `texto` con texto vacío → se ignora. Grupo con archivos en ruta protegida → se conservan
los protegidos y se marcan todos los demás (comportamiento anterior). Alcance "Todos" con la
casilla "Dejar siempre 1 archivo por grupo" activa → la protección desmarca uno.
### CAMBIO-04 — Persistencia
Orden y estado de las reglas en `ui.json` (`reglas`).

## 4. Diseño técnico
### 4.1 `gui/app.py`
`_ALCANCES` (`:68`), `_REGLAS` (`:71`), `_reglas_armar` (`:1844`), `_regla_claves` (`:1939`),
`_elegir_por_reglas` (`:1973`), `_marcar_por_grupo` (`:2109`).
La lógica quedó en la GUI; el esquema pide que viva en `core/` (candidato REQ-004).
### 4.2 Contratos
`ui.json`: clave nueva `reglas` (aditiva).
### 4.3 Cache
Sin cambio.
### 4.4 Sin cambios
Menú contextual "marcar todos menos el conservado" y la protección de grupo siguen usando la
preferencia de Criterios.

## 5. Decisiones
| ID | Decisión | Resolución |
|----|----------|------------|
| D-01 | Textos de las opciones contrarias (mas recientes, mas grandes, mas corto…): la captura no los muestra | ABIERTA — propuesta: confirmar con captura de cada desplegable |
| D-02 | Segundo valor del campo en `alfa` y `texto`: se supuso "Ruta" | ABIERTA — ídem |
| D-03 | Alternativa de "Contiene": se supuso "No contiene" | ABIERTA — ídem |
| D-04 | Segunda opción del alcance: se supuso "Todos los archivos de cada grupo" | ABIERTA — ídem |
| D-05 | Sin reglas activas, ¿conservar según Criterios (actual) o el primero del grupo? | ABIERTA — propuesta: mantener Criterios |

## 6. Plan de pruebas (automatizadas)
- **Unit / integración:** ninguna. Deuda: REQ-004 (casos mínimos: cada regla y su contraria,
  dos reglas en orden, empate, texto vacío, grupo con protegido, alcance "Todos").
- **Humo de GUI:** `demos/demo.py 3 --foto --cerrar` termina en 0 (corrido el 2026-12-06).
  Comprobado a ojo en la captura: con `mod` activa, en cada grupo queda sin marcar el archivo
  de fecha más reciente.

## 7. Validación manual (demo)
| # | Comando / paso | Esperado |
|---|----------------|----------|
| 1 | `demos\ver.bat 3` | Abre con "Fechas de modificacion mas antiguas" activa; queda sin marcar el más reciente de cada grupo |
| 2 | Cambiar a "mas recientes" y "Seleccionar por grupo" | Queda sin marcar el más antiguo |
| 3 | Activar `tam` y subirla sobre `mod` con ▲ | Se conserva el más grande; la fecha solo desempata |
| 4 | "Restablecer" y "Seleccionar por grupo" | Conserva según la preferencia de Criterios |

Pendiente del usuario: pasos 1 a 4 y cerrar D-01…D-05.

## 8. Notas de versión
Entra en 2.5.0.
