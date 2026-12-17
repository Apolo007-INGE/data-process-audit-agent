import os
from datetime import date
from dotenv import load_dotenv
from google import genai
from google.genai import types
from agent import Agent

load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
agent = Agent()

MODEL = "gemini-3.5-flash-lite"
hoy = date.today().isoformat()

history = []

config = types.GenerateContentConfig(
    system_instruction=(
        f"Hoy es {hoy}. Eres un analista de datos y mejora de procesos. "
        "Nunca inventes cifras: usa siempre profile_dataset y analyze_process_metric. "
        "Guarda los reportes en 'reports/' y los scripts en 'scripts/'. "
        "Responde en español y de forma concisa."
    ),
    tools=agent.tools,
    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True)
)

while True:
    user_input = input("Tú: ").strip()
    if not user_input:
        continue
    if user_input.lower() in ("salir", "exit", "quit"):
        print("Hasta luego.")
        break

    history.append(
        types.Content(role="user", parts=[types.Part.from_text(text=user_input)])
    )

    import time
from google.genai.errors import ClientError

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
                print(f"  [Límite de cuota 429] Esperando {wait_seconds}s para reintentar ({attempt + 1}/{max_retries})...")
                time.sleep(wait_seconds)
            else:
                raise

# ... (el resto de tu código que va antes del while True) ...

while True:
    response = call_gemini_with_retry(client, MODEL, history, config)
    time.sleep(4)  # Mantiene el ritmo por debajo de 15 req/min

    if response.candidates and response.candidates[0].content:
        history.append(response.candidates[0].content)
while True:
        response = call_gemini_with_retry(client, MODEL, history, config)
time.sleep(4)  # Mantiene el ritmo por debajo de 15 req/min
        

        if response.candidates and response.candidates[0].content:
            history.append(response.candidates[0].content)

        if response.function_calls:
            tool_parts = []
            for call in response.function_calls:
                result = agent.execute_tool(call.name, dict(call.args or {}))
                tool_parts.append(
                    types.Part.from_function_response(name=call.name, response=result)
                )
            history.append(types.Content(role="user", parts=tool_parts))
        else:
            print(f"\nAsistente: {response.text}\n")
            break
