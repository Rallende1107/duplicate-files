# REQ-033 — Idiomas de la interfaz

| Campo | Valor |
|-------|-------|
| **ID** | REQ-033 |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Caso de uso base** | CU01 Inicio, CU09 Opciones |
| **Pantalla / módulo afectado** | transversal: `gui/textos/` (nuevo), todas las pantallas |
| **Captura de referencia** | `SPEC.md` §4.1 (selector de idioma en Inicio), §4.9 ("Idioma: Español"), §10; `screenshots/01-inicio.png`, `12-opciones.png`. Lista de idiomas: no desplegada |
| **Estándar** | Spec-Driven Development (SDD) |
| **Estado** | DRAFT |
| **Prioridad** | Baja |
| **Tipo** | función nueva |
| **Origen** | indicación del usuario 2026-12-06 (plan DC-05 y DC-06: español por defecto) |
| **Depende de** | REQ-006 (la infraestructura de textos conviene desde F1), REQ-026 |

---

## 1. Contexto
DCP permite cambiar de idioma. El usuario fijó español correcto por defecto.

## 2. Problemas
### PROB-01 — Textos dentro del código
Los textos están escritos en cada pantalla de `gui/app.py`, sin tildes (`CLAUDE.md` §0).

## 3. Definición funcional
### CAMBIO-01 — Catálogo de textos
Ningún texto visible se escribe en una pantalla: se pide por clave a un catálogo. **Esta parte
se aplica desde REQ-006/007** para no tener que recorrer después todas las pantallas.
### CAMBIO-02 — Español por defecto
Español correcto, con tildes, sin las erratas ni las cadenas sin traducir de DCP (SPEC §10).
### CAMBIO-03 — Selector
Desplegable "Idioma" en Opciones > General y en Inicio. Idiomas según D-01.
### Casos borde
Clave sin traducir en un idioma: cae al español. Textos más largos no rompen la disposición.

## 4. Diseño técnico
### 4.1 `gui/textos/`
Un JSON por idioma; función `t("clave")`. Los mensajes del motor y del registro salen de
`core/` como claves con datos, no como frases.
### 4.2 Contratos
`ui.json`: clave `idioma` (`"es"`). Las claves que hoy guardan texto visible
(`gui/app.py:1844`, backlog 🟡) pasan a guardar identificadores, leyendo los valores viejos.
### 4.3 Cache
Sin cambio.
### 4.4 Sin cambios
Consola `imgdupe.py` (sigue en español).

## 5. Decisiones
| ID | Decisión | Resolución |
|----|----------|------------|
| D-01 | Qué idiomas además del español | ABIERTA — propuesta: inglés |
| D-02 | ¿Cambiar de idioma exige reiniciar? | ABIERTA — propuesta: no |
| D-03 | Actualizar `CLAUDE.md` §0 ("textos de la interfaz sin tildes") | ABIERTA — propuesta: sí, queda "español correcto, con tildes" por DC-06 |

## 6. Plan de pruebas (automatizadas)
- **Unit `tests/test_textos.py`**: todas las claves del español existen en cada idioma o caen
  al español; ninguna clave usada en el código falta en el catálogo.
- **Estático**: ningún archivo de `gui/pantallas/` contiene un literal de texto visible.
- **Humo de GUI**: una demo en cada idioma.

## 7. Validación manual (demo)
| # | Comando / paso | Esperado |
|---|----------------|----------|
| 1 | `demos\ver.bat 21`, cambiar idioma | Toda la interfaz cambia |

## 8. Notas de versión
Interfaz en español con tildes; selector de idioma.
