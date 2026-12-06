# Plan v3 — paridad de flujo con Duplicate Cleaner Pro

Objetivo: que el uso diario (analizar, revisar grupos, marcar, eliminar) se sienta
como DCP, manteniendo lo que ya hacemos mejor (motor visual con verificación
fina, resaltado de diferencias, protección de grupo configurable).

Orden de ejecución acordado: **2 → 1 → 0 → 4 → 3**. La exactitud visual manda:
todo lo que ayude a confirmar a ojo si dos imágenes son la misma va primero.

---

## Bloque 2 — Visor "Previsualizar" estilo DCP  *(HECHO 2026-09-07)*

Ventana independiente, no modal, una sola instancia.

- **Cabecera**: casilla de marcado + nombre en negrita + ruta debajo; a la
  derecha navegación `◀ Grupo N ▶`.
- **Imagen grande** ajustada a la ventana (Ajustar imagen). Zoom con rueda del
  ratón alrededor del cursor y con deslizador; arrastre para desplazar.
  El zoom se conserva al cambiar de imagen dentro del grupo para comparar el
  mismo detalle (labios, ojos, un objeto) entre archivos.
- **Tira lateral de miniaturas** del grupo: peso, formato, casilla de marcado,
  borde verde en la conservada y rojo en las marcadas. Clic selecciona.
- **Barra inferior**: Ajustar imagen · Mostrar etiquetas · Mostrar miniaturas ·
  Resaltar diferencias con la conservada · deslizador de zoom.
- **Teclado**: ← → imagen anterior/siguiente del grupo; Re Pág / Av Pág grupo
  anterior/siguiente; Espacio marca; Esc cierra; F4 abre desde el árbol.
- **Sincronía** con el árbol en ambos sentidos (selección y marcas).
- **Resaltado de diferencias** en la imagen grande, calculado a 1024 px con el
  mismo criterio que la verificación `dxfino` del motor.

## Bloque 1 — Menú contextual y atajos DCP en resultados  *(HECHO 2026-09-07)*

- Clic derecho sobre archivo: Abrir (Enter), Previsualizar (F4), Eliminar
  (Supr), Marcar / Desmarcar, Desmarcar todo, Invertir, Proteger / Desproteger
  carpeta, Mostrar en Explorador (Ctrl+Enter), Copiar nombre / ruta,
  Renombrar (F2), Quitar de la lista (Shift+Supr), Quitar marcados de la lista
  (Ctrl+Supr), Propiedades (Ctrl+P), Actualizar (F5).
- Clic derecho sobre grupo: marcar todos menos la conservada, desmarcar grupo,
  quitar grupo de la lista.
- Barra de estado de resultados: "No hay archivos marcados para eliminar" /
  "N marcados (X MB)".
- Nota: "Proteger carpeta" desde resultados crea o actualiza la fila en la
  tabla de Ubicación, así el próximo análisis la respeta.

## Bloque 0 — Pantalla de análisis como DCP

- Tarjeta "Buscando" → "Análisis terminado" con: archivos analizados (MB),
  grupos de duplicados, archivos con duplicados (MB recuperables), ilegibles.
- Tiempo total empleado en vivo (hh:mm:ss).
- Una barra por etapa, todas visibles desde el inicio y con contador `n / total`:
  Construyendo lista de archivos → Calculando hashes (dHash/pHash + SHA) →
  Matching duplicados (candidatos por hash) → Verificación visual (SSIM +
  color + local 128/512/1024). Así se ve qué hace el motor: primero hashes,
  después comparación de candidatos, como DCP.

## Bloque 4 — Lista de resultados

- Bandas de color alternadas por grupo.
- Vistas: detalle (actual), lista compacta, cuadrícula de miniaturas.
- Filtros: por ruta, por grupo, por tipo de archivo; "filtrar a lo
  seleccionado"; lista de ignorados persistente.
- Columnas ordenables y configurables.

## Bloque 3 — Ubicaciones de búsqueda

- Árbol de carpetas navegable a la izquierda (unidades con desplegable,
  espacio libre) y flechas para pasar rutas a la tabla.
- Tabla agrupada por unidad; columnas Estado · Protegido · Subcarpetas.
- Menú contextual por ruta  *(HECHO en v2.4.0)*: incluir (+) / excluir (-),
  proteger / desproteger, subcarpetas sí/no, escribir ruta a mano (Ctrl+N),
  seleccionar carpeta, agregar varias, pegar rutas (Ctrl+V), copiar ruta(s),
  mostrar en Explorador (Ctrl+Enter), quitar (Supr), quitar todo. Actúa sobre
  todas las filas seleccionadas. Pendiente: localizar en el árbol (llega con
  el árbol), enviar a "Eliminar carpetas vacías", propiedades.
- Arrastrar carpetas desde el Explorador (ya existe) también sobre el árbol.
- Fuera de alcance por ahora: "Buscar únicos" (archivos que solo están en una
  carpeta) y "Grupos de carpetas".

---

## Hecho hoy (2026-09-07), base para v3

- Fix `image=None` en CTkLabel (vista previa rota tras eliminar/mover).
- Protección "Dejar siempre 1 archivo por grupo" ahora es una casilla.
- "Marcar todos menos uno" conserva los archivos de rutas protegidas.
- Nivel "Exactitud visual": tercera verificación local a 1024 px (`dxfino ≤ 16`)
  que separa variantes sutiles (labios, mirada) de recompresiones.
- Enter abre el archivo; F4 abre el visor "Previsualizar" (bloque 2 hecho).
