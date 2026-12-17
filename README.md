# Agente Auditor de Datos y Diagnóstico de Procesos (Python sin Frameworks)

Agente de IA por terminal construido en **Python puro** (sin LangChain, CrewAI ni otros frameworks), utilizando la API de **Gemini (`google-genai`)** mediante *function calling* y **pandas** para auditar archivos `.csv` y `.xlsx`, detectar problemas de calidad de datos y generar reportes ejecutivos y scripts reproducibles de limpieza.

---

## Características principales

- **Arquitectura transparente (sin cajas negras):** Implementa desde cero el bucle de decisión (`while True`), el historial de conversación en memoria y la ejecución controlada de herramientas.
- **Separación entre razonamiento y cálculo:** El LLM **no recibe tablas crudas ni inventa cifras**; `pandas` calcula con exactitud los estadísticos y el agente interpreta los resúmenes y redacta el diagnóstico.
- **Sandbox de rutas integrado:** Restringe la lectura a `data/`, `reports/` y `scripts/`, y permite escritura únicamente en `reports/` y `scripts/`, bloqueando intentos de acceso fuera del proyecto (`../`).
- **Contexto temporal real:** Inyecta automáticamente la fecha actual del sistema en `system_instruction` para que los reportes mantengan trazabilidad.
- **Autocorrección ante errores:** Si se solicita una columna inexistente, la herramienta devuelve la lista de columnas válidas para que el agente corrija su consulta en la siguiente iteración.

---

## Arquitectura del flujo

```mermaid
flowchart TD
    A[Usuario escribe instrucción] --> B[Se agrega a history]
    B --> C[Llamada a Gemini API]
    C --> D{¿Solicita herramienta?}
    D -- Sí --> E[agent.py ejecuta función local / pandas]
    E --> F[Valida sandbox de rutas]
    F --> G[Devuelve resultado JSON a history]
    G --> C
    D -- No --> H[Respuesta final y cierre de turno]
```

---

## Estructura del proyecto

```text
data-process-audit-agent/
├── data/                   # Datasets de entrada (.csv / .xlsx)
├── reports/                # Reportes ejecutivos (.md) y CSVs limpios
├── scripts/                # Scripts reproducibles generados por el agente
├── agent.py                # Clase Agent, herramientas pandas y sandbox
├── main.py                 # Bucle interactivo de terminal
├── .env.example            # Plantilla de variables de entorno
├── .gitignore              # Exclusión de credenciales y entorno virtual
├── requirements.txt        # Dependencias del proyecto
└── README.md
```

---

## Herramientas disponibles (`agent.py`)

| Herramienta | Función |
| --- | --- |
| `list_files_in_dir` | Lista archivos en directorios permitidos (`data`, `reports`, `scripts`). |
| `read_file` | Lee archivos de texto dentro del sandbox. |
| `edit_file` | Crea o edita reportes y scripts dentro de `reports/` o `scripts/`. |
| `profile_dataset` | Audita un `.csv` o `.xlsx`: dimensiones, tipos, nulos (`%`), duplicados, media, mediana, desviación estándar, IQR y min/max. |
| `analyze_process_metric` | Analiza una columna: si es numérica calcula límites $3\sigma$ e IQR (atípicos); si es categórica devuelve una tabla tipo Pareto. |

---

## Instalación y uso

### 1. Clonar e instalar dependencias

```bash
git clone [https://github.com/TU_USUARIO/data-process-audit-agent.git](https://github.com/TU_USUARIO/data-process-audit-agent.git)
cd data-process-audit-agent

python -m venv venv
# Windows
venv\Scripts\activate
# Mac / Linux
source venv/bin/activate

pip install -r requirements.txt
```

### 2. Configurar variables de entorno

Copia `.env.example` como `.env` y agrega tu clave de [Google AI Studio](https://aistudio.google.com/apikey):

```env
GEMINI_API_KEY=tu_api_key_aqui
```

*(El modelo configurado por defecto en `main.py` es `gemini-3.5-flash-lite`.)*

### 3. Ejecutar el agente

Coloca tus archivos `.csv` o `.xlsx` dentro de `data/` y corre:

```bash
python main.py
```

Para salir de la sesión en cualquier momento, escribe `salir`.

---

## Ejemplo de caso real ejecutado

**Instrucción:**
> `Audita los archivos en data/, identifica problemas de calidad de datos y genera un reporte ejecutivo en reports/diagnostico_prueba.md`

**Datasets auditados:** `IPL_01.xlsx`, `lp_2026.xlsx` y `lp_cvm_1992_2026.xlsx`

**Hallazgos y entregables generados:**
- Identificación automática de metadatos/encabezados institucionales desplazados, columnas vacías (`Unnamed`) y filas duplicadas.
- Reporte técnico estructurado en `reports/diagnostico_prueba.md`.
- Script reproducible `scripts/limpieza_datos.py` que depura columnas vacías y duplicados, exportando:
  - `reports/IPL_01_limpio.csv` (`20×39` → `14` filas tras eliminar duplicados)
  - `reports/lp_2026_limpio.csv` (`15×3` → `13×2`)
  - `reports/lp_cvm_1992_2026_limpio.csv` (`21×3` → `19×2`)

---

## Próximas mejoras

- Detección automática de la fila real de encabezados (`skiprows`) en hojas Excel institucionales.
- Persistencia del historial de conversación entre sesiones (JSON/SQLite).
- Incorporación de pruebas unitarias para el sandbox y las funciones de `pandas`.
