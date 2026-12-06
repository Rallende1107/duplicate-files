# REQ-034 — Registro, licencia y comprobación de actualizaciones

| Campo | Valor |
|-------|-------|
| **ID** | REQ-034 |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Caso de uso base** | CU01 Inicio, CU09 Opciones |
| **Pantalla / módulo afectado** | `gui/pantallas/inicio.py`, `gui/pantallas/opciones.py`, `core/actualizaciones.py` (nuevo) |
| **Captura de referencia** | `SPEC.md` §4.1, §4.9 (General y Acerca de); `screenshots/01-inicio.png`, `12d-opciones-acerca-de.png`. Diálogo "Registro": no visto (§11) |
| **Estándar** | Spec-Driven Development (SDD) |
| **Estado** | DRAFT — **bloqueado por D-01 y D-02** |
| **Prioridad** | Baja |
| **Tipo** | función nueva |
| **Origen** | indicación del usuario 2026-12-06 (plan DC-05) |
| **Depende de** | REQ-009, REQ-026 |

---

## 1. Contexto
DCP es un producto comercial: muestra una insignia de licencia, un botón "Registro",
"Buscar actualizaciones" y la casilla "Comprobar automáticamente si hay nuevas versiones".
Duplicate Files es un programa propio, sin servidor de licencias ni sitio de publicación, y su
repo no tiene remoto.

## 2. Problemas
### PROB-01 — No existe
Nada de esto está en `gui/app.py:3761`.
### PROB-02 — No hay contra qué registrar ni de dónde actualizar
Para copiar el comportamiento hace falta decidir qué significan aquí "licencia" y "nueva versión".

## 3. Definición funcional
### CAMBIO-01 — Elementos visibles
Insignia verde azulada junto a la versión, botón "Registro", botón "Buscar actualizaciones",
casilla de comprobación automática; en los lugares de la captura.
### CAMBIO-02 — Comportamiento
Según D-01 y D-02.
### Casos borde
Sin conexión: "Buscar actualizaciones" informa y no bloquea. La comprobación automática nunca
retrasa el arranque.

## 4. Diseño técnico
### 4.1 `core/actualizaciones.py`
Consulta de solo lectura a la dirección que fije D-02; compara con `__version__`.
### 4.2 Contratos
`ui.json`: `comprobar_actualizaciones`. Según D-01, datos de registro.
### 4.3 Cache
Sin cambio.
### 4.4 Sin cambios
El programa no envía datos del usuario ni de sus archivos a ningún servicio.

## 5. Decisiones
| ID | Decisión | Resolución |
|----|----------|------------|
| D-01 | Qué es "Registro / licencia" en un programa propio | ABIERTA — opciones: (a) insignia fija "Uso personal" y "Registro" abre un diálogo con nombre del usuario, guardado solo en local; (b) sistema real de claves, que exige definir quién las emite. Propuesta: (a) |
| D-02 | De dónde se comprueba la versión | ABIERTA — hoy no hay remoto ni sitio. Opciones: (a) publicar el repo y consultar sus versiones publicadas; (b) una carpeta o dirección que indique el usuario; (c) dejar el botón visible e informar "no hay un origen de actualizaciones configurado". Propuesta: (c) hasta que exista (a) |
| D-03 | Valor por defecto de la comprobación automática (DCP: sí) | ABIERTA — propuesta: sí solo cuando haya un origen configurado |

## 6. Plan de pruebas (automatizadas)
- **Unit**: comparación de versiones (`3.0.0` < `3.0.1` < `3.1.0`); sin origen configurado
  devuelve el estado "sin origen"; error de red no lanza. Sin llamadas de red reales en la suite.
- **Humo de GUI**: `demos/demo.py 21 --foto --cerrar` en "Acerca de".

## 7. Validación manual (demo)
| # | Comando / paso | Esperado |
|---|----------------|----------|
| 1 | `demos\ver.bat 21` → Acerca de, junto a `12d-opciones-acerca-de.png` | Mismos elementos |

## 8. Notas de versión
Se define al cerrar D-01 y D-02.
