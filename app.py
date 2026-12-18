import os
import time
from datetime import date
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv
from google import genai
from google.genai import types
from google.genai.errors import ClientError

from agent import Agent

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

# --- Historial visual ---
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        if msg.get("tool_calls"):
            with st.expander(f"Herramientas ejecutadas ({len(msg['tool_calls'])})"):
                for tc in msg["tool_calls"]:
                    st.markdown(f"**`{tc['name']}`** con `{tc['args']}`")
        st.markdown(msg["content"])

# --- Entrada del usuario ---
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

                status.update(label="Análisis completado", state="complete", expanded=False)
            except Exception as e:
                status.update(label="Error durante el análisis", state="error")
                final_text = f"Ocurrió un error: {e}"

        st.markdown(final_text)

    st.session_state.messages.append(
        {"role": "assistant", "content": final_text, "tool_calls": tool_logs}
    )
