# Agente Sazón Express para ASI:One (P05)

El mismo núcleo de la tienda (interpretar el pedido, calcular el
total y dar la receta de regalo) atendido por un agente de Fetch.ai
que la gente encuentra y contrata en ASI:One.

- Al llegar un mensaje por el Chat Protocol, el agente responde al
  instante con el acuse (`ChatAcknowledgement`) y después procesa el
  pedido en un solo mensaje, bajo un plazo duro de 15 segundos
  (`AGENT_SLA_SECONDS` en `.env`) con respaldo sin IA si el modelo
  tarda o falla.
- `manejador.py` no contiene lógica de negocio: llama al núcleo
  (`src/sazon`) y se prueba localmente sin red ni uAgents.
- `agent.py` es el único archivo que conoce uAgents y el protocolo
  de chat (`uagents_core.contrib.protocols.chat`).

## Dirección del agente

**En blanco hasta registrar**: `agent1q...` se obtiene recién al
registrar con la semilla real de la tienda (abajo). No se registra
ni se publica nada sin aprobación de la persona usuaria.

## Variables en `.env` (solo nombres)

- `AGENT_SEED`: frase privada y estable. **Nunca se cambia**: si
  cambia, cambia la dirección `agent1q...` y se pierde la identidad.
  Nunca se sube a git ni se comparte.
- `AGENT_MAILBOX=true`: para recibir mensajes por el buzón de
  Agentverse sin abrir puertos.
- `AGENT_SLA_SECONDS=15`: plazo duro de respuesta por mensaje.
- Las del modelo (`LLM_*`) las lee el núcleo igual que en la pantalla.

## Probar en local, sin registrar nada

```bash
pip install -r requirements.txt
python agent/agent.py --local-test "1 lb de arroz, comino y achiote"
```

Esto procesa un mensaje con el manejador local y termina, sin
levantar uAgents ni salir a la red del agente. (Si el modelo está
configurado en `.env`, interpretará con él; si falla o tarda, sale
el respaldo sin IA.) Frase de ejemplo para probar en ASI:One ya
registrado: *"1 lb de arroz, comino y achiote"* — debe responder el
resumen con el total `$1.85` y la receta de regalo en menos de 15 s.

## Registro en Agentverse (pasos exactos, con aprobación)

1. Generar la semilla única y guardarla solo en `.env`:
   `python3 -c "import secrets; print(secrets.token_hex(24))"`.
   No volver a generarla nunca.
2. Instalar dependencias: `pip install -r requirements.txt`
   (trae `uagents` y `uagents-core`).
3. Derivar e imprimir la dirección sin registrar todavía:
   `python3 -c "import sys; sys.path.insert(0, 'agent'); sys.path.insert(0, 'src'); from agent import crear_uagent; print(crear_uagent().address)"`
   (con `AGENT_MAILBOX=false` en ese proceso si solo se quiere
   derivar la dirección sin tocar el buzón).
4. Arrancar el agente: `python3 agent/agent.py`. En la terminal
   imprime el nombre, la dirección `agent1q...` y la URL del perfil
   `https://agentverse.ai/agents/details/<dirección>/profile`.
5. En Agentverse (Agent Inspector de la URL impresa), pulsar
   **Connect -> Mailbox** con el **Chat Protocol habilitado**
   (https://docs.agentverse.ai/documentation/getting-started/enable-chat-protocol).
6. Completar el perfil público del agente (README, descripción y
   palabras clave: tienda ecuatoriana, especias, pedidos, recetas)
   para que ASI:One lo descubra e indexe.
7. Probar una consulta real en el Inspector o en ASI:One con la
   frase de ejemplo de arriba y confirmar respuesta en menos de 15 s.
8. Anotar la dirección `agent1q...` y la URL pública en
   `docs/trazabilidad/T05_agente.md`. Recién entonces el agente
   queda publicado; si el proceso local se apaga, deja de responder:
   para juzgamiento continuo se despliega en un hosting (ver P07).

Errores frecuentes: semilla ausente o de ejemplo (el agente se
niega a arrancar con el mensaje claro y la orden para generarla);
sin chat protocol habilitado no llegan los mensajes de ASI:One;
sin `pip install` previo, el error nombra el paquete que falta al
crear el agente real (el modo `--local-test` no lo necesita).
