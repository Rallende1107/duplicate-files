# imgdupe — duplicados de imagen *visuales*

Duplicate Cleaner, en modo hash, compara bytes: dos WebP con la misma imagen
pero recodificados le pasan por debajo del radar. `imgdupe` compara la
**imagen**, no el archivo.

## Cómo funciona

1. **dHash** (gradiente 8×8) + **pHash** (DCT 8×8) → dos huellas de 64 bits.
2. **Indexado multi-banda**: en vez de comparar todo contra todo, agrupa por
   trozos de hash (principio del palomar). Escala a decenas de miles de imágenes.
3. **Verificación real**: cada par candidato se confirma con **SSIM** sobre
   miniaturas 128×128 + delta de color. Esto es lo que mata los falsos positivos
   que sí sufren las herramientas que solo usan hash perceptual.
4. Agrupado union-find → elección del archivo a conservar → acción reversible.

## Uso

```powershell
python E:\__Images\_tools\imgdupe.py .                      # informe
python E:\__Images\_tools\imgdupe.py . --html reporte.html  # informe visual
python E:\__Images\_tools\imgdupe.py D:\fotos E:\backup     # varias carpetas
```

### Precisión

| perfil | hamming | SSIM | detecta |
|---|---|---|---|
| `exacto` | 0 | — | solo idénticos byte a byte |
| `estricto` | ≤4 | ≥0.97 | recodificaciones, recompresiones |
| `normal` (def.) | ≤8 | ≥0.90 | + reescalados, retoques leves |
| `amplio` | ≤14 | ≥0.80 | + recortes y ediciones (más falsos positivos) |

También `--hamming N` y `--ssim 0.xx` para ajustar a mano.

### Cuál conservar

`--keep mejor` (def., más píxeles → más peso) · `mayor` · `menor` · `antiguo` ·
`reciente` · `nombre-largo` · `nombre-corto`

`--prefer "^DevLog-"` fuerza a conservar los que casen con ese regex — útil
para quedarse con el nombre catalogado en vez del re-export corto.

### Acciones (nada se toca sin `--apply`)

```powershell
imgdupe.py . --move-to .\_dupes            # simula
imgdupe.py . --move-to .\_dupes --apply    # mueve + deja _undo_*.json
imgdupe.py --undo .\_dupes\_undo_XXX.json --apply   # revierte
imgdupe.py . --delete --apply              # borra (irreversible)
```

### Otras opciones

`--rotations` (rotadas/espejadas) · `--exclude REGEX` · `--min-bytes N` ·
`--no-recursive` · `--csv` · `--json` · `--exhaustive` · `--no-cache`

El cache de hashes vive en `~\.imgdupe\cache.db`; los re-escaneos solo procesan
lo que cambió.

## Requisitos

Pillow y numpy (ya instalados en Python 3.14 de este equipo).
