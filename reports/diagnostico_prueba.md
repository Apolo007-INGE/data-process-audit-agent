# Reporte Ejecutivo: Diagnóstico de Calidad de Datos

Fecha de auditoría: 2023-10-25  
Directorio analizado: `data/`

## Resumen Ejecutivo

Se realizó una auditoría de calidad de datos sobre tres archivos Excel institucionales ubicados en el directorio `data/`:
1. `IPL_01.xlsx`
2. `lp_2026.xlsx`
3. `lp_cvm_1992_2026.xlsx`

Los resultados evidencian retos estructurales típicos en archivos provenientes de hojas de cálculo gubernamentales o institucionales (como INEGI): presencia de metadatos o títulos institucionales en las primeras filas, columnas sin nombre (`Unnamed`), altos porcentajes de valores nulos debido a formato tabular anidado o celdas combinadas, y filas duplicadas.

---

## Detalle por Dataset

### 1. `IPL_01.xlsx`
- **Dimensiones:** 20 filas × 39 columnas.
- **Filas duplicadas:** 6 filas.
- **Problemas detectados:**
  - **Estructura de metadatos:** La primera columna contiene encabezados institucionales ("Instituto Nacional de Estadística y Geografía (INEGI)") y las celdas superiores contienen información descriptiva en lugar de datos tabulares limpios.
  - **Columnas sin nombre:** Cuenta con 38 columnas adicionales nombradas genéricamente como `Unnamed: 1` hasta `Unnamed: 38`.
  - **Nulos elevados:** Las columnas `Unnamed` presentan un porcentaje de nulos del 70% (14 de 20 filas), lo que indica una estructura dispersa o uso de celdas combinadas/espacios de diseño en Excel.

### 2. `lp_2026.xlsx`
- **Dimensiones:** 15 filas × 3 columnas.
- **Filas duplicadas:** 2 filas.
- **Problemas detectados:**
  - **Columna completamente vacía:** La columna `Unnamed: 1` tiene un 100% de valores nulos (15/15).
  - **Estructura tabular deficiente:** La primera columna contiene títulos largos ("INEGI. Líneas de Pobreza (LP) octubre 2026") y la tercera columna (`Unnamed: 2`) tiene 46.67% de nulos, reflejando saltos de sección o metadatos incrustados.

### 3. `lp_cvm_1992_2026.xlsx`
- **Dimensiones:** 21 filas × 3 columnas.
- **Filas duplicadas:** 2 filas.
- **Problemas detectados:**
  - **Columna completamente vacía:** Al igual que el archivo anterior, `Unnamed: 1` posee 100% de nulos (21/21).
  - **Valores nulos y metadatos:** La columna principal tiene un 14.29% de nulos y `Unnamed: 2` un 42.86%, lo que sugiere que las hojas contienen notas al pie o títulos mezclados con los datos.

---

## Recomendaciones de Limpieza y Mejora

1. **Estandarización de Encabezados:** Omitir las primeras filas de metadatos institucionales y definir explícitamente los nombres de las columnas reales mediante scripts de preprocesamiento (Python/Pandas `skiprows`).
2. **Eliminación de Columnas Vacías:** Remover columnas con 100% de nulos (como `Unnamed: 1` en los archivos `lp_2026.xlsx` y `lp_cvm_1992_2026.xlsx`).
3. **Depuración de Duplicados:** Filtrar y eliminar las filas duplicadas identificadas en cada archivo antes de alimentar cualquier modelo analítico o base de datos centralizada.
4. **Validación de Tipos de Dato:** Forzar conversiones numéricas en las columnas de valores monetarios o índices una vez depurada la estructura tabular.
