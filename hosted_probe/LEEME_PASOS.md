# Sonda P17 Parte A — pasos para el usuario (uno por línea)

Esto crea un Hosted Agent de **prueba desechable** (tendrá otra dirección; no reemplaza al agente real ni lo toca). Sirve para saber qué puede y qué no el editor hosted antes de portar el agente de verdad. Nombres de botones tomados de la documentación oficial de Agentverse (docs.agentverse.ai, «Hosted Agents» y «Hosted Code Editor»); lo que la documentación no nombra se marca **NO ENCONTRADO**.

1. Entra a agentverse.ai con tu cuenta y abre la pestaña **Agents**.
2. Pulsa **+ Launch an Agent**.
3. Elige **Generate Agent** y escribe una descripción simple de prueba (p. ej. «diagnostic probe agent that prints capability logs»); si ofrece descripciones predefinidas, elige la más simple.
4. Espera a que se cree y abre el agente de prueba desde la pestaña **Agents**.
5. Abre la pestaña **Build**.
6. En el archivo `agent.py` que trae por defecto, borra todo el contenido y pega completo el contenido de `hosted_probe/agent.py` de este repo.
7. Pulsa **+ New File**, nómbralo `datos_ejemplo.json` y pega el contenido de `hosted_probe/datos_ejemplo.json`.
8. Abre el panel **Agent Settings** y agrega la variable `PROBE_VAR` con valor `hola` (el botón exacto para agregar variables en ese panel: **NO ENCONTRADO** en la documentación consultada; usa el control que el panel muestre para variables/entorno, sin pegar ninguna clave real aquí).
9. Pulsa **Run**.
10. Abre el panel **Agent Logs** y copia todas las líneas que empiecen con `[PROBE]`.
11. Envía un mensaje de chat al agente de prueba desde ASI:One (o el chat del Inspector): escribe `hola`.
12. Copia la respuesta del agente (también trae las líneas `[PROBE]` con `respuesta_ms`).
13. Pega en este chat las líneas `[PROBE]` de los Logs y la respuesta del mensaje, tal cual salieron.

Con esos logs se elige el camino de la Parte B (archivos `.json` tal cual o datos como módulos Python; `urllib` o `requests`). No se porta nada antes de verlos.
