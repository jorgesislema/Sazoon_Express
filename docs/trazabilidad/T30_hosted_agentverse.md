# T30 - Agente 24/7 como Hosted Agent en Agentverse (P17): Parte A (sonda)

- Fecha: 2026-12-20
- Quien lo hizo: IA Muse Ember 1.1 (constructora)
- Prompt usado: P17 completo del usuario (reemplaza a P15; orden obligatorio: terminar P16 antes de empezar — P16 quedó terminado en código en T29; su re-corrida real de la Parte F sigue pendiente de «approved» aparte y no bloquea esta sonda porque aquí no hay llamadas reales al modelo).
- **P15/T28 quedan descartados: Hugging Face pide plan de pago para un Space Docker con cómputo.** No se borra el `Dockerfile`, `start.sh` ni la guía; quedan como antecedente.

## Estado: Parte A recibida (logs del usuario) — Parte B y C hechas; Parte D pendiente del despliegue

Resultados de la sonda en Agentverse (Hosted, plan Premium gratis, pegados por el usuario): variable desde Agent Settings OK (`PROBE_VAR='hola'`), `requests` HTTP 200 OK, `urllib` HTTP 200 OK, los 9 imports estándar OK, escritura en disco OK, arranque 0,2 s y respuesta 65–112 ms. La lectura de `datos_ejemplo.json` **FALLA porque el archivo no se creó: no se probó** — camino elegido por el usuario: **datos como módulos Python** generados desde `data/raw/*.json`. Escritura en disco funciona pero su persistencia tras reinicio no se sabe: **contadores de límites en memoria** (con respaldo en archivo cuando hay disco). Con `urllib` alcanza: no hace falta cambiar la red a `requests`.

## Parte A — Sonda de capacidades (hecha en local; en Agentverse: NO VERIFICADO)

- `hosted_probe/agent.py`: sonda para pegar en un Hosted Agent de prueba. Imprime `[PROBE]` sin secretos: (a) lectura de `datos_ejemplo.json` subido junto al código (prueba varias rutas relativas y reporta el error tal cual), (b) salida a internet con `requests` y con `urllib.request` a https://example.com, (c) lectura de `PROBE_VAR` desde el entorno, (d) imports de la biblioteca estándar del proyecto (`decimal`, `difflib`, `unicodedata`, `dataclasses`, `json`, `re`, `hashlib`, `datetime`, `pathlib`), (e) segundos de arranque y milisegundos de respuesta a un mensaje, (f) escritura en disco a un archivo de prueba. Usa el `agent` ya cargado (`Agent()` como envoltorio, sin semilla ni mailbox propios, igual que el agente real en P17 Parte B) y responde acuse + mensaje por el Chat Protocol.
- `hosted_probe/datos_ejemplo.json`: `{"probe": "hola", "valor": 42}` para la prueba (a).
- `hosted_probe/LEEME_PASOS.md`: pasos del usuario, uno por línea, con los nombres exactos de la documentación oficial consultada hoy (docs.agentverse.ai v2): pestaña **Agents** → **+ Launch an Agent** → **Generate Agent**; pestaña **Build**; **+ New File**; paneles **Agent Settings**, **Agent Logs** y **Agent Storage**; botón **Run**. El botón exacto para agregar una variable en Agent Settings **no aparece en los textos consultados (NO ENCONTRADO)** y así quedó asentado en la guía, sin inventarlo.
- Verificación local de la sonda (con stubs mínimos de uAgents, cwd en `hosted_probe/`, `PROBE_VAR=hola`): **PASA** — imprime json OK (valor 42 por ruta relativa), entorno leído, los 9 imports OK, escritura OK, `requests` HTTP 200; `urllib` falló en esta máquina por certificados locales (SSL del Python de Windows), dato a confirmar en el Hosted real. El handler simulado acusa y responde con `respuesta_ms`.
- En Agentverse (pasos a–e): **NO VERIFICADO** hasta que el usuario cree el Hosted de prueba, pegue el código y la variable, pulse **Run** y pegue las líneas `[PROBE]` de **Agent Logs** más la respuesta a un mensaje por ASI:One.

## Riesgos (asentados desde P17)

- La dirección del agente hosted será **nueva** (semilla del hosted): si la vieja ya está pegada en el concurso, hay que reemplazarla (y el enlace `https://asi1.ai/ai/<handle>` nuevo) **antes del cierre del lunes 21 de diciembre, 02:59 hora de Quito**.
- En este plan **no hay pantalla pública con Streamlit**: el enlace público es el de ASI:One. **NO VERIFICADO** si el concurso lo acepta como «enlace público sin clave»: el usuario debe preguntarlo en el chat oficial del concurso.
- Cada mensaje público al agente gasta tokens de Nebius (céntimos); la defensa son los límites de P16 Parte D y el tope de gasto de la cuenta del usuario.
- Si la sonda muestra que algo imprescindible no se puede (p. ej. sin salida a Nebius), se para y se avisa con opciones; no se inventa un arreglo.

## Parte B — Paquete hosted generado (script, sin copiar a mano)

- `scripts/build_hosted.py` regenera `hosted/` desde el código vigente: copia tal cual `src/sazon/**/*.py` y `agent/manejador.py`; genera `sazon/datos_cargados.py` desde `data/raw/*.json` (verificado idéntico en el propio script y en pruebas); escribe el `agent.py` de entrada hosted: usa el `agent` ya cargado (sin semilla, sin `Agent(...)` propio, sin `AGENT_MAILBOX`, sin leer `.env`), incluye el Chat Protocol con `publish_manifest=True`, escribe los JSON en `data/raw/` al arrancar desde los módulos de datos, carga el catálogo con el `cargar_catalogo` tal cual, atiende por ASI:One con sesión por remitente persistida en **Agent Storage** (`ctx.storage`, con respaldo en memoria si storage no está) y delega en `procesar_mensaje(..., sesion=...)`. La telemetría sigue escribiendo archivo (la escritura funcionó en la sonda); ya tragaba sus propios errores solo en `medir_paso`, y el arranque hosted escribe datos en disco en cada arranque.
- Contadores de límites (P16): memoria primero indexada por ruta, con respaldo en `logs/modelo_contadores.json` si hay disco. Un reinicio del Hosted los pone en cero (y los globales se reinician por invocación): limitación aceptada y asentada.
- `hosted/README_AGENTE.md`: guía del agente ES/EN con las palabras clave pedidas (`grocery, spice shop, spices, ecuador, order assistant, shopping list, price total, bulk pricing, recipe, christmas recipes, bilingual, spanish`), la frase de ejemplo y el aviso de precios de demostración (no es tienda real).
- `hosted/PASOS_USUARIO.md`: pasos con botones exactos de la documentación oficial (**+ Launch an Agent → Generate Agent → Build → + New File** por cada archivo conservando la ruta `sazon/…`, **Agent Settings** para el secreto `NEBIUS_API_KEY` y las variables, **Run**, **Agent Logs**). El botón exacto para agregar variables en Agent Settings sigue **NO ENCONTRADO** en lo consultado: la guía indica usar el control que el panel muestre. Antes de pulsar Run: apagar el agente local con **Ctrl + C** (la dirección hosted será nueva; no se pisan, pero el local ya no hace falta).

## Parte C — Pruebas

- Suite completa: **247 passed, 1 skipped** (con la prueba del single).
- `tests/test_hosted.py` (3 nuevas): datos generados idénticos a `data/raw/*.json`; paquete sin claves (`sk-`), sin `AGENT_SEED` y sin rutas del PC; entorno limpio (copia del paquete en temporal, sin `.env`, sin `src/` ni `data/` del repo, con stubs del runtime hosted) resuelve `1 lb de arroz, comino y achiote` con total **$1.85** y modelo falso por plazo 0 del harness (sin red).

## Parte D — Comprobaciones en vivo

**NO VERIFICADO todavía** (dependen del despliegue del usuario): logs de arranque sin errores, ASI:One con el PC apagado < 20 s y total $1.85, lista del ejemplo por ASI:One, insignia real con 1 llamada aprobada, y repetición tras 1 hora. La pantalla, en este plan, no se despliega: el enlace público es el de ASI:One (NO VERIFICADO si el concurso lo acepta como «enlace público sin clave»).

## Parte E — Dirección nueva

Pendiente: la dirección vieja `agent1qtnszdqktkmvwsv4usmrlxd0dt4hecp0c7ay2aa5a88awj7tmhy065t2smk` aparece hoy en `docs/trazabilidad/T05_agente.md` (dirección y perfil) y en `docs/despliegue_hf.md` (descartado). Se reemplaza solo cuando el usuario pegue la dirección nueva del Hosted; hasta entonces queda esta lista de pendientes. En la página del concurso, el usuario pega la dirección nueva y el enlace `https://asi1.ai/ai/<handle>` nuevo **antes del lunes 21 de diciembre, 02:59, hora de Quito**.

## Actualización — versión de un solo archivo (pedida antes de la Parte D)

- `scripts/build_hosted.py` genera también `hosted_single/agent.py`: todos los módulos de `src/sazon/`, `agent/manejador.py` y los datos juntos, sin imports entre archivos ni carpetas (orden de dependencias datos→…→lógica→manejador, imports internos y `__future__` retirados por AST en el generador). Nada a mano.
- **Tamaño: 306,6 KB — pasa de 300 KB.** Se avisa y se conserva también la versión de 16 archivos (`hosted/`), que el mismo script genera siempre junto a la single.
- La misma prueba de entorno limpio pasa con el single: copia de **solo** `agent.py` en un temporal sin `.env`, sin `src/` ni `data/`, resuelve `1 lb de arroz, comino y achiote` con **$1.85** y modelo falso (`test_hosted_single_limpio_resuelve_el_ejemplo`). Suite: **247 passed, 1 skipped**.
- `hosted/PASOS_USUARIO.md` (regenerado) ahora reutiliza el agente existente **sazon-probe**: solo se reemplaza su código por el single, todas las variables van como Secrets con **+ New Secret**, y el agente local **no se apaga hasta que el hosted responda bien** en ASI:One (direcciones distintas, no se pisan).

## Siguiente paso

El usuario sigue `hosted/PASOS_USUARIO.md` (reusar sazon-probe con el single, secretos con **+ New Secret**, **Run**, revisar **Agent Logs**, probar desde ASI:One **sin apagar aún el local**), y pega la dirección nueva `agent1q...` más la respuesta a `1 lb de arroz, comino y achiote`. Recién entonces se marcan las comprobaciones de la Parte D y se reemplaza la dirección vieja (Parte E).
