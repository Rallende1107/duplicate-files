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

### Resultados con marcado (como DCP, pero con proteccion automatica)

* **Asistente de Seleccion**: marcar todos menos uno por grupo (con
  regla de preferencia: el mejor / mas pesado / mas antiguo / nombre mas
  largo...), por patron de texto, por carpeta, invertir, desmarcar.
* **Proteccion automatica**: nunca queda un grupo con TODOS sus archivos
  marcados (DCP solo avisa; aqui es imposible equivocarse).
* Clic en ☐/☒ o Espacio marca; doble clic abre; vista previa al costado.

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
