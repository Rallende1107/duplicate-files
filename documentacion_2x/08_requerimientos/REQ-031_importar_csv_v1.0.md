# REQ-031 — Inicio: importar CSV

| Campo | Valor |
|-------|-------|
| **ID** | REQ-031 |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Caso de uso base** | CU01 Inicio |
| **Pantalla / módulo afectado** | `gui/pantallas/inicio.py`, `core/analisis_guardado.py` |
| **Captura de referencia** | `SPEC.md` §4.1 (botón "CSV Importar", no ejecutado); `screenshots/01-inicio.png` |
| **Estándar** | Spec-Driven Development (SDD) |
| **Estado** | DRAFT |
| **Prioridad** | Baja |
| **Tipo** | función nueva |
| **Origen** | indicación del usuario 2026-12-06 (plan DC-05) |
| **Depende de** | REQ-009, REQ-024 |

---

## 1. Contexto
En el bloque "Cargar y guardar análisis" DCP tiene "CSV Importar". La SPEC no lo ejecutó.

## 2. Problemas
### PROB-01 — No existe
El programa exporta CSV (`core/engine.py:779`) pero no lo lee.

## 3. Definición funcional
### CAMBIO-01 — Botón "Importar CSV"
Abre un CSV y reconstruye la lista de resultados: grupos, archivos y marcas.
### CAMBIO-02 — Formatos aceptados
El CSV propio (`grupo;marcado;ruta;bytes;modificado;detalle`) y, según D-01, el de DCP.
### CAMBIO-03 — Verificación
Los archivos que ya no existen se descartan y se informa cuántos; grupos con un solo archivo
se retiran. El resultado importado se trata como Modo Regular salvo que el CSV diga otra cosa.
### Casos borde
CSV con columnas faltantes o separador distinto: mensaje claro, no se carga nada. Tamaño o
fecha que ya no coincide con el disco: fila con aviso (el contenido pudo cambiar).

## 4. Diseño técnico
### 4.1 `core/analisis_guardado.py`
`importar_csv(ruta) -> resultado, marcas, avisos`.
### 4.2 Contratos
El CSV propio pasa a ser también formato de entrada: se documenta en `03_contratos/`.
### 4.3 Cache
Sin cambio.
### 4.4 Sin cambios
Exportación (REQ-024).

## 5. Decisiones
| ID | Decisión | Resolución |
|----|----------|------------|
| D-01 | ¿Leer también el CSV que exporta DCP? | ABIERTA — propuesta: sí, si el usuario aporta un CSV de ejemplo exportado por DCP (sin él no se conoce el formato) |

## 6. Plan de pruebas (automatizadas)
- **Unit `tests/test_importar_csv.py`**: exportar e importar da el mismo resultado y marcas;
  archivo faltante se descarta; columna faltante se rechaza; cambio de tamaño genera aviso.
- **Humo de GUI**: `demos/demo.py 13 --foto --cerrar`.

## 7. Validación manual (demo)
| # | Comando / paso | Esperado |
|---|----------------|----------|
| 1 | Exportar la muestra a CSV, "Nuevo análisis", "Importar CSV" | Misma lista y marcas |

## 8. Notas de versión
Se puede importar una lista de duplicados desde CSV.
