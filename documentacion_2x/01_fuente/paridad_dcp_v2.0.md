# Paridad con Duplicate Cleaner Pro — v2.0 (BORRADOR)

| Campo | Valor |
|-------|-------|
| **Versión** | 2.0 |
| **Fecha** | 2026-12-06 |
| **Estado** | BORRADOR — redactado por Claude, pendiente de aprobación del usuario |
| **Reemplaza a** | `_historico/paridad_dcp_v1.0.md` |
| **Documento maestro** | `SPEC.md` (este archivo solo fija el alcance) |

## 1. Regla

Se copia lo que `SPEC.md` describe: estructura, textos, colores (`design-tokens.json`),
medidas y comportamiento. Si este documento y la SPEC se contradicen, manda la SPEC, salvo en
las tres listas de abajo.

## 2. Qué no se copia

- Erratas y cadenas sin traducir (SPEC §10): se escribe español correcto.
- Lo declarado fuera de alcance en `08_requerimientos/PLAN_paridad_dcp_v2.0.md` §5.
- El gráfico circular de "Buscando", si se cierra así la decisión DC-04 del plan.

## 3. Mejoras propias que se conservan

Lista en el plan §6. No se quitan aunque DCP no las tenga; se integran en la pantalla de DCP
que les corresponde (por ejemplo, los niveles del motor visual dentro de "Modo de imagen").

## 4. Cobertura de la SPEC

| SPEC | Tema | REQ |
|------|------|-----|
| §2 | Estructura de la ventana | 008 |
| §3 | Mapa de navegación | 008 |
| §4.1 | Inicio | 009 |
| §4.2 | Criterios de análisis | 010, 011, 012 |
| §4.3 | Ubicación de búsqueda | 013, 014 |
| §4.4 | Buscando | 015 |
| §4.5 | Archivos duplicados | 016, 019, 020 |
| §4.6 | Carpetas Duplicadas | 021 |
| §4.7 | Eliminar archivo | 022, 023, 024 |
| §4.8 | Herramientas | 025 |
| §4.9 | Opciones | 026 |
| §5.1 | Menú Vista | 016 |
| §5.2 | Menú Filtros | 017 |
| §5.3 | Menú contextual | 018 |
| §6 | Componentes | 007 |
| §7 | Sistema visual | 007 |
| §8 | Flujos | todos; se validan con las demos |
| §9 | Atajos | 018 |
| §12 | Prueba funcional | 013, 014, 015, 016, 019, 021, 022 |

## 5. Lo que la SPEC no pudo ver

Declarado en SPEC §11. Mientras no se amplíe la SPEC, estos puntos son decisiones abiertas en
su REQ y no se construyen de memoria:

- Paneles laterales de vista previa, reproductor y búsqueda; vista de miniaturas y los otros
  dos modos de lista; columnas más allá de "Ruta" (REQ-016, REQ-020).
- Secciones "por patrón de texto" y "por ubicación" del Asistente, y el contenido de los
  desplegables de reglas (REQ-019, REQ-003).
- Submenú Desmarcar, niveles interiores de "Carpetas superiores", diálogos de rango ⚙
  (REQ-017, REQ-018).
- Progreso de un análisis largo con Pausa y Cancelar activos (REQ-015).
- Menús contextuales de Carpetas Duplicadas, Ubicación y Herramientas (REQ-013, REQ-021, REQ-025).
- Diálogos modales y otros temas (REQ-007, REQ-026).
