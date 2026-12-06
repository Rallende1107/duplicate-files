# Duplicate Files

Nuestro "Duplicate Cleaner Pro" propio, en Python: encuentra imagenes
duplicadas **VISUALMENTE** — no solo byte a byte. Detecta la misma imagen
recodificada, recomprimida, reescalada o guardada en otro formato, que a
las herramientas de hash binario se les escapa.

```
pip install -r requirements.txt
python main.py
```

## Motor (imgdupe.py)

1. **dHash + pHash** (64 bits cada uno) por imagen.
2. **Indexado multi-banda** (pigeonhole): escala a decenas de miles de
   imagenes sin comparar todo contra todo.
3. **Verificacion SSIM** sobre miniaturas 128x128 + delta de color: mata
   los falsos positivos de las herramientas que solo usan hash perceptual.
4. Agrupado union-find, eleccion del archivo a conservar, accion reversible.
5. **Cache** en `~\.imgdupe\cache.db`: los re-escaneos solo analizan lo
   que cambio.

El motor tambien funciona solo, por consola (`python imgdupe.py --help`,
ver LEEME.md).

## GUI v2 (flujo Duplicate Cleaner Pro completo)

Navegacion en 4 pasos: **Criterios → Ubicacion → Analizar → Resultados**.

### 4 modos de busqueda

| Modo | Detecta | Como |
|---|---|---|
| Regular | cualquier archivo identico | SHA-256 con prefiltro por tamano, o rapido por atributos (nombre+tamano) |
| Imagen | duplicados VISUALES: recodificados, recomprimidos, reescalados | dHash+pHash+SSIM con niveles DCP (Exacta/Casi/Buena/Pobre) y girado/volteado |
| Audio | el mismo tema con OTROS tags/caratula u otro contenedor | audio DECODIFICADO via FFmpeg (15 s / 2 min / completo) |
| Video | mismo stream en otro contenedor, o el mismo video recodificado | hash de streams (V+A o solo V) o miniaturas perceptuales |

### Ubicacion (rutas de busqueda)

* Tabla como DCP: Estado (incluido/excluido), Protegido y Subcarpetas por
  ruta; clic en una celda la alterna (en todas las filas seleccionadas).
* **Menu contextual** (clic derecho) sobre las rutas seleccionadas: incluir
  / excluir, proteger / desproteger, analizar o no subcarpetas, escribir una
  ruta a mano, seleccionar carpeta, agregar varias, pegar rutas, copiar
  ruta(s), mostrar en el Explorador, quitar, quitar todo.
* **Atajos**: + incluye · - excluye · Ctrl+V pega rutas (una por linea) ·
  Ctrl+N escribe una ruta · Ctrl+Enter abre en el Explorador · Supr quita ·
  Ctrl+A selecciona todo. Tambien se pueden arrastrar carpetas.

### Resultados con marcado (como DCP, pero con proteccion automatica)

* **Asistente de Seleccion**: marcar todos menos uno por grupo (con
  regla de preferencia: el mejor / mas pesado / mas antiguo / nombre mas
  largo...), por patron de texto, por carpeta, invertir, desmarcar.
* **Proteccion opcional** (casilla "Dejar siempre 1 archivo por grupo",
  activa por defecto): nunca queda un grupo con TODOS sus archivos marcados.
  Desmarcala para poder marcar y eliminar un grupo completo.
* Clic en ☐/☒ o Espacio marca; doble clic o Enter abre; vista previa al costado.
* **Previsualizar** (boton o F4), estilo Duplicate Cleaner: imagen grande
  ajustada a la ventana, zoom con la rueda alrededor del cursor y arrastre
  para desplazarse (el zoom se conserva al pasar de una imagen a otra del
  grupo, para comparar el mismo detalle), tira lateral de miniaturas con
  peso/formato/casilla, navegacion de grupo, marcado sincronizado con el
  arbol y opcion de resaltar en rojo las zonas que difieren de la
  conservada. Teclas: flechas imagen, Re/Av Pag grupo, Espacio marca,
  doble clic abre, Esc cierra.
* **Menu contextual** (clic derecho) sobre un archivo: abrir, previsualizar,
  enviar a la Papelera, marcar/desmarcar, desmarcar todo, invertir,
  proteger/desproteger su carpeta, marcar toda su carpeta, quitar de la
  lista, quitar marcados de la lista, copiar nombre o ruta, mostrar en el
  Explorador, renombrar, actualizar lista, propiedades. Sobre un grupo:
  marcar todos menos el conservado, desmarcar grupo, quitar grupo.
* **Atajos** (como DCP): Enter abre · F4 previsualiza · Supr envia a la
  Papelera el seleccionado · Shift+Supr lo quita de la lista · Ctrl+Supr quita
  los marcados · F2 renombra · Ctrl+Enter muestra en el Explorador · F5
  actualiza (saca los que ya no existen) · Ctrl+P propiedades · Espacio marca.
* Nivel "Exactitud visual": ademas de la verificacion fina a 512 px hay
  una extra a 1024 px que separa variantes muy sutiles (labios, mirada)
  de simples recompresiones.

### Acciones sobre los marcados

* **Eliminar (Papelera)** — a la Papelera de reciclaje de Windows (send2trash).
* **Mover…** — replica estructura y deja `_undo_*.json`.
* **Renombrar…** — agrega sufijo (`_DUPLICATE`) con undo.
* **CSV** / **Informe HTML** con miniaturas.
* **Deshacer…** — restaura cualquier `_undo_*.json` (mover o renombrar).

## Ejecutable

```
pip install pyinstaller
pyinstaller --noconfirm --onefile --windowed --name DuplicateFiles --collect-all customtkinter main.py
```

## Estructura

```
main.py            arranque
imgdupe.py         el motor (tambien CLI independiente)
core/engine.py     envoltorio con progreso/cancelacion + acciones con undo
gui/app.py         toda la ventana (criterios, arbol de grupos, acciones)
gui/theme.py       paleta Catppuccin Mocha (la de toda la suite)
```

Proyectos hermanos: Image Editor/Batch, Video Editor/Batch.
