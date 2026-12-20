# T05 - Agente para Fetch.ai / ASI:One (P05)

- Fecha y hora inicio / fin: 2026-12-18
- Quien lo hizo (persona o IA y modelo): IA Muse Ember 1.1
- Prompt usado: P05 de `PROMPTS.md`, tras leer el starter `fetch-agent` de shipmas-starter y la guía oficial "Enable the Chat Protocol" de Agentverse

## 1. Objetivo
El mismo núcleo de la tienda, atendido por un agente que ASI:One encuentra y contrata, con acuse inmediato y respuesta en menos de 15 segundos.

## 2. Que se hizo
- `agent/manejador.py`: puerta fina sin lógica de negocio. `procesar_mensaje(texto, catalogo)` llama a `atender_mensaje` (P03), `armar_carrito` (P01/P03) y `confirmar_compra` + `redactar_plantilla` (P02/P03); devuelve respuesta, modo, métricas, ítems, total, receta y tiempo medido.
- `agent/agent.py`: único archivo con uAgents. Acuse al instante (`ChatAcknowledgement`), ignora marcos de sesión, procesa con plazo duro (`AGENT_SLA_SECONDS`, 15 s) vía `asyncio.wait_for` + `asyncio.to_thread`, y responde con `ChatMessage`. La semilla se valida antes de importar uAgents. Modo `--local-test` sin levantar el agente.
- `agent/__init__.py` y `agent/README.md`: presentación, variables, prueba local y pasos exactos de registro.
- `src/sazon/interprete.py`: el respaldo sin IA ahora también entiende palabras frecuentes de pedidos en inglés (`TRADUCCIONES_INGLES`: rice, cumin, chicken...) y números en inglés (one..ten), para pedidos en ese idioma.
- `requirements.txt`: suma `uagents>=0.22.0` y `uagents-core>=0.3.0` (las mismas versiones mínimas del starter).
- `tests/test_agente.py`: 12 pruebas locales sin red.
- Este archivo y la fila T05 en `docs/trazabilidad/README.md`.

## 3. Decisiones, diferencias con las fuentes y suposiciones
1. **Dirección del agente: en blanco.** `agent1q...` queda pendiente hasta que la persona usuaria apruebe el registro con la semilla real de la tienda. En esta tarea no se registró ni se publicó nada, y la semilla real no se leyó. La construcción del agente se verificó sin red con una semilla efímera de prueba (no guardada en ningún archivo); su dirección derivada no es la de la tienda y no se anota aquí como tal.
2. **Lo que difiere del starter `fetch-agent`** (leído completo antes de escribir):
   - El starter es un monolito con memoria de conversación por remitente (4 turnos, 256 remitentes, TTL) y telemetría de Merry Shipmas; aquí el manejador no tiene estado entre mensajes (cada mensaje es un pedido nuevo) y la telemetría queda para P06 como estaba planeado. Consecuencia honesta: un "agrega comino" de seguimiento sin contexto no acumula sobre el pedido anterior.
   - El starter usa el SDK de OpenAI con Nebius u OpenAI y `python-dotenv`; aquí manda la configuración genérica `LLM_*` de P03 (SenseNova) con el cliente propio de biblioteca estándar, sin dependencias nuevas en el núcleo. `uagents` solo lo importa `agent.py` al crear el agente real.
   - El starter responde una tarjeta estructurada con modelo y latencia en el texto; aquí la respuesta es el texto de compra de la plantilla verificada (el modelo nunca suma) y las métricas viajan aparte en el resultado del manejador, no impresas en el chat.
   - El starter trae `register_stub.py` para derivar la dirección; en este proyecto ese paso está descrito en `agent/README.md` y no se ejecutó el registro (regla de P05).
   - Se adoptan del starter: acuse inmediato, guardián de semilla de ejemplo con la orden para generarla, extracción de texto ignorando marcos de sesión, plazo de 15 s con `asyncio.wait_for` y el modo `--local-test`.
3. **Lo que difiere de la guía oficial de Agentverse:** el ejemplo de la guía es un Hosted Agent con la clave ASI:One inyectada por la plataforma; este es un agente externo con uAgents, así que la configuración del modelo es la propia (`LLM_*` en `.env`), tal como la propia guía indica para agentes externos. El resto coincide: protocolo `chat_protocol_spec` desde `uagents_core.contrib.protocols.chat`, acuse con `acknowledged_msg_id` y `publish_manifest=True`.
4. **Doble guardián de plazo.** El manejador reparte el plazo al interpretar (P03: timeout del modelo acotado por lo que queda) y `agent.py` envuelve el procesamiento en `asyncio.wait_for`. Limitación conocida: un hilo ya corriendo no se puede cancelar; en la práctica el reparto interno hace que termine a tiempo y el respaldo responde.
5. **Idioma automático.** Sin idioma indicado, dos o más palabras típicas de pedido en inglés disparan respuesta en inglés (`detectar_idioma`); el resto va en español. Es una heurística documentada, no una traducción: el catálogo sigue en español y el respaldo traduce solo las palabras frecuentes listadas.
6. **La respuesta usa la plantilla verificada, no redacta con el modelo.** Así el mensaje sale en una sola pasada (interpretar ya puede ser la parte lenta) y ningún número depende de la redacción. El mensaje incluye resumen, receta con pasos, "De tu cocina" sin precio, venta sugerida y cruzada, igual que la pantalla.
7. **Semilla solo en `.env` y sin cambios.** `agent.py` la lee del entorno o del `.env` de la raíz sin imprimirla; si falta o es de ejemplo, se niega a crear el agente con el error claro y la orden `secrets.token_hex(24)`. El buzón se controla con `AGENT_MAILBOX` (apagado solo con el valor `false`).

## 4. Pruebas
| Prueba | Comando | Resultado |
|---|---|---|
| Suite completa | `python -m pytest -q` | PASA (97, 1 saltada) |
| Casos del manejador: pedido normal, desconocido, vacío, modelo caído, modelo válido, plazo agotado, inglés, sobre stock | `python -m pytest tests/test_agente.py -q` | PASA (12): cada resultado trae `tiempo_ms` real y menor que 15 000 |
| CLI local sin levantar uAgents | `python agent/agent.py --local-test "1 lb de arroz, comino y achiote"` con el modelo apuntado a `127.0.0.1:9` (cerrado) | PASA: respondió el resumen `$1.85` y la receta por el respaldo, sin contactar ningún proveedor |
| Construcción del agente real sin red | `crear_uagent(catalogo)` con semilla efímera de prueba (no guardada) y `AGENT_MAILBOX=false` | PASA: se construyó el `Agent` con el protocolo incluido; no se llamó a `run()` |

Salida real de la suite:

```
.................................................s...................... [ 73%]
..........................                                               [100%]
97 passed, 1 skipped in 1.55s
```

Salida recortada del CLI local (primeras líneas):

```
Resumen:
- 1 x Arroz blanco (grano largo) (Libra (454 g)): $0.60
- 1 x Comino molido (Funda 50 g): $0.60
- 1 x Achiote en pepa (entero) (Funda 75 g): $0.65
Total: $1.85
```

## 5. Que NO se hizo o quedo pendiente
- **NO registrado ni publicado.** Dirección: `agent1q...` (en blanco). Pasos exactos en `agent/README.md`, sección "Registro en Agentverse": generar la semilla solo en `.env`, instalar dependencias, derivar la dirección, arrancar `python3 agent/agent.py`, Connect -> Mailbox con Chat Protocol habilitado, completar el perfil público y probar la frase de ejemplo.
- **Frase de ejemplo para probar** (cuando esté registrado): "1 lb de arroz, comino y achiote" — debe responder el resumen con `Total: $1.85` y la receta de regalo en menos de 15 s.
- Sin memoria entre mensajes (ver decisión 2) y sin telemetría de Merry Shipmas (eso es P06).
- La corrida con el modelo real sigue sin hacerse en todo el proyecto (sin cambios desde T03).

## 6. Como seguir (para la siguiente persona)
1. Lee este archivo y los anteriores.
2. Corre: `python -m pytest -q` y `python agent/agent.py --local-test "1 lb de arroz, comino y achiote"`.
3. Siguiente tarea: P06 (telemetría local y evaluación de los 50 casos). El registro del agente espera aprobación de la persona usuaria con los pasos de `agent/README.md`.

## 7. Riesgos
- Gasto: ninguno (sin registro, sin despliegue y sin llamadas a proveedores en las pruebas).
- Claves y semilla: ningún valor se leyó para esta tarea ni se escribió en archivos; la semilla efímera de la verificación de construcción no se guardó.
- Identidad: si algún día se cambia `AGENT_SEED`, la dirección `agent1q...` cambia y se pierde el perfil; por eso queda anotado como inmutable.
- Plazo del concurso: cierra el sábado 2026-12-19 23:59 hora del Pacífico.

## Adenda: registro real (2026-12-19, hecho por el usuario con guía del asistente)

- Dirección: `agent1qtnszdqktkmvwsv4usmrlxd0dt4hecp0c7ay2aa5a88awj7tmhy065t2smk`
- Perfil: https://agentverse.ai/agents/details/agent1qtnszdqktkmvwsv4usmrlxd0dt4hecp0c7ay2aa5a88awj7tmhy065t2smk/profile
- Primer arranque: `Agent mailbox not found`. El usuario creó el buzón con el Inspector (Connect -> Mailbox). Después el bot respondió en ASI:One.
- Telemetría real (`logs/telemetria.jsonl`, 2026-12-20 03:40 UTC): `procesar_mensaje` 1837.9 ms total, modo `modelo`, modelo 990.1 ms, 216 tokens de entrada y 18 de salida; otro mensaje por plantilla en 1.7 ms. Ambos por debajo de 15 s.
- El aviso de fondos del contrato Almanac se ignora: el registro gratis por la API salió bien. No se enviaron fondos.
- Riesgo: el agente corre en el computador del usuario. Si se apaga, ASI:One responde "no accesible". El juicio es del 21 al 23 de diciembre.
- Pendiente: enlace directo `https://asi1.ai/ai/<handle>` y Guía del agente (Readme) en el perfil.
