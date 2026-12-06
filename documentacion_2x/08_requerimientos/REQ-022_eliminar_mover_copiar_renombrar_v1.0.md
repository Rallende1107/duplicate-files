# REQ-022 — Eliminar archivo: eliminar, mover/copiar y renombrar

| Campo | Valor |
|-------|-------|
| **ID** | REQ-022 |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Caso de uso base** | CU07 Eliminar archivo (sin escribir) |
| **Pantalla / módulo afectado** | `gui/pantallas/eliminar.py`, `core/engine.py` |
| **Captura de referencia** | `SPEC.md` §4.7, §12.3; `screenshots/10-eliminar-archivo.png`, `10b-eliminar-mover-copiar.png`, `10c-eliminar-renombrar.png`, `13f-prueba-eliminar-con-marcas.png` |
| **Estándar** | Spec-Driven Development (SDD) |
| **Estado** | DRAFT |
| **Prioridad** | Alta — son las acciones destructivas |
| **Tipo** | paridad visual + corrección |
| **Origen** | plan v2.0 fase F6; backlog 🔴 |
| **Depende de** | REQ-004, REQ-016 |

---

## 1. Contexto
DCP: cabecera roja `#CD5C5C`, pestaña de contexto con el estado de las marcas, columna de cinco
subpestañas y panel de registro a la derecha. La SPEC no ejecutó ninguna acción: el
comportamiento al ejecutar sale del programa actual y de la política de datos.

## 2. Problemas (verificados en código)
### PROB-01 — Borrado definitivo silencioso
`core/engine.py:656`–`:671`: si `send2trash` no se puede importar, `borrar` solo escribe una
advertencia en el log y sigue con `os.remove`. Contradice la política de datos (`CLAUDE.md` §0).
### PROB-02 — Los errores no detienen la acción
`core/engine.py:641`, `:673`, `:698`: ante un error en un archivo se registra y se continúa.
`CLAUDE.md` §8 pide fallo duro en acciones destructivas (detener, informar, dejar el undo).
### PROB-03 — Pantalla
`gui/app.py:3319` (`_armar_eliminar`): 4 subpestañas y pocas opciones; sin insignias, sin
pestaña de contexto, sin panel de registro.
### PROB-04 — Copiar no deja rastro
`core/engine.py:712`: `copiar` no escribe undo (no es destructivo, pero no hay forma de saber
qué se copió).

## 3. Definición funcional
### CAMBIO-01 — Marco de la pantalla
Cabecera roja con papelera y "? Ayuda". Pestaña de contexto "Archivos duplicados · N
archivo(s) marcado(s) (tamaño)" con desglose por unidad, o aviso con contorno rojo si no hay
marcas. Subpestañas: Eliminar archivos · Mover/Copiar archivos · Renombrar archivos · Vincular
archivos (REQ-023) · Exportar (REQ-024). Panel de registro con "Cancelar", "Ver Papelera de
reciclaje" y "Ver archivo de eventos (log)".
### CAMBIO-02 — Botones de acción
Deshabilitados sin marcas, con insignia roja "No hay archivos marcados para eliminar."; con
marcas, habilitados y con el recuento en la insignia.
### CAMBIO-03 — Eliminar archivos
Casillas: Enviar a la Papelera de reciclaje cuando sea posible · Saltar archivos problemáticos
· Eliminar carpetas vacías · Protección (todas marcadas). Botón "Eliminar archivos".
- **Papelera no disponible:** la acción no arranca; se informa. Borrado definitivo solo si el
  usuario desmarca la casilla de Papelera y confirma en un diálogo que indica el recuento (D-01).
### CAMBIO-04 — Mover / Copiar
Campo de carpeta + "Seleccionar carpeta…" · desplegable de estructura (D-03) · Sobrescribir
archivos existentes (desmarcada) · Saltar archivos problemáticos · Eliminar carpetas vacías ·
Protección. Botones: "Comprobar primero si hay problemas" (simula y lista conflictos sin tocar
nada) · "Mover archivos" · "Copiar archivos".
### CAMBIO-05 — Renombrar
Prefijo (vacío) · Sufijo ("_DUPLICATE") · variables `/g` = número de grupo, `/h` = hash ·
Protección · "Renombrar archivos".
### CAMBIO-06 — "Protección" y "Saltar archivos problemáticos"
- Protección marcada: segunda barrera; si entre los marcados hay un archivo en carpeta
  protegida o si la acción dejaría un grupo sin ningún archivo, no arranca y lo informa.
- "Saltar" marcada: un error se registra y se sigue (comportamiento actual). Desmarcada: la
  acción se detiene en el primer error, informa y deja el undo de lo ya hecho.
### CAMBIO-07 — Después de la acción
Los archivos afectados salen de la lista; los grupos huérfanos se retiran; el registro muestra
el resumen y, para mover y renombrar, la ruta del `_undo_*.json` con botón "Deshacer".
### Casos borde
Destino dentro de una carpeta analizada: se avisa. Nombre ya existente al renombrar: sufijo
"(2)" como hoy (`core/engine.py:691`). Archivo que ya no existe: cuenta como problemático.

## 4. Diseño técnico
### 4.1 `core/engine.py`
Las cuatro funciones ganan los parámetros `saltar_problemas`, `sobrescribir` y `estructura`,
con valores por defecto que reproducen el comportamiento actual para la consola `imgdupe.py`.
Nueva `comprobar(victims, destino, …)` sin efectos.
### 4.2 Contratos
`_undo_*.json` no cambia (`[{"from","to"}]`). Con "Sobrescribir", el archivo reemplazado se
envía antes a la Papelera para que la acción siga siendo reversible. `ui.json`: opciones nuevas.
### 4.3 Cache
Sin cambio.
### 4.4 Sin cambios
Formato del undo; `deshacer` (`core/engine.py:794`).

## 5. Decisiones
| ID | Decisión | Resolución |
|----|----------|------------|
| D-01 | Borrado definitivo | ABIERTA — propuesta: permitido solo con la casilla desmarcada y confirmación explícita; nunca como caída automática |
| D-02 | "A través del shell de Windows" | ABIERTA — propuesta: no mostrarla; `send2trash` ya usa el shell |
| D-03 | Opciones del desplegable de estructura (SPEC: solo "No crear subcarpetas…") | ABIERTA — propuesta: (a) todo a la misma carpeta, (b) replicar unidad y ruta — comportamiento actual y por defecto propio |
| D-04 | "Saltar archivos problemáticos": valor por defecto | ABIERTA — propuesta: marcada, como DCP |
| D-05 | "Ver Papelera de reciclaje: Opciones" | ABIERTA — propuesta: fuera |
| D-06 | ¿Copiar deja un registro de lo copiado? | ABIERTA — propuesta: sí, en el registro de eventos (REQ-026), no un undo |

## 6. Plan de pruebas (automatizadas)
Todas sobre carpetas temporales; nunca sobre carpetas reales.
- **Integración `tests/test_acciones.py`**: `borrar` sin `send2trash` disponible no borra nada
  y devuelve error; con "saltar" desmarcada se detiene en el primer error y deja undo de lo
  hecho; con "saltar" marcada sigue; mover en ambas estructuras + deshacer; sobrescribir
  desactivado renombra, activado reemplaza; renombrar con `/g` y `/h`; `comprobar` no modifica
  nada; Protección bloquea con un protegido entre las víctimas y con un grupo que quedaría vacío.
- **Contrato**: un `_undo_*.json` de ejemplo de `03_contratos/` se deshace bien.
- **Humo de GUI**: `demos/demo.py 19 --foto --cerrar` sin y con marcas.

## 7. Validación manual (demo)
| # | Comando / paso | Esperado |
|---|----------------|----------|
| 1 | `demos\ver.bat 19` junto a `10-eliminar-archivo.png` | Mismo marco; botones deshabilitados con insignia roja |
| 2 | Marcar por grupo y volver | Aviso con recuento y desglose; botones habilitados |
| 3 | Mover a una carpeta temporal y "Deshacer" | Los archivos de muestra vuelven a su lugar |

## 8. Notas de versión
El programa ya no borra en definitivo por su cuenta si falta la Papelera. Nuevas opciones de
mover, copiar y renombrar.
