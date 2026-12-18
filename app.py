import os
import time
from datetime import date
from pathlib import Path

import altair as alt
import pandas as pd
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
    pareto_df = pd.DataFrame(pareto_rows)

    base = alt.Chart(pareto_df).encode(
        x=alt.X("category:N", sort=None, title=column)
    )

    bars = base.mark_bar(color="#2e86ab").encode(
        y=alt.Y("count:Q", title="Frecuencia"),
        tooltip=["category", "count", "pct", "cumulative_pct"],
    )

    line = base.mark_line(color="#e76f51", point=True, strokeWidth=2.5).encode(
        y=alt.Y(
            "cumulative_pct:Q",
            title="% Acumulado",
            scale=alt.Scale(domain=[0, 100]),
        ),
        tooltip=["category", "count", "pct", "cumulative_pct"],
    )

    chart = (
        alt.layer(bars, line)
        .resolve_scale(y="independent")
        .properties(height=360)
    )
    st.altair_chart(chart, use_container_width=True)
    st.dataframe(pareto_df, use_container_width=True, hide_index=True)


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
    c1.metric("Filas", f"{len(df):,}")
    c2.metric("Columnas", f"{len(df.columns):,}")
    c3.metric("Duplicados", f"{int(df.duplicated().sum()):,}")
    c4.metric("Encoding", meta["encoding"])
    c5.metric("Encabezado (fila)", meta["suggested_header_row"])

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
    else:
        st.caption(
            f"Registros no nulos: **{analysis['total_non_null']:,}** · "
            f"Categorías únicas: **{analysis['unique_categories']:,}**"
        )
        render_pareto_chart(analysis["pareto"], selected_col)
