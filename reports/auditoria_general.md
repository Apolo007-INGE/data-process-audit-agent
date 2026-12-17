# Reporte de Auditoría de Datos: Líneas de Pobreza e IPL

Se han analizado los datasets institucionales disponibles en el directorio `data/`:

1. **`data/IPL_01.xlsx`**
   - **Dimensiones:** 20 filas x 39 columnas.
   - **Estructura:** Contiene información detallada sobre índices de precios y líneas de pobreza (IPL), con presencia de metadatos institucionales (INEGI) en las primeras filas y celdas vacías/nulas (aprox. 35-70% de nulos por columna debido a la estructura de reporte tabulado).
   
2. **`data/lp_2026.xlsx`**
   - **Dimensiones:** 15 filas x 3 columnas.
   - **Estructura:** Líneas de Pobreza actualizadas a octubre de 2026. Presenta filas duplicadas y columnas auxiliares vacías (`Unnamed: 1`).

3. **`data/lp_cvm_1992_2026.xlsx`**
   - **Dimensiones:** 21 filas x 3 columnas.
   - **Estructura:** Serie histórica de Líneas de Pobreza (CVM) desde 1992 hasta 2026. Requiere limpieza de cabeceras y manejo de valores nulos.

## Recomendaciones de Calidad y Mejora de Procesos
- **Limpieza de Encabezados:** Omitir las primeras filas de metadatos institucionales al parsear los datasets para análisis automatizados.
- **Normalización:** Estandarizar los nombres de las columnas y eliminar columnas completamente vacías (`Unnamed`).
- **Control de Duplicados:** Remover las filas duplicadas detectadas en `lp_2026.xlsx` y `lp_cvm_1992_2026.xlsx`.
