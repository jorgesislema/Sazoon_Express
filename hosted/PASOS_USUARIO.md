# Subir el agente hosted a Agentverse reutilizando sazon-probe — pasos (uno por línea)

Versión de UN SOLO archivo (`hosted_single/agent.py`, generado por `scripts/build_hosted.py`): no hacen falta carpetas ni otros archivos en el editor. Botones y paneles tomados de la documentación oficial de Agentverse (docs.agentverse.ai, «Hosted Agents» y «Hosted Code Editor», consultados el 2026-12-20); el botón **+ New Secret** en Agent Settings es el indicado por el usuario para esta subida.

1. **No apagues todavía el agente local de tu PC**: debe seguir encendido hasta que el hosted responda bien (el hosted tendrá otra dirección, no se pisan).
2. En Agentverse abre la pestaña **Agents** y abre tu agente existente **sazon-probe** (el de la sonda, desechable): solo se cambia su código.
3. Abre la pestaña **Build**.
4. En el archivo `agent.py`, borra todo el contenido y pega completo el contenido de `hosted_single/agent.py` (el `datos_ejemplo.json` de la sonda puede quedarse sin uso o borrarse si el editor lo permite).
5. Abre el panel **Agent Settings** y pulsa **+ New Secret** diez veces, una por variable: `NEBIUS_API_KEY`, `LLM_PROVIDER=nebius`, `NEBIUS_BASE_URL=https://api.tokenfactory.nebius.com/v1`, `NEBIUS_MODEL_ID=Qwen/Qwen3-30B-A3B-Instruct-2507`, `AGENT_SLA_SECONDS=15`, `MODEL_CALLS_PER_USER_HOUR=20`, `MODEL_CALLS_PER_DAY=300`, `MODEL_MAX_OUTPUT_TOKENS=150`, `MODEL_MAX_INPUT_CHARS=800` y `MODEL_KILL_SWITCH=false` (nombre y valor en los campos del secreto; sin `AGENT_SEED` ni `AGENT_MAILBOX`: el hosted ya tiene su semilla y su buzón).
6. Pulsa **Run**.
7. Abre el panel **Agent Logs**: debe salir `[hosted] datos listos: 46 productos` sin errores de importación ni de datos.
8. Envía desde ASI:One el mensaje `1 lb de arroz, comino y achiote` y comprueba que responde con el total $1.85 en menos de 20 s (el agente local sigue encendido, pero este mensaje va a la dirección NUEVA del hosted).
9. Solo cuando el hosted ya respondió bien, apaga el agente local de tu PC con **Ctrl + C** (desde ahí atiende solo el hosted, 24/7).
10. Completa el perfil público pegando el texto de `hosted/README_AGENTE.md` en la descripción/guía y las palabras clave allí listadas (sin decir que es una tienda real).
11. Copia la dirección **nueva** `agent1q...` que muestra el panel del agente y pégala en este chat (no pegues ninguna clave).
