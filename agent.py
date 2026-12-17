import os
from pathlib import Path
import pandas as pd
from google.genai import types

class Agent:
    def __init__(self, base_dir="."):
        self.base_dir = Path(base_dir).resolve()
        self.allowed_read_dirs = [
            (self.base_dir / "data").resolve(),
            (self.base_dir / "reports").resolve(),
            (self.base_dir / "scripts").resolve(),
        ]
        self.allowed_write_dirs = [
            (self.base_dir / "reports").resolve(),
            (self.base_dir / "scripts").resolve(),
        ]

        # Asegurar que las carpetas base existan
        for folder in self.allowed_read_dirs:
            folder.mkdir(parents=True, exist_ok=True)

        self.tools = [
            types.Tool(
                function_declarations=[
                    types.FunctionDeclaration(
                        name="list_files_in_dir",
                        description="Lista los archivos en un directorio permitido (data, reports o scripts).",
                        parameters={
                            "type": "object",
                            "properties": {
                                "directory": {
                                    "type": "string",
                                    "description": "Ruta relativa del directorio (por defecto 'data')."
                                }
                            },
                            "required": []
                        }
                    ),
                    types.FunctionDeclaration(
                        name="read_file",
                        description="Lee el contenido de un archivo de texto dentro de data, reports o scripts.",
                        parameters={
                            "type": "object",
                            "properties": {
                                "path": {
                                    "type": "string",
                                    "description": "Ruta relativa del archivo a leer."
                                }
                            },
                            "required": ["path"]
                        }
                    ),
                    types.FunctionDeclaration(
                        name="edit_file",
                        description="Crea o edita un archivo dentro de reports o scripts.",
                        parameters={
                            "type": "object",
                            "properties": {
                                "path": {
                                    "type": "string",
                                    "description": "Ruta relativa dentro de reports/ o scripts/."
                                },
                                "prev_text": {
                                    "type": "string",
                                    "description": "Texto a reemplazar (vacío si es archivo nuevo)."
                                },
                                "new_text": {
                                    "type": "string",
                                    "description": "Texto nuevo a escribir."
                                }
                            },
                            "required": ["path", "new_text"]
                        }
                    ),
                    types.FunctionDeclaration(
                        name="profile_dataset",
                        description="Audita un archivo .csv o .xlsx en data/: filas, columnas, tipos, nulos, duplicados y estadísticos básicos.",
                        parameters={
                            "type": "object",
                            "properties": {
                                "path": {
                                    "type": "string",
                                    "description": "Ruta relativa del dataset (ej. 'data/produccion.csv')."
                                }
                            },
                            "required": ["path"]
                        }
                    ),
                    types.FunctionDeclaration(
                        name="analyze_process_metric",
                        description="Analiza una columna de un dataset .csv/.xlsx. Si es numérica calcula límites 3-sigma e IQR y detecta atípicos; si es categórica devuelve tabla de Pareto.",
                        parameters={
                            "type": "object",
                            "properties": {
                                "path": {
                                    "type": "string",
                                    "description": "Ruta relativa del dataset (ej. 'data/produccion.csv')."
                                },
                                "column": {
                                    "type": "string",
                                    "description": "Nombre exacto de la columna a analizar."
                                },
                                "top_n": {
                                    "type": "integer",
                                    "description": "Número máximo de categorías o ejemplos atípicos a devolver (por defecto 10)."
                                }
                            },
                            "required": ["path", "column"]
                        }
                    ),
                ]
            )
        ]

    # --- Sandbox y utilidades internas ---

    def _resolve_safe_path(self, raw_path: str, mode: str = "read") -> Path:
        target = (self.base_dir / raw_path).resolve()
        allowed = self.allowed_read_dirs if mode == "read" else self.allowed_write_dirs

        is_allowed = any(
            target == root or root in target.parents
            for root in allowed
        )
        if not is_allowed:
            nombres = ", ".join(p.name for p in allowed)
            raise PermissionError(
                f"Acceso denegado a '{raw_path}'. Solo se permite ({mode}) en: {nombres}"
            )
        return target

    def _load_dataframe(self, path: str) -> pd.DataFrame:
        safe_path = self._resolve_safe_path(path, mode="read")
        if not safe_path.exists():
            raise FileNotFoundError(f"No existe el archivo: {path}")

        suffix = safe_path.suffix.lower()
        if suffix == ".csv":
            return pd.read_csv(safe_path)
        elif suffix in (".xlsx", ".xls"):
            return pd.read_excel(safe_path)
        else:
            raise ValueError(f"Formato no soportado '{suffix}'. Usa .csv o .xlsx.")

    # --- Herramientas base ---

    def list_files_in_dir(self, directory="data"):
        print(f"  [Herramienta] list_files_in_dir({directory})")
        try:
            safe_dir = self._resolve_safe_path(directory, mode="read")
            return {"directory": directory, "files": sorted(os.listdir(safe_dir))}
        except Exception as e:
            return {"error": str(e)}

    def read_file(self, path):
        print(f"  [Herramienta] read_file({path})")
        try:
            safe_path = self._resolve_safe_path(path, mode="read")
            with open(safe_path, "r", encoding="utf-8") as f:
                return {"content": f.read()}
        except Exception as e:
            return {"error": str(e)}

    def edit_file(self, path, new_text, prev_text=""):
        print(f"  [Herramienta] edit_file({path})")
        try:
            safe_path = self._resolve_safe_path(path, mode="write")
            existed = safe_path.exists()

            if existed and prev_text:
                with open(safe_path, "r", encoding="utf-8") as f:
                    content = f.read()
                if prev_text not in content:
                    return {"error": f"No se encontró el texto a reemplazar en {path}"}
                content = content.replace(prev_text, new_text)
            else:
                safe_path.parent.mkdir(parents=True, exist_ok=True)
                content = new_text

            with open(safe_path, "w", encoding="utf-8") as f:
                f.write(content)

            action = "editado" if existed and prev_text else "creado"
            return {"result": f"Archivo {path} {action} correctamente."}
        except Exception as e:
            return {"error": str(e)}

    # --- Herramientas analíticas (pandas) ---

    def profile_dataset(self, path: str):
        print(f"  [Herramienta] profile_dataset({path})")
        try:
            df = self._load_dataframe(path)
            n_rows = int(len(df))
            duplicates = int(df.duplicated().sum())

            columns_summary = []
            for col in df.columns:
                series = df[col]
                null_count = int(series.isna().sum())
                info = {
                    "column": str(col),
                    "dtype": str(series.dtype),
                    "nulls": null_count,
                    "null_pct": round((null_count / n_rows) * 100, 2) if n_rows > 0 else 0.0,
                    "unique": int(series.nunique(dropna=True)),
                }

                if pd.api.types.is_numeric_dtype(series) and series.notna().any():
                    q1 = float(series.quantile(0.25))
                    q3 = float(series.quantile(0.75))
                    info["stats"] = {
                        "mean": round(float(series.mean()), 4),
                        "median": round(float(series.median()), 4),
                        "std": round(float(series.std()), 4) if series.notna().sum() > 1 else 0.0,
                        "min": round(float(series.min()), 4),
                        "q1": round(q1, 4),
                        "q3": round(q3, 4),
                        "iqr": round(q3 - q1, 4),
                        "max": round(float(series.max()), 4),
                    }
                columns_summary.append(info)

            return {
                "path": path,
                "rows": n_rows,
                "cols": int(len(df.columns)),
                "duplicate_rows": duplicates,
                "columns": columns_summary,
            }
        except Exception as e:
            return {"error": str(e)}

    def analyze_process_metric(self, path: str, column: str, top_n: int = 10):
        print(f"  [Herramienta] analyze_process_metric({path}, column={column})")
        try:
            df = self._load_dataframe(path)

            if column not in df.columns:
                return {
                    "error": f"La columna '{column}' no existe.",
                    "valid_columns": [str(c) for c in df.columns],
                }

            series = df[column].dropna()
            if series.empty:
                return {"error": f"La columna '{column}' no tiene datos válidos (solo nulos)."}

            # Caso numérico: control estadístico 3-sigma + IQR
            if pd.api.types.is_numeric_dtype(series):
                mean = float(series.mean())
                std = float(series.std()) if len(series) > 1 else 0.0
                ucl = mean + 3 * std
                lcl = mean - 3 * std

                q1 = float(series.quantile(0.25))
                q3 = float(series.quantile(0.75))
                iqr = q3 - q1
                iqr_low = q1 - 1.5 * iqr
                iqr_high = q3 + 1.5 * iqr

                out_3s = df[(df[column] > ucl) | (df[column] < lcl)]
                out_iqr = df[(df[column] > iqr_high) | (df[column] < iqr_low)]

                return {
                    "metric_type": "numeric",
                    "column": column,
                    "count": int(len(series)),
                    "mean": round(mean, 4),
                    "std": round(std, 4),
                    "limits_3sigma": {"lcl": round(lcl, 4), "ucl": round(ucl, 4)},
                    "outliers_3sigma_count": int(len(out_3s)),
                    "limits_iqr": {"low": round(iqr_low, 4), "high": round(iqr_high, 4)},
                    "outliers_iqr_count": int(len(out_iqr)),
                    "sample_outliers_3sigma": [
                        {"row_index": int(idx), "value": round(float(val), 4)}
                        for idx, val in out_3s[column].head(top_n).items()
                    ],
                }

            # Caso categórico: análisis Pareto
            counts = series.astype(str).value_counts()
            total = int(counts.sum())
            pareto_rows = []
            cum_pct = 0.0

            for cat, count in counts.head(top_n).items():
                pct = (int(count) / total) * 100
                cum_pct += pct
                pareto_rows.append({
                    "category": str(cat),
                    "count": int(count),
                    "pct": round(pct, 2),
                    "cumulative_pct": round(cum_pct, 2),
                })

            return {
                "metric_type": "categorical_pareto",
                "column": column,
                "total_non_null": total,
                "unique_categories": int(len(counts)),
                "pareto": pareto_rows,
            }
        except Exception as e:
            return {"error": str(e)}

    # --- Despachador ---

    def execute_tool(self, name, args):
        print(f"  -> Modelo solicita: {name} con {args}")
        if name == "list_files_in_dir":
            return self.list_files_in_dir(**args)
        elif name == "read_file":
            return self.read_file(**args)
        elif name == "edit_file":
            return self.edit_file(**args)
        elif name == "profile_dataset":
            return self.profile_dataset(**args)
        elif name == "analyze_process_metric":
            return self.analyze_process_metric(**args)
        return {"error": f"Herramienta desconocida: {name}"}
