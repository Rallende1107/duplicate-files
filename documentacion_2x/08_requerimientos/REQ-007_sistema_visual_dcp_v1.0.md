# REQ-007 — Sistema visual de DCP: tema, tokens y componentes

| Campo | Valor |
|-------|-------|
| **ID** | REQ-007 |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Caso de uso base** | Transversal |
| **Pantalla / módulo afectado** | `gui/tema.py`, `gui/componentes/` |
| **Captura de referencia** | `SPEC.md` §6 y §7; `design-tokens.json`; `screenshots/01-inicio.png`, `02-criterios.png`, `10-eliminar-archivo.png` |
| **Estándar** | Spec-Driven Development (SDD) |
| **Estado** | DRAFT |
| **Prioridad** | Alta |
| **Tipo** | paridad visual |
| **Origen** | plan v2.0 fase F1 |
| **Depende de** | REQ-006 |

---

## 1. Contexto
DCP es claro y plano. El programa usa la paleta oscura Catppuccin Mocha.

## 2. Problemas (verificados en código)
### PROB-01 — Paleta distinta
`gui/theme.py:2`–`:16`: fondo `#1E1E2E`, acento `#89B4FA`. SPEC §7: marco `#6CA0C3`, primario
`#4682B4`, activo `#FFFFBB`, superficie `#F5F5F5`.
### PROB-02 — Colores escritos en las pantallas
Valores HEX sueltos, por ejemplo `gui/app.py:952` (`"#8CCE87"`) y `:956` (`"#3A2040"`).
### PROB-03 — Sin componentes
Cada pantalla arma sus cabeceras y botones a mano con los mismos parámetros repetidos.

## 3. Definición funcional
### CAMBIO-01 — Tokens como única fuente
`gui/tema.py` carga un JSON de tema con la misma estructura que `design-tokens.json` y expone
los valores por nombre (`brand.primary`, `state.active`…). Ninguna pantalla escribe un HEX.
### CAMBIO-02 — Tema "DCP claro"
Copia de `01_fuente/design-tokens.json` empaquetada con el programa.
### CAMBIO-03 — Tema "Oscuro"
La paleta actual, mapeada a los mismos nombres de token (D-01).
### CAMBIO-04 — Componentes (SPEC §6)
Cabecera de sección (42 px, `#4682B4`, icono, título, "?"); cabecera de página (40 px, azul,
verde azulado o rojo); botón (26 px, borde `#DCDCDC`, hover `#FF6D52`, deshabilitado
`#F9F9F9`/`#A1A1A1`); botón principal (40 px); botón de ayuda; botón conmutador; subpestaña
vertical (172×46, activa con ✓ verde o barra `#008B8B` de 8 px); desplegable; campo de texto;
numérico con flechas; tabla (filas de 22 px); menú (hover `#FFFFE0`); insignia (roja, verde,
verde azulada); línea informativa ⓘ; barra de medida (50×18); barra de estado (32 px).
### CAMBIO-05 — Tipografía
Segoe UI 12 px de cuerpo, 15 px títulos de pestaña, 17 px cabeceras; Consolas para rutas.
### CAMBIO-06 — Iconos
Juego de iconos de línea propio (no se copian los archivos de DCP), en los colores de
`icon.*` de los tokens.

## 4. Diseño técnico
### 4.1 Escalado
Las medidas de los tokens son a escala 100 %; se multiplican por el factor de pantalla.
### 4.2 Contratos
`ui.json`: clave nueva `tema` (`"dcp-claro"` por defecto). Aditiva.
### 4.3 Cache
Sin cambio.
### 4.4 Sin cambios
Lógica de las pantallas.

## 5. Decisiones
| ID | Decisión | Resolución |
|----|----------|------------|
| D-01 | ¿Se conserva el tema oscuro actual como segunda opción? | **CERRADA** (usuario 2026-12-06): en este plan solo el tema claro de DCP; el oscuro se añade después con un REQ propio. **CAMBIO-03 queda fuera de este REQ**; la carga de temas por tokens (CAMBIO-01) se mantiene para que añadirlo luego no toque pantallas |
| D-02 | Origen de los iconos | ABIERTA — propuesta: un juego libre de iconos de línea (por ejemplo Lucide o Tabler), recoloreado con los tokens |
| D-03 | Valores marcados `estimated` o `approximate` en los tokens (fuentes, radios, borde de hover) | ABIERTA — propuesta: usarlos tal cual y ajustarlos al comparar la demo con la captura |
| D-04 | Barra de título | ABIERTA — propuesta: la nativa de Windows, como DCP (SPEC §11) |

## 6. Plan de pruebas (automatizadas)
- **Unit `tests/test_tema.py`**: todo token que usan los componentes existe en los dos temas;
  un tema con claves faltantes cae al valor de "DCP claro".
- **Estático**: ningún archivo de `gui/pantallas/` contiene un literal `#RRGGBB`.
- **Humo de GUI**: la galería de componentes abre en ambos temas.

## 7. Validación manual (demo)
| # | Comando / paso | Esperado |
|---|----------------|----------|
| 1 | `demos\ver.bat 11` (galería de componentes) junto a `02-criterios.png` | Mismos colores, alturas y bordes |
| 2 | Cambiar de tema en la galería | Todo cambia sin reiniciar |

## 8. Notas de versión
El programa pasa a verse claro por defecto.
