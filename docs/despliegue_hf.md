# Despliegue 24/7 en Hugging Face Space (Docker, gratis)

> **Descartado (P17, 2026-12-20):** según la documentación de Hugging Face, un Space Docker con cómputo exige plan de pago. No usar esta guía; el plan vigente es el Hosted Agent en Agentverse (`docs/trazabilidad/T30_hosted_agentverse.md`).

El Space corre dos procesos con el `Dockerfile` y `start.sh` del repo: el agente de Fetch.ai/ASI:One (con la **misma semilla**, para que la dirección `agent1qtnszdqktkmvwsv4usmrlxd0dt4hecp0c7ay2aa5a88awj7tmhy065t2smk` no cambie) y la pantalla Streamlit en el puerto 7860, que además da el enlace público del concurso. Hardware: solo `cpu-basic` (gratis); nunca GPU ni hardware de pago. Las claves nunca van en archivos del repo: solo como Secrets/Variables del Space (abajo).

## Pasos (en orden, uno por línea)

1. Apaga el agente en tu PC con **Ctrl + C** en su terminal (una sola copia debe correr: dos copias con la misma semilla se roban los mensajes del buzón).
2. Entra a huggingface.co con tu cuenta y pulsa **New Space** (arriba a la derecha, el botón **+** junto a tu avatar si no ves la etiqueta).
3. Escribe el nombre `sazon-express`, elige la licencia que prefieras, deja la visibilidad en **Public** y pulsa **Create Space**.
4. En el SDK elige **Docker** (si el asistente pregunta el tipo de Space, elige Docker y plantilla vacía/blank).
5. En hardware elige **`cpu-basic`** (gratis) y confirma con el botón de crear/continuar del formulario.
6. Sube los archivos del repo al Space: `Dockerfile`, `start.sh`, `README.md`, `requirements.txt`, `app.py`, `src/`, `agent/`, `assets/` y los `.json` de `data/raw/` (o clona el repo del Space con git, copia esos archivos y haz push a `https://huggingface.co/spaces/<tu-usuario>/sazon-express`).
7. Abre la pestaña **Settings** del Space y, en la sección **Secrets**, pulsa **New secret** dos veces: primero `AGENT_SEED` con el mismo valor que ya tienes en tu `.env` (nunca lo cambies) y después `NEBIUS_API_KEY` con tu clave de Nebius.
8. En la misma pestaña **Settings**, sección **Variables**, pulsa **New variable** diez veces: `LLM_PROVIDER=nebius`, `NEBIUS_BASE_URL=https://api.tokenfactory.nebius.com/v1`, `NEBIUS_MODEL_ID=Qwen/Qwen3-30B-A3B-Instruct-2507`, `AGENT_MAILBOX=true`, `AGENT_SLA_SECONDS=15`, `MODEL_CALLS_PER_USER_HOUR=20`, `MODEL_CALLS_PER_DAY=300`, `MODEL_MAX_OUTPUT_TOKENS=150`, `MODEL_MAX_INPUT_CHARS=800` y `MODEL_KILL_SWITCH=false` (límites de gasto P16: al pasarlos el chat sigue con reglas y plantilla, gasto $0).
9. Espera a que el build termine y abre la pestaña **Logs**: deben salir la dirección `agent1qtnszdqktkmvwsv4usmrlxd0dt4hecp0c7ay2aa5a88awj7tmhy065t2smk`, el perfil en Agentverse y **Starting mailbox client**; no debe salir **Agent mailbox not found**.
10. Si en los Logs sale **Agent mailbox not found**, abre el **Perfil** de Agentverse que imprimen los logs y repite **Connect -> Mailbox** con el Chat Protocol habilitado (el Inspector en `127.0.0.1` es de tu PC y no sirve dentro del Space; sigue la guía oficial enlazada en `agent/README.md`, sin inventar rutas) y vuelve a mirar los Logs.
11. Abre la URL pública del Space (`https://huggingface.co/spaces/<tu-usuario>/sazon-express`) en el celular y en una ventana de incógnito: debe cargar sin login; pulsa **A VENDER** y confirma que la insignia bajo la caja de escritura muestra el modelo y los ms al hacer un pedido.
12. Con tu PC apagado o el agente local detenido, entra a ASI:One y envía `1 lb de arroz, comino y achiote`: debe llegar la respuesta con total $1.85 y receta en menos de 20 s.
13. Crea en cron-job.org (gratis) un cronjob que visite la URL pública del Space **cada 60 minutos del 20 al 24 de diciembre** (los Spaces gratis se duermen tras ~48 h sin visitas); anota que una visita automática **no cuenta como usuario real**.
14. Pega la URL pública del Space en el `README.md` del repo y en `docs/registro_versiones.md`, y confirma que el repo de GitHub es **público** (Settings del repo).

## Riesgos (leer antes de encender)

- Cada mensaje público gasta tokens de Nebius (céntimos por pedido); el tope de gasto lo tienes tú en tu cuenta de Nebius.
- La URL pública del Space queda abierta a cualquiera que la abra o la comparta.
- Si Hugging Face cambia sus reglas de sueño, el Space puede dormirse igual aunque exista el cronjob.
- Los Secrets solo existen dentro del Space: si borras el Space o cambias un valor, la pantalla y el agente pierden el modelo o la semilla (con la semilla equivocada la dirección del agente cambia y el buzón anterior deja de servir).
