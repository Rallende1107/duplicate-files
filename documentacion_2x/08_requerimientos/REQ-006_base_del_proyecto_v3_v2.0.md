# REQ-006 — Base del proyecto versión 3 (desde cero)

| Campo | Valor |
|-------|-------|
| **ID** | REQ-006 |
| **Versión** | 2.0 (reemplaza a `REQ-006_arquitectura_de_interfaz_v1.0.md`; cambio de criterio: desde cero) |
| **Fecha** | 2026-12-06 |
| **Caso de uso base** | `PLAN_version_3_desde_cero_v3.0.md` fase F1 |
| **Pantalla / módulo afectado** | proyecto completo: `main.py`, `core/`, `gui/`, `tests/`, `demos/`, `requirements.txt` |
| **Captura de referencia** | `01_fuente/SPEC.md` §2 (ventana); `screenshots/01-inicio.png` |
| **Estándar** | Spec-Driven Development (SDD) |
| **Estado** | IMPLEMENTADA (2026-12-06, `codigo_fuente_v3` rama `main`, tests 2/2) — sin commit, espera OK |
| **Prioridad** | Alta — todo lo demás se monta encima |
| **Tipo** | función nueva (proyecto nuevo) |
| **Origen** | indicación del usuario 2026-12-06: "no reutilizaremos código, se inicia de 0" |
| **Depende de** | plan DC-10 (dónde vive el código) |

---

## 1. Contexto
La versión 3 implementa la SPEC de DCP sin reutilizar código de la 2.4.0. Este REQ deja el
esqueleto mínimo sobre el que se construyen el tema (REQ-007) y la ventana (REQ-008).
Absorbe REQ-005 (dependencias con versión exacta).

## 2. Problemas
No aplica: proyecto nuevo.

## 3. Definición funcional
### CAMBIO-01 — Proyecto nuevo
En la rama de la versión 3 (DC-10) se retira todo el código 2.x y queda:
```
main.py            nombre "Duplicate Files", versión "3.0.0.dev0", arranque
core/__init__.py   vacío por ahora
gui/ventana.py     ventana principal vacía
tests/             pytest
demos/demo.py      demos por número: N --foto --cerrar
requirements.txt   PySide6 con versión exacta
requirements-dev.txt  pytest, pytest-cov, pyinstaller, con versión exacta
```
### CAMBIO-02 — Ventana vacía
`python main.py` abre una ventana PySide6 con el título "Duplicate Files", el icono, tamaño
inicial maximizado y mínimo 1100×700; se cierra sin errores.
### CAMBIO-03 — Demos
`demos/demo.py N --foto --cerrar` abre la aplicación real en el estado de la demo N, guarda
una captura **solo de la ventana propia** en `demos/capturas/` y termina con código 0. Demo
10 = ventana vacía. Las demos usan su propia carpeta de datos temporal.
### CAMBIO-04 — Candado de capas
Un test falla si algún archivo de `core/` importa `gui` o `PySide6`.
### Casos borde
Escalado de Windows al 175 %: la ventana no excede la pantalla.

## 4. Diseño técnico
### 4.1 Lo mínimo
Sin gestor de estado, sin sistema de plugins, sin catálogo de textos: aparecen cuando un REQ
los necesite.
### 4.2 Contratos
Ninguno todavía. La 3.0 no lee ni toca los archivos de 2.x (plan DC-12).
### 4.3 Cache
No aplica.
### 4.4 Sin cambios
La rama `main` (2.4.0) no se toca.

## 5. Decisiones
| ID | Decisión | Resolución |
|----|----------|------------|
| D-01 | Librería de interfaz | **CERRADA** (usuario 2026-12-06): PySide6 |
| D-02 | Dónde vive el código | **CERRADA** (usuario 2026-12-06): "se crea uno nuevo para la versión nueva"; el fuente 2.x queda en su git como está. Carpeta `codigo_fuente_v3/` con git propio (nombre elegido por Claude; el remoto lo crea el usuario) |
| D-03 | Icono | Aplicada la propuesta, **pendiente de confirmar**: se copió `assets/app.ico` de 2.x (recurso, no código) |
| D-04 | Python | Aplicada la propuesta: 3.15.2 con PySide6 6.12.1 (hay paquete; funciona) |

## Resultado (2026-12-06)

- Proyecto nuevo en `codigo_fuente_v3/` (git propio, rama `main`, sin commits todavía, sin remoto).
- `main.py` (3.0.0.dev0), `gui/ventana.py`, `core/`, `tests/test_base.py`, `demos/demo.py` +
  `ver.bat`, `requirements.txt` (`PySide6-Essentials==6.12.1`), `requirements-dev.txt`.
- Tests **2/2**. Humo: `demos/demo.py 10 --foto --cerrar` → código 0, captura solo de la
  ventana propia (`QWidget.grab`).
- La ventana sale con los colores del sistema (oscuro en este equipo): el tema claro de DCP
  llega con REQ-007.
- CAMBIO-01 ajustado a D-02: no se retira código 2.x de ninguna rama; el proyecto nace vacío.
- Sin `.exe` todavía (se arma en REQ-027).

## 6. Plan de pruebas (automatizadas)
- **Unit**: `main.__version__` tiene formato de versión; candado de capas.
- **Humo de GUI**: `demos/demo.py 10 --foto --cerrar` termina en 0 y deja la captura.

## 7. Validación manual (demo)
| # | Comando / paso | Esperado |
|---|----------------|----------|
| 1 | `demos\ver.bat 10` | Ventana vacía con título e icono; se redimensiona y cierra |

## 8. Notas de versión
Inicio de la versión 3.
