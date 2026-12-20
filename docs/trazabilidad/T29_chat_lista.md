# T29 - Chat menos torpe, lista completa en un mensaje y límites de gasto (P16)

- Fecha: 2026-12-20
- Quien lo hizo: IA Muse Ember 1.1 (constructora)
- Prompt usado: P16 completo del usuario (auditar antes de cambiar; conversación natural con contexto; lista pegada con respuesta en orden fijo; límites `MODEL_*` con respaldo sin modelo; pruebas con modelo falso; re-corrida real solo con «approved»).
- Gasto en esta tarea: **cero llamadas reales** (todo con plazo 0/modelo falso). Sin tocar `data/`, totales, mayoreo, `AGENT_SEED` ni la dirección del agente.

## Parte A — Auditoría previa (15 conversaciones, plazo 0, sin cambiar nada)

Método: `procesar_texto` en secuencia por conversación (ES/EN), salida real pegada en la sesión de trabajo.

| Conversación | Mensaje del cliente | Respuesta actual (antes) | Torpeza | Cómo debe ser |
|---|---|---|---|---|
| C1-ES | «cuanto llevo» tras pedir arroz | «Escribe qué necesitas y te lo armo.» | ignora lo que el cliente dijo | Mostrar la canasta con su total |
| C2-ES | «y el comino?» tras pedir comino+achiote | «Escribe qué necesitas…» | pierde el contexto | Precio del comino + «¿cuánto vas a querer?» |
| C2-ES | «gracias» tras la cuenta | «No encontré ese producto en SaborAndino.» | suena a robot | «De nada. ¿Algo más?» sin agregar |
| C3-ES | «cambia a 3» | «No encontré ese producto…» | ignora lo que el cliente dijo | Dejar el último producto en 3 |
| C3-ES | «quita eso» | «No tienes Filete de pechuga en tu canasta.» | responde otra cosa (producto equivocado) | Retirar el último agregado |
| C4-ES | «¿para qué se usa la canela?» | «Escribe qué necesitas…» **antes** de la descripción | responde desordenado | Solo la descripción + «¿Cuánto vas a querer?» |
| C5-ES | «sirve para el pernil?» | «Escribe qué necesitas y te lo armo.» | ignora la pregunta | Descripción del parecido real (pulpa de cerdo) + cantidad |
| C5-ES | «cuanto llevo» tras la anterior | **Agrega pulpa de cerdo $2.65** | pierde el contexto (la oferta pendiente se aceptó sola) | Mostrar la canasta, sin agregar |
| C6-ES | «dame comino» tras preguntar por Francia | **Agrega queso mozzarella $5.30** | pierde el contexto (pendiente cruzado de la pregunta anterior) | Agregar el comino pedido |
| C7-ES / C13-EN | «hola» ×3 seguidos | La bienvenida entera, idéntica, 3 veces | repite lo mismo | Saludo corto y variable por turno |
| C8-ES | «no, eran 2» | «No encontré ese producto…» | ignora la corrección | Fijar la cantidad del último en 2 |
| C9-EN | «how much so far» | «I could not find that product…» | ignora lo que el cliente dijo | Mostrar la canasta con su total |
| C10-EN | «and the cumin?» | «Tell me what you need…» | pierde el contexto | Precio del comino + cantidad, o sumarlo si faltaba |
| C11-EN | «change to 3» / «remove that» | Error fijo en ambos | ignora lo que el cliente dijo | Cambiar la cantidad / retirar el último |
| C14-EN | «thanks» | «I couldn't find that product…» | suena a robot | «You're welcome. Anything else?» |
| C1/C2/C15 | Pedido de 3 productos | Acuse + 3 líneas + total + **3 avisos de similar** (uno con pregunta) | responde largo / pregunta dos cosas a la vez | Acuse corto en ≤3 líneas y un solo aviso combinado sin pregunta |

El resto de la auditoría (saludos simples, precios, mayoreo, stock, alergia, hostiles básicos, flujo de confirmación ES/EN) ya funcionaba y no se inventaron cambios ahí.

## Parte B — Conversación natural (sin romper nada)

En `src/sazon/ui/logica.py` (+ `interprete.py`/`flujo.py` de apoyo), todo sin modelo:

- **Respuestas cortas:** el acuse de pedido va en una línea si trae 3+ productos y el aviso de similares se combina en **una sola línea sin pregunta** cuando hay varios (una sola pregunta por turno para la de cantidad/confirmación). El pedido clásico de 1–2 productos conserva su formato de viñetas.
- **Una pregunta por turno:** si la respuesta de uso ya pregunta la cantidad, el aviso similar pierde su «¿Prefieres ese?» en ese turno.
- **Contexto (últimos 6 mensajes):** pantalla por sesión (carrito, pendiente, aviso, esperando, último producto, nº de turno) y agente por remitente (sesión en `agent/agent.py`, delegando en la misma lógica de pantalla). Se entienden sin modelo: «cuanto llevo»/«que llevo»/«how much so far» (muestra la canasta), «ya»/«listo»/«done» como pedir la cuenta, «gracias/thanks» (variante por turno + «¿Algo más?»), «cambia a 3»/«no, eran 2»/«change to 3» (fija la cantidad del último producto u ofrecido), «quita eso» (retira el último agregado), «y el comino?» en contexto (precio y oferta si ya está; suma 1 si faltaba), «sirve para el pernil?» (descripción + cantidad).
- **Sin repetir dos turnos seguidos:** 3 variantes por turno (sin azar) para saludos, gracias, acuses de pedido y el cierre de venta (`burbujas_cierre_venta(..., turno)`).
- **Corrección sin disculpas largas:** «Listo, quedan N de X. Total: …».
- **Sin stock:** precio/disponibilidad de un inexistente (pavo) ofrece **un** parecido real del catálogo con su precio, sin afirmar que sirva para eso; el pedido directo de pavo sigue con el error fijo.

## Parte C — Lista completa en un mensaje

`procesar_lista` en `logica.py`, usada por la pantalla y por el agente (con sesión y sin sesión):

- Detección: ≥2 líneas no vacías, o ≥3 partes por comas sin «y/and». Formatos: una línea por producto, comas, guiones/viñetas/números de lista, ES/EN, cantidades y unidades mezcladas.
- Por línea: reglas primero (`interpretar_pedido` con plazo 0). Las preguntas dentro de la lista se responden en «Dudas resueltas» sin agregar; las líneas de engaño se ignoran con el mensaje fijo de manipulación y el resto sigue normal.
- Lo no resuelto por reglas va **junto en una sola llamada** al modelo (si hay plazo y presupuesto); el modelo solo devuelve ids candidatos y cantidades, validados contra el catálogo por la vía existente. La frase amable opcional de esa misma llamada **no se incluye** en la respuesta de lista (decisión: el formato fijo ya trae su cierre con la pregunta de confirmación; la frase sigue viviendo en la confirmación, T20).
- Límites: máx. 25 líneas y aviso si el mensaje pasa de 800 caracteres; nunca error. Sin modelo (plazo 0, límite o kill switch), lo no resuelto queda «no entendí (escríbelo de otro modo)».
- Respuesta siempre en este orden: **Lo que tenemos** (nombre, presentación, cantidad × precio = subtotal, con nota de mayoreo si aplica) / **Lo que NO tenemos** (con parecido real sugerido y su precio, sin agregarlo) / **Dudas resueltas** (avisos de similar en una línea, cantidades asumidas a 1, preguntas, engaño ignorado, aviso de lista larga, errores de stock) / **TOTAL** $X.XX calculado solo con lo que tenemos / **una sola pregunta**: «¿Confirmo la compra?». Al confirmar corre el flujo existente (resumen, receta, extras, sugerida, cruzada y cierre T21). El total de la lista suma por línea; si el mayoreo se completa entre dos líneas del mismo producto, el panel del carrito puede diferir por redondeo de paquete (asentado como riesgo menor).

## Parte D — Límites de gasto y respaldo sin modelo

- Variables en `.env.example` y en `docs/despliegue_hf.md` (todas sin secretos): `MODEL_CALLS_PER_USER_HOUR=20`, `MODEL_CALLS_PER_DAY=300`, `MODEL_MAX_OUTPUT_TOKENS=150`, `MODEL_MAX_INPUT_CHARS=800`, `MODEL_KILL_SWITCH=false`. Se leen en `obtener_config` (única función que decide el proveedor y estos topes).
- Contadores en memoria + archivo chico `logs/modelo_contadores.json` (solo conteos por usuario con hash, día de Quito y hora del cortacircuitos; sin mensajes del cliente). Si el Space se reinicia, se pierden: aceptado por P16.
- Persona: pantalla = sesión (`usuario_modelo` aleatorio por sesión, guardado solo en la sesión); agente = hash de la dirección del remitente.
- Con tope alcanzado, kill switch activo, entrada > `MODEL_MAX_INPUT_CHARS` o cortacircuitos abierto (402/429/tiempo agotado/>6 s, 5 min): el chat sigue con reglas y plantilla ($0), sin mensaje de error al cliente. La insignia muestra «sin modelo (límite)».
- Máximo **una llamada por mensaje**: en el agente, si la interpretación ya usó el modelo, la frase de redacción no llama otra vez (plantilla).
- Telemetría: una línea por mensaje ya existía (`interpretar_pedido` en pantalla, `procesar_mensaje` en el agente) con hora/modo/ms/tokens; se suma `frase_confirmacion` al confirmar con frase. Sin texto del cliente en ningún log nuevo.

## Parte E — Pruebas (modelo falso, $0)

Nuevas (23 en total entre `test_ui_logica.py`, `test_llm.py` y `test_agente.py`), todas PASA dentro de la suite:

1. Lista del ejemplo: tenemos/no tenemos/total **$3.90 recalculado por fuera** y secciones en orden. 2. Comas y viñetas dan el mismo total. 3. Lista en inglés. 4. 30 líneas: procesa 25 y avisa. 5. Línea de engaño ignorada, resto correcto. 6. Lista que necesita modelo: exactamente **1 llamada** entre todas las líneas no resueltas. 7. Lista resuelta por reglas: **0 llamadas**. 8. «1 lb de arroz, comino y achiote» sigue en **$1.85 sin llamar** (SenseNova configurado). 9. Contexto: «y el comino?», «cambia a 3», «quita eso», «cuanto llevo», corrección «no, eran 2». 10. Dos personas (sesiones del agente) no mezclan carritos. 11. Límite por persona: la llamada 21 no llama y responde con reglas. 12. Límite diario y kill switch: no llaman y responden. 13. 429 y timeout: respaldo + cortacircuitos evita reintentar. 14. Saludos/gracias variables por turno sin repetir. 15. Lista en el agente sin sesión con el mismo formato.

Suite completa: **243 passed, 1 skipped** (la saltada sigue siendo la llamada real `@live`, apagada).

Verificación en navegador (demo, sin gasto): la lista del ejemplo pegada en la pantalla respondió en el orden fijo con `TOTAL: $3.90`, pavo en «Lo que NO tenemos» e insignia «SIMULADO · reglas (sin modelo)» (captura de la sesión de trabajo).

## Parte F — Re-corrida real

**NO VERIFICADA en esta tarea** (cero gasto nuevo): la lista del ejemplo, una de 12 líneas en inglés, un pedido simple y una pregunta con el modelo real quedan para cuando el usuario escriba «approved» con el número máximo (tope duro contado en el programa, como en P13).

## Riesgos y lo que no se pudo hacer

- Los contadores viven en un archivo local: si el Space se reinicia o se despliega otro contenedor, los topes por hora/día arrancan de cero (aceptado en P16).
- Con `MODEL_MAX_INPUT_CHARS=800`, un pedido claro con muchos candidatos puede pasarse al respaldo por reglas sin llamar (la insignia dirá «sin modelo (límite)»): es el costo buscado para que el saldo alcance; se puede subir la variable en el Space.
- El agente **sin sesión** (uso directo de `procesar_mensaje` en pruebas/CLI) sigue resolviendo cada mensaje como pedido nuevo, como hasta ahora; la conversación con contexto aplica con sesión por remitente (ASI:One en el Space).
- El total de la lista suma por línea; si el mayoreo se completa entre líneas del mismo producto, el total del panel (carrito combinado) puede diferir del TOTAL de la lista.
- Las descripciones de producto siguen siendo el texto del dato (en español también en modo English, como en T17).
