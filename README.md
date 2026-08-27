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

## GUI (flujo Duplicate Cleaner Pro)

1. **Criterios**: lista de carpetas a escanear (multiples raices),
   precision (Exacto / Estricto / Normal / Amplio), regla de conservacion
   (el mejor, el mas pesado, el mas antiguo, nombre mas largo...),
   rotadas/espejadas, subcarpetas.
2. **Escanear**: progreso en vivo por etapa, cancelable.
3. **Resultados por grupos**: tabla con ⭐ CONSERVAR vs duplicado,
   similitud (SSIM / identico), vista previa al hacer clic, doble clic
   abre la imagen, y "Conservar este" cambia la eleccion del grupo.
4. **Acciones**:
   * **Mover duplicados…** — reversible: replica la estructura en el
     destino y deja un `_undo_*.json`.
   * **Deshacer…** — restaura desde ese json (compatible con el
     `--undo` de la consola).
   * **Borrar duplicados…** — irreversible, doble confirmacion.
   * **Informe HTML…** — reporte visual con miniaturas, abre en el
     navegador.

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
