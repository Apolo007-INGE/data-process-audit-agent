import os
import time
from datetime import date
from pathlib import Path

import altair as alt
import pandas as pd
from scipy import stats as scipy_stats
import streamlit as st
from dotenv import load_dotenv
from google import genai
from google.genai import types
from google.genai.errors import ClientError

from agent import Agent, detect_hidden_chars_in_columns

load_dotenv()

MODEL = "gemini-3.5-flash-lite"
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
REPORTS_DIR = BASE_DIR / "reports"
SCRIPTS_DIR = BASE_DIR / "scripts"

st.set_page_config(
    page_title="Data Process Audit Agent",
    page_icon="📊",
    layout="wide",
)


@st.cache_resource
def get_resources():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("No se encontró GEMINI_API_KEY en el archivo .env")
    client = genai.Client(api_key=api_key)
    agent = Agent(base_dir=str(BASE_DIR))
    return client, agent


def get_config(agent: Agent) -> types.GenerateContentConfig:
    hoy = date.today().isoformat()
    return types.GenerateContentConfig(
        system_instruction=(
            f"Hoy es {hoy}. Eres un analista de datos y mejora de procesos. "
            "Nunca inventes cifras: usa siempre profile_dataset y analyze_process_metric. "
            "Guarda los reportes en 'reports/' y los scripts en 'scripts/'. "
            "Responde en español y de forma concisa."
        ),
        tools=agent.tools,
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
    )


def call_gemini_with_retry(client, model, contents, config, max_retries=5):
    for attempt in range(max_retries):
        try:
            return client.models.generate_content(
                model=model,
                contents=contents,
                config=config,
            )
        except ClientError as e:
            if "429" in str(e) and attempt < max_retries - 1:
                wait_seconds = 35
                st.warning(
                    f"Límite de cuota (429). Esperando {wait_seconds}s para reintentar "
                    f"({attempt + 1}/{max_retries})..."
                )
                time.sleep(wait_seconds)
            else:
                raise


def list_folder(folder: Path) -> list[str]:
    if not folder.exists():
        return []
    return sorted(f.name for f in folder.iterdir() if f.is_file())


def list_datasets(folder: Path) -> list[str]:
    if not folder.exists():
        return []
    return sorted(
        f.name
        for f in folder.iterdir()
        if f.is_file() and f.suffix.lower() in (".csv", ".xlsx", ".xls")
    )


def render_3sigma_chart(df: pd.DataFrame, column: str, stats: dict):
    lcl = stats["limits_3sigma"]["lcl"]
    ucl = stats["limits_3sigma"]["ucl"]
    mean = stats["mean"]

    plot_df = pd.DataFrame({
        "index": df.index.astype(int),
        "value": pd.to_numeric(df[column], errors="coerce"),
    }).dropna()

    plot_df["estado"] = plot_df["value"].apply(
        lambda v: "Fuera de control" if (v > ucl or v < lcl) else "Normal"
    )

    line = alt.Chart(plot_df).mark_line(color="#6c8ebf", opacity=0.7).encode(
        x=alt.X("index:Q", title="Índice de fila"),
        y=alt.Y("value:Q", title=column, scale=alt.Scale(zero=False)),
    )

    points = alt.Chart(plot_df).mark_circle(size=55).encode(
        x="index:Q",
        y="value:Q",
        color=alt.Color(
            "estado:N",
            scale=alt.Scale(
                domain=["Normal", "Fuera de control"],
                range=["#2e86ab", "#d62828"],
            ),
            legend=alt.Legend(title="Estado"),
        ),
        tooltip=["index", "value", "estado"],
    )

    ref_df = pd.DataFrame({
        "label": ["UCL (+3σ)", "Media", "LCL (-3σ)"],
        "y": [ucl, mean, lcl],
        "color": ["#d62828", "#2a9d8f", "#d62828"],
    })

    rules = alt.Chart(ref_df).mark_rule(strokeDash=[6, 4], size=1.5).encode(
        y="y:Q",
        color=alt.Color("color:N", scale=None),
        tooltip=["label", "y"],
    )

    chart = (line + points + rules).properties(height=360).interactive()
    st.altair_chart(chart, use_container_width=True)


def render_pareto_chart(pareto_rows: list[dict], column: str):
    pareto_df = pd.DataFrame(pareto_rows).rename(columns={
        "category": "Categoría",
        "count": "Frecuencia",
        "pct": "% Individual",
        "cumulative_pct": "% Acumulado",
    })

    # Etiqueta corta solo para el eje X; el tooltip conserva el texto completo
    pareto_df["Etiqueta"] = pareto_df["Categoría"].astype(str).apply(
        lambda s: s if len(s) <= 28 else s[:25] + "..."
    )

    base = alt.Chart(pareto_df).encode(
        x=alt.X(
            "Etiqueta:N",
            sort=None,
            title=column,
            axis=alt.Axis(labelAngle=-30, labelLimit=180),
        )
    )

    bars = base.mark_bar(color="#2e86ab").encode(
        y=alt.Y("Frecuencia:Q", title="Frecuencia (conteo)"),
        tooltip=["Categoría", "Frecuencia", "% Individual", "% Acumulado"],
    )

    line = base.mark_line(color="#e76f51", point=True, strokeWidth=2.5).encode(
        y=alt.Y(
            "% Acumulado:Q",
            title="% Acumulado",
            scale=alt.Scale(domain=[0, 100]),
        ),
        tooltip=["Categoría", "Frecuencia", "% Individual", "% Acumulado"],
    )

    chart = (
        alt.layer(bars, line)
        .resolve_scale(y="independent")
        .properties(height=380)
    )
    st.altair_chart(chart, use_container_width=True)

    st.dataframe(
        pareto_df[["Categoría", "Frecuencia", "% Individual", "% Acumulado"]],
        use_container_width=True,
        hide_index=True,
        column_config={
            "Categoría": st.column_config.TextColumn(
                "Categoría",
                width="large",
                help="Valor único encontrado en la columna analizada.",
            ),
            "Frecuencia": st.column_config.NumberColumn(
                "Frecuencia (n)",
                help="Cantidad de veces que aparece esta categoría en la columna.",
            ),
            "% Individual": st.column_config.NumberColumn(
                "% Individual",
                format="%.2f%%",
                help="Porcentaje que representa esta categoría respecto al total de registros no nulos.",
            ),
            "% Acumulado": st.column_config.NumberColumn(
                "% Acumulado",
                format="%.2f%%",
                help="Suma progresiva de los porcentajes desde la categoría más frecuente (principio 80/20).",
            ),
        },
    )

    with st.expander("¿Cómo leer este diagrama de Pareto?"):
        st.markdown(
            "- **Barras azules (`Frecuencia`):** muestran cuántas veces se repite cada categoría, ordenadas de mayor a menor.\n"
            "- **Línea naranja (`% Acumulado`):** suma los porcentajes de izquierda a derecha hasta llegar a 100%.\n"
            "- **Regla 80/20:** busca el punto donde la línea cruza el 80%; esas primeras categorías concentran la mayor parte de los casos."
        )



def find_anova_candidates(df: pd.DataFrame) -> tuple[list[str], list[str]]:
    numeric_cols = []
    group_cols = []

    for col in df.columns:
        col_name = str(col)
        s_num = pd.to_numeric(df[col], errors="coerce")
        valid_num_ratio = s_num.notna().mean() if len(df) > 0 else 0

        if valid_num_ratio >= 0.7 and s_num.nunique(dropna=True) > 2:
            numeric_cols.append(col_name)

        n_unique = df[col].dropna().nunique()
        if 2 <= n_unique <= 20:
            group_counts = df[col].dropna().value_counts()
            if (group_counts >= 2).sum() >= 2:
                group_cols.append(col_name)

    return numeric_cols, group_cols


def render_anova_section(df: pd.DataFrame, numeric_cols: list[str], group_cols: list[str]):
    st.divider()
    st.subheader("Análisis ANOVA de un factor (Local)")

    if not numeric_cols or not group_cols:
        st.info(
            "Este dataset no tiene una combinación válida para ANOVA "
            "(se requiere al menos 1 variable numérica y 1 variable de agrupación "
            "con entre 2 y 20 categorías y mínimo 2 observaciones por grupo)."
        )
        return

    c_num, c_grp, c_alpha = st.columns([2, 2, 1])
    with c_num:
        target_col = st.selectbox("Variable numérica (respuesta Y)", numeric_cols, key="anova_y")
    with c_grp:
        # Evita seleccionar la misma columna como Y y factor si está en ambas listas
        valid_groups = [g for g in group_cols if g != target_col]
        if not valid_groups:
            st.info("No hay una columna de agrupación distinta a la variable numérica seleccionada.")
            return
        group_col = st.selectbox("Factor / grupo (X)", valid_groups, key="anova_x")
    with c_alpha:
        alpha = st.number_input("α (significancia)", min_value=0.01, max_value=0.10, value=0.05, step=0.01)

    work = pd.DataFrame({
        "group": df[group_col].astype(str),
        "value": pd.to_numeric(df[target_col], errors="coerce"),
    }).dropna()

    # Conservar solo grupos con al menos 2 datos
    counts = work["group"].value_counts()
    valid_labels = counts[counts >= 2].index.tolist()
    work = work[work["group"].isin(valid_labels)]

    if len(valid_labels) < 2:
        st.warning("Se necesitan al menos 2 grupos con 2 o más registros numéricos válidos.")
        return

    samples = [work.loc[work["group"] == g, "value"].to_numpy() for g in valid_labels]
    f_stat, p_val = scipy_stats.f_oneway(*samples)

    # Tamaño del efecto: Eta cuadrada (SS_between / SS_total)
    grand_mean = work["value"].mean()
    ss_total = ((work["value"] - grand_mean) ** 2).sum()
    ss_between = sum(len(s) * ((s.mean() - grand_mean) ** 2) for s in samples)
    eta_sq = float(ss_between / ss_total) if ss_total > 0 else 0.0

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Estadístico F", f"{f_stat:.4f}")
    m2.metric("Valor p", f"{p_val:.4g}")
    m3.metric("Eta² (efecto)", f"{eta_sq:.3f}")
    m4.metric("Grupos evaluados", len(valid_labels))

    if p_val < alpha:
        st.success(
            f"**Se rechaza H₀ (p < {alpha:.2f}):** existen diferencias estadísticamente "
            f"significativas en la media de `{target_col}` según `{group_col}`."
        )
    else:
        st.info(
            f"**No se rechaza H₀ (p ≥ {alpha:.2f}):** no hay evidencia suficiente de "
            f"diferencias en la media de `{target_col}` entre los grupos de `{group_col}`."
        )

    # Boxplot comparativo en Altair
    boxplot = (
        alt.Chart(work)
        .mark_boxplot(extent="min-max", size=35)
        .encode(
            x=alt.X("group:N", title=group_col),
            y=alt.Y("value:Q", title=target_col, scale=alt.Scale(zero=False)),
            color=alt.Color("group:N", legend=None),
        )
        .properties(height=340)
    )
    st.altair_chart(boxplot, use_container_width=True)

    summary = (
        work.groupby("group")["value"]
        .agg(
            n="count",
            media="mean",
            desv_std="std",
            mediana="median",
            minimo="min",
            maximo="max",
        )
        .reset_index()
        .rename(columns={"group": group_col})
        .sort_values("media", ascending=False)
    )
    st.dataframe(summary.round(4), use_container_width=True, hide_index=True)

# --- Inicialización ---
try:
    client, agent = get_resources()
except Exception as e:
    st.error(f"Error al inicializar el agente: {e}")
    st.stop()

if "messages" not in st.session_state:
    st.session_state.messages = []
if "gemini_history" not in st.session_state:
    st.session_state.gemini_history = []

# --- Barra lateral ---
with st.sidebar:
    st.header("🧭 Navegación")
    view = st.radio(
        "Modo de vista",
        ["💬 Chat con el Agente", "🔍 Explorador y Gráficas (Local)"],
        label_visibility="collapsed",
    )

    st.divider()
    st.header("📁 Archivos del proyecto")

    uploaded = st.file_uploader(
        "Subir dataset a data/",
        type=["csv", "xlsx", "xls"],
        help="El archivo se guarda localmente en la carpeta data/.",
    )
    if uploaded is not None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        dest = DATA_DIR / uploaded.name
        dest.write_bytes(uploaded.getbuffer())
        st.success(f"Guardado: data/{uploaded.name}")

    st.divider()
    st.subheader("data/")
    for name in list_folder(DATA_DIR) or ["(vacío)"]:
        st.caption(f"• {name}")

    st.subheader("reports/")
    for name in list_folder(REPORTS_DIR) or ["(vacío)"]:
        st.caption(f"• {name}")

    st.subheader("scripts/")
    for name in list_folder(SCRIPTS_DIR) or ["(vacío)"]:
        st.caption(f"• {name}")

    if view == "💬 Chat con el Agente":
        st.divider()
        if st.button("Limpiar conversación", use_container_width=True):
            st.session_state.messages = []
            st.session_state.gemini_history = []
            st.rerun()

# --- Encabezado principal ---
st.title("📊 Data Process Audit Agent")
st.caption(
    "Auditoría local de datasets (.csv / .xlsx): detección de encabezados, encoding, "
    "caracteres ocultos, límites 3-sigma / IQR y análisis Pareto."
)

# ==============================================================================
# VISTA 1: CHAT CON EL AGENTE (GEMINI)
# ==============================================================================
if view == "💬 Chat con el Agente":
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            if msg.get("tool_calls"):
                with st.expander(f"Herramientas ejecutadas ({len(msg['tool_calls'])})"):
                    for tc in msg["tool_calls"]:
                        st.markdown(f"**`{tc['name']}`** con `{tc['args']}`")
            st.markdown(msg["content"])

    prompt = st.chat_input(
        "Ej: Audita los archivos en data/ e indícame encoding, encabezados y caracteres ocultos."
    )

    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        st.session_state.gemini_history.append(
            types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
        )

        config = get_config(agent)
        tool_logs = []
        final_text = ""

        with st.chat_message("assistant"):
            with st.status("Analizando solicitud...", expanded=True) as status:
                try:
                    while True:
                        response = call_gemini_with_retry(
                            client, MODEL, st.session_state.gemini_history, config
                        )
                        time.sleep(4)  # Mantiene el ritmo por debajo de 15 req/min

                        if response.candidates and response.candidates[0].content:
                            st.session_state.gemini_history.append(
                                response.candidates[0].content
                            )

                        if response.function_calls:
                            tool_parts = []
                            for call in response.function_calls:
                                args = dict(call.args or {})
                                st.write(f"Ejecutando **`{call.name}`** `{args}`")
                                result = agent.execute_tool(call.name, args)
                                tool_logs.append({"name": call.name, "args": args})
                                tool_parts.append(
                                    types.Part.from_function_response(
                                        name=call.name, response=result
                                    )
                                )
                            st.session_state.gemini_history.append(
                                types.Content(role="user", parts=tool_parts)
                            )
                        else:
                            final_text = response.text or "(Sin respuesta de texto)"
                            break

                    status.update(
                        label="Análisis completado", state="complete", expanded=False
                    )
                except Exception as e:
                    status.update(label="Error durante el análisis", state="error")
                    final_text = f"Ocurrió un error: {e}"

            st.markdown(final_text)

        st.session_state.messages.append(
            {"role": "assistant", "content": final_text, "tool_calls": tool_logs}
        )

# ==============================================================================
# VISTA 2: EXPLORADOR Y GRÁFICAS LOCALES (SIN GASTAR CUOTA DE API)
# ==============================================================================
else:
    datasets = list_datasets(DATA_DIR)
    if not datasets:
        st.info("No hay archivos .csv o .xlsx en `data/`. Sube uno desde la barra lateral.")
        st.stop()

    selected_file = st.selectbox("Selecciona un dataset en `data/`", datasets)
    rel_path = f"data/{selected_file}"

    try:
        df, meta = agent._load_dataframe_with_meta(rel_path)
    except Exception as e:
        st.error(f"No se pudo cargar `{rel_path}`: {e}")
        st.stop()

    # Métricas rápidas del dataset
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Filas", f"{len(df):,}", help="Total de registros leídos después de la fila de encabezado.")
    c2.metric("Columnas", f"{len(df.columns):,}", help="Total de campos o variables detectadas en la tabla.")
    c3.metric("Duplicados", f"{int(df.duplicated().sum()):,}", help="Filas exactamente idénticas a otra fila anterior.")
    c4.metric("Encoding", meta["encoding"], help="Codificación de texto usada para abrir el archivo (excel, utf-8-sig, cp1252 o latin-1).")
    c5.metric("Encabezado (fila)", meta["suggested_header_row"], help="Índice (empezando en 0) donde el agente detectó los nombres reales de columna, saltando títulos previos.")


    # Diagnóstico de higiene de nombres de columna
    hidden_issues = detect_hidden_chars_in_columns(df.columns)
    if hidden_issues:
        with st.expander(f"⚠️ Problemas de higiene en {len(hidden_issues)} columna(s)"):
            st.json(hidden_issues)

    # Vista previa de tabla
    st.subheader("Vista previa de la tabla")
    n_rows = st.slider(
        "Número de filas a mostrar",
        min_value=5,
        max_value=min(500, max(len(df), 5)),
        value=min(20, max(len(df), 5)),
    )
    st.dataframe(df.head(n_rows), use_container_width=True)

    st.divider()

    # Gráficas 3-sigma / Pareto locales
    st.subheader("Análisis local de columna (3-sigma / IQR / Pareto)")
    col_a, col_b = st.columns([3, 1])
    with col_a:
        selected_col = st.selectbox("Columna a analizar", [str(c) for c in df.columns])
    with col_b:
        top_n = st.number_input("Top N (Pareto)", min_value=3, max_value=30, value=10)

    analysis = agent.analyze_process_metric(rel_path, selected_col, top_n=int(top_n))

    if "error" in analysis:
        st.warning(analysis["error"])
    elif analysis["metric_type"] == "numeric":
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Media", analysis["mean"])
        m2.metric("Desv. estándar", analysis["std"])
        m3.metric("Atípicos 3-sigma", analysis["outliers_3sigma_count"])
        m4.metric("Atípicos IQR", analysis["outliers_iqr_count"])

        st.caption(
            f"Límites 3σ: **[{analysis['limits_3sigma']['lcl']}, {analysis['limits_3sigma']['ucl']}]** · "
            f"Límites IQR: **[{analysis['limits_iqr']['low']}, {analysis['limits_iqr']['high']}]**"
        )
        render_3sigma_chart(df, selected_col, analysis)
        with st.expander("¿Qué significan estas siglas (UCL, LCL, IQR)?"):
            st.markdown(
                "- **Media:** promedio central de la columna.\n"
                "- **Desv. estándar (`σ`):** qué tanto se dispersan los datos respecto al promedio.\n"
                "- **LCL (-3σ) / UCL (+3σ):** límite inferior y superior de control. Un punto fuera de ese rango se marca en rojo como posible valor atípico o evento especial.\n"
                "- **IQR (Rango Intercuartílico):** método alternativo basado en percentiles (`Q1` a `Q3`), útil cuando los datos tienen sesgo o extremos fuertes."
            )

    else:
        st.caption(
            f"Registros no nulos: **{analysis['total_non_null']:,}** · "
            f"Categorías únicas: **{analysis['unique_categories']:,}**"
        )
        render_pareto_chart(analysis["pareto"], selected_col)
    num_cols, grp_cols = find_anova_candidates(df)
    render_anova_section(df, num_cols, grp_cols)
