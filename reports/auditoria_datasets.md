# Auditoría de Encoding y Estructura de Datasets en data/

Fecha de análisis: 2026-12-18

## Resumen de Hallazgos

1. **`IPL_01.xlsx`**:
   - **Encoding**: Formato nativo Excel (`.xlsx`), sin problemas de codificación de texto.
   - **Encabezados desplazados**: Sí. Posee 7 filas de metadatos/títulos previos a los datos tabulares (`skiprows_for_pandas = 7`).
   - **Higiene de columnas**: No se detectaron caracteres ocultos ni espacios extra en los nombres de columna detectados tras ajustar el encabezado.

2. **`lp_2026.xlsx`**:
   - **Encoding**: Formato nativo Excel (`.xlsx`).
   - **Encabezados desplazados**: No requiere desplazamiento (`skiprows_for_pandas = 0`), sin embargo, contiene columnas sin nombre (`Unnamed: 1`) y un porcentaje alto de valores nulos o celdas vacías estructurales.
   - **Higiene de columnas**: Sin caracteres ocultos.

3. **`lp_cvm_1992_2026.xlsx`**:
   - **Encoding**: Formato nativo Excel (`.xlsx`).
   - **Encabezados desplazados**: No requiere desplazamiento (`skiprows_for_pandas = 0`), pero presenta columnas vacías o sin nombre estructurado (`Unnamed: 1`).
   - **Higiene de columnas**: Sin caracteres ocultos.
