"""
Script de Limpieza y Preprocesamiento de Datos
----------------------------------------------
Este script explica paso a paso cómo limpiar los archivos Excel institucionales
en la carpeta 'data/' (IPL_01.xlsx, lp_2026.xlsx, lp_cvm_1992_2026.xlsx) utilizando pandas.

Pasos generales:
1. Inspeccionar y omitir filas de metadatos o títulos institucionales (skiprows).
2. Eliminar columnas completamente vacías o sin nombre útil ('Unnamed').
3. Eliminar filas duplicadas.
4. Exportar los datos limpios a la carpeta reports/ o una carpeta de salida.
"""

import os
import pandas as pd

def limpiar_ipl_01():
    print("--- Limpiando data/IPL_01.xlsx ---")
    path = "data/IPL_01.xlsx"
    
    # Paso 1: Cargar el archivo completo para inspección
    df = pd.read_excel(path)
    print(f"Dimensiones originales: {df.shape}")
    
    # Paso 2: Identificar y eliminar columnas 'Unnamed' o vacías si no aportan
    # (En IPL_01 muchas columnas son parte de una tabla ancha o celdas combinadas)
    # Limpiamos filas duplicadas
    df_clean = df.drop_duplicates()
    print(f"Filas tras eliminar duplicados: {df_clean.shape[0]}")
    
    # Guardar ejemplo limpio
    output_path = "reports/IPL_01_limpio.csv"
    df_clean.to_csv(output_path, index=False)
    print(f"Guardado archivo limpio en: {output_path}\n")

def limpiar_lp_2026():
    print("--- Limpiando data/lp_2026.xlsx ---")
    path = "data/lp_2026.xlsx"
    
    # Paso 1: Cargar omitiendo filas de cabecera institucional si es necesario (ej. skiprows=4)
    # O inspeccionando el archivo. Aquí leemos directo y depuramos.
    df = pd.read_excel(path)
    print(f"Dimensiones originales: {df.shape}")
    
    # Paso 2: Eliminar columnas 100% nulas (ej. 'Unnamed: 1')
    df_clean = df.dropna(axis=1, how='all')
    
    # Paso 3: Eliminar filas duplicadas
    df_clean = df_clean.drop_duplicates()
    print(f"Dimensiones tras limpieza: {df_clean.shape}")
    
    output_path = "reports/lp_2026_limpio.csv"
    df_clean.to_csv(output_path, index=False)
    print(f"Guardado archivo limpio en: {output_path}\n")

def limpiar_lp_cvm():
    print("--- Limpiando data/lp_cvm_1992_2026.xlsx ---")
    path = "data/lp_cvm_1992_2026.xlsx"
    
    df = pd.read_excel(path)
    print(f"Dimensiones originales: {df.shape}")
    
    # Paso 2: Eliminar columnas 100% nulas
    df_clean = df.dropna(axis=1, how='all')
    
    # Paso 3: Eliminar filas duplicadas
    df_clean = df_clean.drop_duplicates()
    print(f"Dimensiones tras limpieza: {df_clean.shape}")
    
    output_path = "reports/lp_cvm_1992_2026_limpio.csv"
    df_clean.to_csv(output_path, index=False)
    print(f"Guardado archivo limpio en: {output_path}\n")

if __name__ == "__main__":
    os.makedirs("reports", exist_ok=True)
    limpiar_ipl_01()
    limpiar_lp_2026()
    limpiar_lp_cvm()
    print("¡Proceso de limpieza completado con éxito!")
