# CLAUDE.md — Esquema de trabajo SDD (Spec-Driven Development) — Duplicate Files

> Adaptación de `Esquema_sdd_v1.0.md` (Java + hexagonal + OpenAPI + Flyway) a este proyecto:
> aplicación de escritorio en Python, sin API, sin base de datos de negocio y sin consumidores
> externos. Versión 1.0-python — 2026-12-06. Todo lo que está aquí son **instrucciones
> vinculantes** para Claude Code.
>
> Qué cambió respecto del esquema original: tabla de equivalencias en la §13.

---

## 0. Identidad del proyecto

| Campo | Valor |
|-------|-------|
| **Proyecto** | Duplicate Files — buscador de archivos duplicados (regular, imagen, audio, video) con interfaz copiada de Duplicate Cleaner Pro (DCP) |
| **Fuente primaria** | `01_fuente/` — `SPEC.md` (DCP 5.28, pantalla por pantalla), `design-tokens.json`, capturas en `screenshots/` + documento maestro de paridad `paridad_dcp_vX.Y.md` (QUÉ construir). Las capturas muestran rutas reales del equipo: no se copian a specs, demos ni commits |
| **Repo de código** | `codigo_fuente/` (subcarpeta de este folder; git propio; remoto `origin` en GitHub, `duplicate-files`, creado por el usuario el 2026-12-06). Toda ruta de código de este archivo (`gui/app.py`, `core/`, `demos/`, `main.py`…) es relativa a `codigo_fuente/`, y los comandos se corren desde ahí |
| **Stack** | Python 3.15 · CustomTkinter · Pillow · numpy · imageio-ffmpeg · send2trash · tkinterdnd2 · PyInstaller |
| **Entorno** | `codigo_fuente/.venv`. El Python del sistema no tiene las dependencias |
| **Contratos** | `03_contratos/` — formatos que persisten o salen del programa: `_undo_*.json`, `ui.json`, `cache.db`, CSV, informe HTML, CLI de `imgdupe.py` |
| **Política de datos** | El programa borra y mueve archivos del usuario: toda acción destructiva va a la Papelera o deja `_undo_*.json`. Claude nunca ejecuta acciones destructivas sobre carpetas reales del usuario |
| **Versión** | Única en `main.py` (`__version__`); la leen la GUI, `imgdupe` y `DuplicateFiles.spec` |
| **Rama de integración** | `main` (ver §7) |
| **Idioma de trabajo** | Español (specs, commits, README, memoria). Textos de la interfaz sin tildes, como están hoy |

---

## 1. Principios rectores (reglas duras para Claude)

1. **Todo cambio de código nace de una spec REQ.** Flujo obligatorio:
   `hallazgo → conversación → indicación explícita del usuario → spec REQ-NNN en 08_requerimientos/ → implementación`.
   Nunca editar código productivo por iniciativa propia. Ante un fix "obvio": describir el hallazgo
   con evidencia (`archivo:línea`) y, si ayuda, preparar el diff como propuesta en el scratchpad;
   luego esperar la indicación.
2. **La fuente primaria manda.** Al copiar una pantalla o un comportamiento de DCP, mirar SIEMPRE
   la sección de `01_fuente/SPEC.md` y su captura en `01_fuente/screenshots/`. Lo que la SPEC
   marca "no explorado" (§11) cuenta como sin captura. Si no hay captura de esa
   pantalla, pedirla o marcar el punto como supuesto en la spec (`D-NN` abierta); no copiar
   de memoria.
3. **Verificar en el código real, no asumir.** Sin cita `archivo:línea` es hipótesis, no hallazgo.
4. **Commit solo con aprobación previa.** Antes de `git commit` mostrar el mensaje completo
   propuesto y esperar el OK. `push` también se consulta.
5. **Reparto de responsabilidades fijo** (§5): el usuario mantiene la fuente (capturas de DCP y
   qué se copia); Claude mantiene código, tests, demos, contratos y documentación.
6. **No romper formatos ya escritos en disco.** Un `_undo_*.json`, `ui.json` o `cache.db` creado
   por una versión anterior debe seguir funcionando, o la spec declara la migración.
7. **No controlar el navegador ni el escritorio del usuario.** La interfaz se verifica con
   `demos/demo.py N --foto --cerrar`, que abre la app real y captura solo su ventana. Las
   capturas no deben incluir otras ventanas del usuario.
8. **Política de datos** (§0): pruebas y demos trabajan sobre `demos/muestras/` o carpetas
   temporales. Una carpeta real del usuario solo se analiza (lectura) si él la indica; nunca se
   elimina, mueve ni renombra nada en ella desde una sesión de Claude.
9. **Fechas absolutas** siempre (`2026-12-06`, nunca "ayer"). Cada decisión queda con fecha y
   con quién la tomó.
12. **La versión 3 se escribe desde cero** (usuario, 2026-12-06). Vive en `codigo_fuente_v3/`
    (git propio, `.venv` propio); `codigo_fuente/` es la 2.x y queda como está. No se reutiliza código de la
    2.4.0 (ni `gui/`, ni `core/`, ni `imgdupe.py`): se implementa `01_fuente/SPEC.md`. Las
    mejoras propias de 2.x se añaden después, cada una con su REQ. Plan vigente:
    `08_requerimientos/PLAN_version_3_desde_cero_v3.0.md`. Donde este archivo describa el
    stack o las capas de 2.x (§0, §2, §8, §14), manda ese plan.
11. **Nada de sobreingeniería** (usuario, 2026-12-06). Se construye lo que pide el REQ en curso
    con la solución más simple que funcione: sin capas, abstracciones, opciones de
    configuración ni dependencias "por si acaso"; sin generalizar para un caso que todavía no
    existe. Si una spec pide más de lo necesario, se recorta la spec antes de implementar y se
    avisa.
10. **Reportar con fidelidad.** Si la suite falla, decirlo con la salida; si un paso se omitió,
    decirlo; conteo de tests explícito (`38/38`). Si el `.exe` no se recompiló, decirlo.

---

## 2. Estructura del folder del proyecto

El folder raíz es el **repositorio de documentación** (sin git por ahora); el código vive en la
subcarpeta `codigo_fuente/` con su propio `.git`.

```
gui-duplicate-files/
├── CLAUDE.md                 ← este archivo
├── README.md                 ← índice maestro: estructura, fuentes de verdad, orden de lectura
├── 01_fuente/                SPEC.md, design-tokens.json, screenshots/ y paridad_dcp_vX.Y.md
├── 02_casos_de_uso/          una spec por pantalla o flujo (CU01 Criterios … CUnn) + README con el flujo general
├── 03_contratos/             formatos persistidos y CLI (ver §8)
├── 07_desarrollo/            guías del equipo: esquema original, build, cómo correr demos
├── 08_requerimientos/        ★ specs SDD (REQ-NNN), planes maestros (PLAN_*), prompts (PROMPT_*)
├── 09_archivo/               material superado (planes viejos, capturas "nuestro-*" antiguas)
├── 10_commits_mensaje/       un archivo por commit con su mensaje (propuesto → aprobado → commiteado)
└── codigo_fuente/            ★ repo de código (git propio)
    ├── README.md             estado real: funciones, estructura, build, conteo de tests
    ├── LEEME.md              manual de la consola (imgdupe.py)
    ├── main.py               arranque + nombre y versión únicos
    ├── imgdupe.py            motor (dominio): hashes, SSIM, agrupado, CLI independiente
    ├── core/                 aplicación: engine.py (búsqueda con progreso/cancelación, acciones con undo), media.py
    ├── gui/                  interfaz: app.py, theme.py
    ├── tests/                pytest (unit, integración, humo de GUI)
    ├── demos/                demo.py + ver.bat (demos reales por pantalla); muestras/ y capturas/ no se versionan
    ├── assets/               icono
    ├── DuplicateFiles.spec   build de PyInstaller
    └── requirements.txt
```

Reglas:
- Se conserva la numeración del esquema original; `04_datos`, `05_integraciones` y
  `06_formulario` no existen aquí (§13). No se renumera.
- `README.md` raíz trae siempre: estructura, tabla por carpeta con archivo/descripción/estado
  (Vigente / Superado / Histórico), orden de lectura y la jerarquía de fuentes de verdad (§3).
- `codigo_fuente/README.md` trae el **estado real** (modos, pantallas, atajos, build, conteo de
  tests) y referencia a `../08_requerimientos/`. Se actualiza al cerrar cada REQ.

---

## 3. Jerarquía de fuentes de verdad

Cuando dos fuentes se contradicen, prevalece la de mayor prioridad:

1. `01_fuente/` — capturas de DCP y documento de paridad (qué copiar y qué no).
2. `03_contratos/` — formatos persistidos y CLI.
3. `08_requerimientos/REQ-*.md` — decisiones y alcance de cada cambio.
4. `02_casos_de_uso/CU*.md` — specs por pantalla (derivan de la fuente).
5. Código — estado actual de la implementación.

Matiz: la meta es copiar DCP, **salvo** las mejoras propias declaradas en el documento de
paridad (motor visual con verificación fina, resaltado de diferencias, protección "dejar
siempre 1 archivo por grupo"). Esas no se eliminan por parecerse más a DCP.

---

## 4. Specs SDD en `08_requerimientos/`

### 4.1 Convenciones de archivo
- **Nombre:** `REQ-NNN_<slug_snake_case>_vX.Y.md` (ej. `REQ-004_lista_bandas_vistas_filtros_v1.0.md`).
- **Numeración:** correlativa, tres dígitos, **sin reutilizar IDs**.
- **Versionado:** una nueva versión es **un archivo nuevo**; la anterior se conserva.
  Cambio menor de alcance = `+0.1`; cambio de criterio = `+1.0`.
- **Cambios internos:** `CAMBIO-NN`. Problemas verificados: `PROB-NN`.
  Decisiones: `D-NN` con resolución `ABIERTA` / `CERRADA (quién, fecha)`.
- **Estados:** `DRAFT → READY → IN PROGRESS → IMPLEMENTADA (fecha, rama, tests N/N) → DONE (mergeado)`.
- **Planes maestros:** `PLAN_<programa>_vX.Y.md` (fases, decisiones `DC-NN`, riesgos, criterio de éxito).
- **Prompts reutilizables:** `PROMPT_<tarea>.md` (ej. comparar una pantalla contra su captura de DCP).

### 4.2 Plantilla de spec (copiar tal cual)

```markdown
# REQ-NNN — <Título en una línea>

| Campo | Valor |
|-------|-------|
| **ID** | REQ-NNN |
| **Versión** | 1.0 |
| **Fecha** | AAAA-MM-DD |
| **Caso de uso base** | <CU o REQ del que deriva> |
| **Pantalla / módulo afectado** | <Resultados > Asistente / core.engine / imgdupe / transversal> |
| **Captura de referencia** | `01_fuente/SPEC.md` §x.y + `01_fuente/screenshots/<archivo>.png` (o "sin captura: supuestos en D-NN") |
| **Estándar** | Spec-Driven Development (SDD) |
| **Estado** | DRAFT |
| **Prioridad** | Alta / Media / Baja — <por qué> |
| **Tipo** | <paridad visual / función nueva / corrección / refactor sin cambio funcional / build> |
| **Origen** | <indicación del usuario AAAA-MM-DD / comparación con captura / hallazgo en demo> |
| **Depende de** | REQ-xxx |

---

## 1. Contexto
Qué existe hoy y por qué se abre el REQ. Citar captura y código (`gui/app.py:línea`).

## 2. Problemas (verificados en código)
### PROB-01 — <título>
Evidencia con `archivo:línea`. Qué pasa y qué debería pasar.

## 3. Definición funcional
### CAMBIO-01 — <título>
Comportamiento esperado, casos borde (sin resultados, grupo de 1, ruta protegida, archivo
ilegible, panel al ancho mínimo, escalado de Windows 175 %).

## 4. Diseño técnico
### 4.1 <módulo / función afectada>
### 4.2 Contratos  — formatos persistidos o CLI que cambian; compatibilidad con archivos ya escritos; o "sin cambio"
### 4.3 Cache  — cambio de esquema de `cache.db` y cómo se migra o invalida; o "sin cambio"
### 4.4 Sin cambios  — lo que explícitamente NO se toca

## 5. Decisiones
| ID | Decisión | Resolución |
|----|----------|------------|
| D-01 | ¿…? | **CERRADA** (usuario AAAA-MM-DD): … |
| D-02 | ¿…? | ABIERTA — propuesta: … |

## 6. Plan de pruebas (automatizadas)
- **Unit (`tests/test_xxx.py`)**: casos nombrados.
- **Integración (motor sobre carpeta temporal)**: casos nombrados; "sin cambios" si aplica.
- **Humo de GUI**: qué demo corre y qué se comprueba.

## 7. Validación manual (demo)
| # | Comando / paso | Esperado |
|---|----------------|----------|
| 1 | `demos\ver.bat N` … | … |

## 8. Notas de versión
Qué cambia para quien usa el programa (README, LEEME, versión en `main.py`).
```

### 4.3 Índice `08_requerimientos/README.md`
Contiene: convenciones, reparto de responsabilidades, planes maestros, **tabla índice** y
**backlog detectado**.

Fila del índice:
```markdown
| [REQ-NNN](REQ-NNN_slug_v1.0.md) | Título corto | Pantalla / módulo | Prioridad | **DONE** (AAAA-MM-DD, v2.5.0) |
```

Backlog detectado: tabla `Pantalla | Hallazgo | Severidad`
(🔴 Rompe algo · 🟡 Menor/Decisión · 🔵 Informativo · 🟠 REQ futuro · ⚪ Diferencia con DCP aceptada).

---

## 5. Reparto de responsabilidades

| Alcance | Responsable |
|---------|-------------|
| `01_fuente/SPEC.md`, `design-tokens.json`, `screenshots/` y qué se copia de DCP | Usuario |
| `01_fuente/paridad_dcp_vX.Y.md` | Claude redacta; el usuario aprueba cada versión |
| `03_contratos/` | Claude |
| Código, tests, demos, `DuplicateFiles.spec`, README, LEEME | Claude |
| Specs REQ (redacción, decisiones propuestas) | Claude redacta; el usuario cierra las `D-NN` |
| Índice `08_requerimientos/README.md` | Claude, al cerrar cada REQ |
| Commit / push / merge | Claude ejecuta **solo con aprobación** del usuario |
| Validación manual (§7 de la spec): mirar la demo y compararla con DCP | Usuario |
| Recompilar el `.exe` | Claude, con la app cerrada (Windows bloquea el archivo si está abierta) |

---

## 6. Ciclo de vida de un REQ (paso a paso)

1. **Hallazgo**: por comparación con una captura, por una demo o por indicación del usuario. Se conversa; no se toca código.
2. **Indicación**: el usuario dice "hazlo" / "genera el REQ". Recién ahí se numera.
3. **Spec DRAFT**: plantilla §4.2, evidencias `archivo:línea`, decisiones `D-NN` con recomendación.
4. **Cierre de decisiones**: el usuario responde; se anota `CERRADA (usuario, fecha)`. Estado → `READY`.
5. **Rama**: `git checkout -b feature/REQ-NNN-<slug-kebab>` desde `main` actualizado.
6. **Implementación** de los `CAMBIO-NN` en orden: código + tests + demo si cambia una pantalla.
7. **Suite completa en verde**: `.\.venv\Scripts\python.exe -m pytest`. Reportar `N/N`.
8. **Demo**: `demos\demo.py N --foto --cerrar` sin errores; revisar la captura generada.
9. **Documentación de cierre**: estado de la spec → `IMPLEMENTADA (fecha, rama, N/N)`; fila del índice; README.
10. **Validación manual** (§7 de la spec) por el usuario con `demos\ver.bat N`.
11. **Commit**: mostrar mensaje propuesto (§7) → OK del usuario → `git commit`. Un commit por REQ.
12. **Merge a `main`** cuando el usuario lo indique. Bump de versión en `main.py` en commit aparte,
    seguido de recompilar: `.\.venv\Scripts\python.exe -m PyInstaller --noconfirm DuplicateFiles.spec`.
    Estado → `DONE`.
13. **Memoria** (§10): guardar estado del REQ y decisiones no derivables del repo.

---

## 7. Git

**Ramas**
- `main`: integración y estable (proyecto de una persona: sin `develop` ni `release/*`).
- `feature/REQ-NNN-<slug-kebab>`: una por REQ.
- `fix/<slug>`: correcciones acordadas sin REQ propio (excepcional, siempre conversado).
- Versiones publicadas: tag `vX.Y.Z` sobre `main` al recompilar el `.exe`.

**Mensaje de commit** (formato fijo; en español)
```
REQ-NNN: <título corto del REQ>
- CAMBIO-01: <qué se hizo y por qué, citando D-xx si aplica>
- CAMBIO-02: …
- Contratos: <formato que cambió y compatibilidad; "sin cambio" si aplica>
- Tests: N/N (<qué tests nuevos>)
- Demo: demos/demo.py N
Spec: 08_requerimientos/REQ-NNN_slug_v1.0.md
```
Reglas: sin aprobación previa no hay commit; `push` se consulta; el bump de versión va en
commit separado. El mensaje **no se firma** (sin `Co-Authored-By` ni atribución; termina en la
línea `Spec:`) y se escribe primero como archivo en `10_commits_mensaje/NNN_<REQ>.txt`; con el
OK del usuario se commitea con `git commit -F` sobre ese archivo (usuario, 2026-12-06). No se versionan `dist/`, `build/`, `.venv/`, `demos/muestras/`,
`demos/_estado/`, `demos/capturas/`.

---

## 8. Convenciones técnicas

- **Capas** (equivalente a la hexagonal del esquema original). Dependencias solo hacia adentro:

  | Capa | Módulo | Puede importar | No puede importar |
  |------|--------|----------------|-------------------|
  | Dominio | `imgdupe.py` | stdlib, Pillow, numpy | `core`, `gui`, tkinter |
  | Aplicación | `core/` | `imgdupe`, stdlib | `gui`, tkinter, customtkinter |
  | Interfaz | `gui/` | `core`, `imgdupe` | — |

  Toda regla que decide **qué archivo se marca, conserva, mueve o elimina** vive en `core/` o
  `imgdupe.py`, nunca en `gui/`. La GUI solo recoge opciones, llama y pinta. Un test de
  arquitectura (`tests/test_arquitectura.py`) verifica los imports prohibidos.
- **Hilos**: el motor corre en un hilo de trabajo; la GUI solo se toca desde el hilo principal
  (`self.after(0, …)`). Progreso y log se publican, no se pintan, desde el hilo de trabajo.
- **Contratos** (`03_contratos/`), cada uno con su versión y un ejemplo real:
  - `_undo_*.json`: mismo formato en la GUI y en la consola; debe poder deshacerse un archivo
    escrito por cualquier versión anterior.
  - `ui.json` (`%APPDATA%\Duplicate Files\`): claves desconocidas o faltantes no rompen el arranque.
  - `cache.db` (`~\.imgdupe\`): tabla creada con `IF NOT EXISTS`; un cambio de esquema o del
    cálculo de hashes se versiona e invalida las entradas viejas, no las reutiliza.
  - CSV, informe HTML y argumentos de `imgdupe.py`: cambios aditivos; lo que se quite es breaking.
- **Acciones destructivas**: un único punto de paso en `core/engine.py` (`borrar`, `mover`,
  `renombrar`, `copiar`, `deshacer`). La GUI nunca llama a `os.remove`, `shutil.move` ni
  `send2trash` directamente.
- **Fallo blando / fallo duro**: un archivo ilegible durante el análisis se registra y se sigue.
  Un error durante eliminar/mover/renombrar se detiene, se informa y deja el undo de lo ya hecho.
- **Opciones del usuario** en `ui.json`, con valor por defecto en código. Nada de rutas
  absolutas del equipo del usuario en el código.
- **Versión y nombre** solo en `main.py`.
- **Dependencias** fijadas con versión exacta para el build (`requirements.txt` o un lock), para
  que dos compilaciones del mismo commit lleven las mismas librerías.
- **Escalado de pantalla**: tamaños de widgets `tk` puros (PanedWindow, Canvas, Treeview) se
  multiplican por el factor de `ctk.ScalingTracker`; los de CustomTkinter ya vienen escalados.

---

## 9. Testing

- Herramienta: `pytest` en `.venv`. Sin Docker ni servicios externos.
- Capas:
  - **unit**: `imgdupe` (hashes, `pick_keeper`, agrupado) y `core` (reglas de selección,
    filtros, `refinar`), con registros armados en memoria.
  - **integración**: `core.engine` sobre una carpeta temporal con imágenes generadas
    (duplicado exacto, recomprimido, reducido, variante sutil); acciones con undo ida y vuelta.
  - **humo de GUI**: `demos/demo.py N --foto --cerrar` termina con código 0.
- Audio y video dependen de FFmpeg (`imageio-ffmpeg`): si no está disponible, decirlo y reportar
  solo la suite que corrió.
- Cada REQ trae §6 (automatizadas, nombradas) y §7 (validación manual con demo). Toda regla
  nueva queda fijada por al menos un test nombrado por el caso
  (`test_regla_fecha_antigua_conserva_el_mas_reciente`).
- Cobertura: se mide sobre `imgdupe.py` y `core/` (la GUI se cubre con las demos). Umbral: ver
  D-03 en la §14.
- El README mantiene una tabla **Estado actual** (tests en verde, cobertura, gaps conocidos).

---

## 10. Memoria persistente de Claude Code

| Prefijo | Contenido | Ejemplo |
|---------|-----------|---------|
| `feedback_<tema>.md` | Reglas de trabajo dadas por el usuario, con **Why** y **How to apply** | `feedback_commit_previa_aprobacion.md` |
| `project_<tema>.md` | Contexto no derivable del repo | `project_paridad_dcp.md` |
| `project_reqNNN_<slug>.md` | Estado de cada REQ: rama, tests, decisiones, qué falta | `project_req004_lista_vistas_filtros.md` |
| `user_<tema>.md` | Rol y preferencias del usuario | `user_preferencias.md` |

`MEMORY.md` es solo índice: una línea por memoria.

Semillas mínimas:
- `feedback_cambios_via_req_sdd` — nunca editar código sin REQ.
- `feedback_commit_previa_aprobacion` — mostrar mensaje y esperar OK.
- `feedback_fuente_primaria_obligatoria` — mirar siempre la captura de DCP; sin captura, pedirla.
- `feedback_no_controlar_escritorio` — verificar la GUI con las demos; capturar solo la ventana propia.
- `project_paridad_dcp` — meta de copia exacta y mejoras propias que se conservan.
- `project_requerimientos_folder` — convenciones REQ y reparto.

---

## 11. Estilo de comunicación con el usuario

- Español, directo, sin adornos. Primero la conclusión; luego evidencia con `archivo:línea`.
- Al reportar hallazgos: tabla `Hallazgo | Evidencia | Severidad | Propuesta`, y preguntar qué se convierte en REQ.
- Al cerrar un REQ: estado de la spec, rama, `N/N` tests, comando de la demo, lo que queda
  pendiente del usuario (mirar la demo, cerrar la app para recompilar) y el mensaje de commit propuesto.
- Decisiones: presentar `D-NN` con recomendación explícita ("propuesta: a").
- Nunca inventar cómo es una pantalla de DCP: si no hay captura, decirlo.

---

## 12. Puesta en marcha (primera sesión con este esquema)

```
Configúrate a partir de CLAUDE.md. Tareas de esta sesión, en orden:
1. Crear la estructura de la §2 y un README.md por carpeta que diga qué va ahí.
2. Dejar las capturas de DCP en 01_fuente/capturas_dcp/ (original-*) y las propias viejas en 09_archivo/ (nuestro-*).
3. Redactar 01_fuente/paridad_dcp_v1.0.md: pantalla por pantalla, qué se copia, qué
   captura lo respalda, qué falta capturar y qué mejoras propias se conservan.
4. Crear 08_requerimientos/README.md con convenciones, reparto (§5), índice y backlog.
5. Convertir PLAN-v3.md y el plan de demos en 08_requerimientos/PLAN_paridad_dcp_v1.0.md.
6. Regularizar lo ya implementado sin spec (§14) como REQ retroactivos.
7. Documentar los contratos actuales en 03_contratos/ leyendo el código. No cambiar código.
8. Crear las memorias semilla de la §10.
9. Proponer (sin ejecutar) los primeros REQ candidatos, ordenados por dependencia.
Al terminar, resume qué creaste y qué decisiones (D-NN) necesitas de mí.
```

---

## 13. Equivalencias con el esquema original

| Esquema original (Java / hexagonal) | En este proyecto |
|-------------------------------------|------------------|
| Folder de documentación con el repo de código como subcarpeta | Igual: raíz con carpetas numeradas + `codigo_fuente/` con git propio |
| Documento maestro de negocio en `01_fuente/` | Capturas de DCP + `paridad_dcp_vX.Y.md` |
| Casos de uso `CUnn` | Una spec por pantalla o flujo |
| OpenAPI publicado + OpenAPI interno de build | No hay API. Equivalente: `03_contratos/` (formatos persistidos y CLI), un solo juego, lo mantiene Claude |
| "No mezclar contratos de consumidores" | "No romper formatos ya escritos en disco" |
| Flyway, migraciones idempotentes, `04_datos/` | No hay BD de negocio. Solo `cache.db`: esquema versionado e invalidación |
| `05_integraciones/` (WSDL, terceros) | No aplica. FFmpeg, Papelera y arrastrar-soltar son librerías; se documentan en el README |
| `06_formulario/` | No aplica |
| Arquitectura hexagonal (domain / application / infra) | Tres capas: `imgdupe.py` / `core/` / `gui/`, con test de imports |
| Máquina de estados con choke point | Punto único para acciones destructivas en `core/engine.py` |
| Feature flags apagados por defecto | No aplica (sin integraciones con efecto externo) |
| Soft-fail / hard-fail con código 422 | Ilegible → se registra y sigue; error en acción destructiva → se detiene y deja undo |
| Mantenedores en BD | Opciones en `ui.json` con default en código |
| Logs con MDC, PII enmascarada | No aplica. Niveles del log de análisis que ya existen |
| Variables de entorno obligatorias | No aplica |
| Eventos CloudEvents / AsyncAPI / outbox | No aplica |
| Testcontainers PostgreSQL, JaCoCo 70 % | pytest con carpetas temporales; cobertura sobre `imgdupe.py` y `core/` |
| `mvn clean install` | `python -m pytest` + demos + PyInstaller |
| Chrome headless para verificar UI | `demos/demo.py N --foto --cerrar` |
| `develop` / `release/x.y.z` / `main`, GitLab MR | `main` + `feature/REQ-NNN-*` + tags |
| Seguridad: solo token Keycloak | Política de datos: todo reversible, nada destructivo en carpetas reales |
| QA manual con tabla request/esperado | Validación manual con tabla comando de demo / esperado |
| Comunicación a consumidores | Notas de versión en README / LEEME |

---

## 14. Estado de adopción (2026-12-06)

El esquema está escrito pero el proyecto **todavía no lo cumple**. Hasta cerrar estos puntos,
las reglas de la §1 rigen para todo cambio nuevo y lo de abajo es deuda declarada.

**Brechas del proyecto**

| # | Brecha | Evidencia | Qué pide el esquema |
|---|--------|-----------|---------------------|
| 1 | No hay tests | no existe `tests/` ni ningún `test_*.py` | §9: suite pytest y conteo `N/N` |
| 2 | Reglas de negocio dentro de la GUI | selección por reglas, protección de grupo y marcado en `gui/app.py` (`_elegir_por_reglas`, `_regla_claves`, `_proteger`, `_marcar_por_*`) | §8: moverlas a `core/` para poder testearlas |
| 3 | `gui/app.py` es un solo archivo de ~3.500 líneas | una clase `App` con todas las pantallas | no lo exige el esquema; dificulta specs por pantalla |
| 4 | ~~Git no usable desde Claude~~ | **Resuelta 2026-12-06**: repo en `codigo_fuente/`, marcado como `safe.directory` | — |
| 5 | Trabajo del 2026-12-06 hecho sin spec | panel acoplado, vista previa lateral, reglas del Asistente, `demos/` | **Regularizado** como REQ-001/002/003 (sin tests: deuda en REQ-004) |
| 6 | Fuente sin aprobar | **Actualizada 2026-12-06**: el usuario aportó `SPEC.md`, `design-tokens.json` y `screenshots/` (51 capturas). Queda: `paridad_dcp_v2.0.md` es borrador, y la SPEC §11 lista zonas no exploradas | §3: documento de paridad aprobado |
| 12 | Plan v2.0 sin arrancar | REQ-004…027 en DRAFT (`08_requerimientos/README.md`); decisiones `DC-01…DC-08` del plan abiertas | §6: cerrar decisiones → READY |
| 7 | Dependencias sin fijar | `requirements.txt` usa `>=`; el build del 2026-12-06 tomó numpy 2.5.5 donde antes iba 2.4.6 | §8: versiones exactas |
| 8 | README del repo desactualizado | comando de build distinto del `.spec`; Asistente descrito como antes | §2: estado real |
| 9 | ~~Contratos sin documentar~~ | **Resuelta 2026-12-06**: `03_contratos/contratos_v1.0.md` | — |
| 10 | Estado en dos lugares | `ui.json` en `%APPDATA%`, `cache.db` en `~\.imgdupe` | informativo |
| 11 | Cambios sin commit en el repo | `git status`: 10 archivos modificados o agregados sobre el último commit (`8fb15a7`), anteriores y de hoy | §7: un commit por REQ, con aprobación |

**Decisiones**

| ID | Decisión | Resolución |
|----|----------|------------|
| D-01 | ¿Dónde vive la documentación? | **CERRADA** (usuario 2026-12-06): estructura del esquema en este directorio; el código se mueve a la subcarpeta `codigo_fuente/` |
| D-02 | ¿Ramas por REQ? | **CERRADA** (usuario 2026-12-06): sí se crean ramas; el git vive dentro de `codigo_fuente/`. Modelo `main` + `feature/REQ-*` (sin `develop`: supuesto de Claude, no objetado) |
| D-03 | Umbral de cobertura sobre `imgdupe.py` y `core/` | **CERRADA** (usuario 2026-12-06): el umbral se cumple; 70 % exigible cuando exista la suite (REQ-004) |
| D-04 | ¿Dividir `gui/app.py` por pantallas (brecha 3)? | **CERRADA** (usuario 2026-12-06): sí, como REQ de refactor sin cambio funcional, después de tener tests |
| D-05 | ¿Regularizar lo del 2026-12-06 como REQ-001/002/003? | **CERRADA** (usuario 2026-12-06): sí |
| D-06 | ¿Autorizar `safe.directory` para el repo? | **CERRADA** (usuario 2026-12-06): sí. Aplicado a `codigo_fuente/` |
| D-07 | ¿Quién redacta el documento de paridad? | ABIERTA — propuesta: Claude redacta (`paridad_dcp_v2.0.md`, borrador creado el 2026-12-06 a partir de la SPEC), el usuario aprueba |
