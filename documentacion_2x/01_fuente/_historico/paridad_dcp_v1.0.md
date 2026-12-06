# Paridad con Duplicate Cleaner Pro — v1.0 (BORRADOR)

| Campo | Valor |
|-------|-------|
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Estado** | BORRADOR — redactado por Claude, pendiente de aprobación del usuario (D-07 de `CLAUDE.md` §14) |
| **Meta** | "Debe ser una copia exacta" de DCP (usuario, 2026-12-06) |

## 1. Alcance

Se copia de DCP el flujo y la disposición de las pantallas: Criterios → Ubicación → Analizar →
Archivos duplicados → Eliminar, más Herramientas y Opciones.

Fuera de alcance por ahora (viene de `09_archivo/PLAN-v3.md`): "Buscar únicos" y "Grupos de
carpetas" (pestaña "Carpetas Duplicadas" de DCP).

## 2. Mejoras propias que se conservan

No se eliminan aunque DCP no las tenga:

- Motor visual con verificación fina (SSIM + color + verificación local a 512 y 1024 px).
- Resaltar en rojo las diferencias contra la imagen conservada.
- Casilla "Dejar siempre 1 archivo por grupo".
- Acciones reversibles con `_undo_*.json` (mover y renombrar).

## 3. Estado por pantalla

| Pantalla | Captura de referencia | Estado nuestro | Diferencias conocidas |
|----------|-----------------------|----------------|-----------------------|
| Criterios de búsqueda | no hay | Hecha | Sin comparar contra captura |
| Ubicación de búsqueda | `originall-Donde Mirar.png` (falta en el folder) | Tabla y menú contextual hechos | Falta el árbol de carpetas navegable y la agrupación por unidad |
| Analizar / Buscando | `originall-buscando.png` (falta en el folder) | Hecha | Sin revisar desde la última versión |
| Archivos duplicados: panel lateral | `originall-lista de duplicados.png` (falta en el folder) | REQ-001 implementado | Tira con 2 iconos (DCP muestra 5: asistente, imagen, audio/video, buscar, ayuda) |
| Archivos duplicados: Asistente | misma captura | REQ-003 implementado | Opciones contrarias de cada regla y segundo campo son supuestos (REQ-003 D-01…D-04) |
| Archivos duplicados: vista previa lateral | **no hay** | REQ-002 implementado con dos variantes | Falta saber cómo es en DCP |
| Archivos duplicados: lista | misma captura | Árbol por grupo | DCP: bandas de color por grupo, casilla y candado por fila, columnas Nombre/Ruta, 3 vistas, Vista, Filtros |
| Ventana Previsualizar | **no hay** | Hecha (bloque 2 de PLAN-v3) | Falta saber cómo es en DCP |
| Eliminar | `original-Eliminar.png` (falta en el folder) | Hecha | Sin comparar contra captura |
| Herramientas, Opciones | no hay | Hechas | Sin comparar |

## 4. Capturas pendientes (las aporta el usuario)

De una búsqueda en **modo Imagen** con resultados:

1. Las cuatro capturas que ya existían, de vuelta en `capturas_dcp/`.
2. Lista con el panel de vista previa de imagen abierto y un archivo seleccionado.
3. Ventana "Previsualizar" con un grupo de 2 o más imágenes, y otra con sus opciones desplegadas.
4. Lista en modo Imagen completa (columnas y miniaturas) y con la vista de cuadrícula.
5. Asistente con las tres secciones abiertas y con cada desplegable de regla abierto.
6. Menús "Vista" y "Filtros" desplegados.
7. Criterios de búsqueda, Herramientas y Opciones.

Mientras no haya captura, el punto se trabaja con demo de dos variantes y queda como decisión
abierta en su REQ.
