# T20 - Como un vendedor: descripción → «¿cuánto vas a querer?» → suma, y retiro a pedido

- Fecha y hora inicio / fin: 2026-12-19
- Quien lo hizo (persona o IA y modelo): IA Muse Ember 1.1 (la constructora)
- Prompt usado: pedido directo del usuario en el chat («tiene que dar la descripción si el cliente lo pide; solo saca la cuenta cuando el cliente confirma la compra; si el cliente lo pide retira un producto; si el cliente pregunta para qué sirve / cómo se usa el bot responde y pregunta cuánto va a querer y lo suma a la compra si el cliente acepta y hace su pedido, tal como lo haría un vendedor»).

## 1. Objetivo
El bot vende como una persona: describe el producto cuando se lo piden, ofrece sumarlo preguntando la cantidad, lo suma solo si el cliente acepta, y retira lo que el cliente pida quitar. La cuenta con receta sigue saliendo solo tras pedirla y confirmarla (T14).

## 2. Que se hizo
- `src/sazon/interprete.py`: la pregunta de uso acepta también «cómo se usa», «descripción de/del…», «descríbeme» y «qué es…» (con guarda: una pregunta de precio no cuenta como uso); nuevos `extraer_retiro` («quita/retira/borra/elimina/saca…», «ya no quiero…», «remove…», con cantidad opcional delante) y `candidatos_desde_texto`/`producto_desde_texto` para resolver lo nombrado (con corrección ortográfica).
- `src/sazon/ui/logica.py`: tras responder una descripción de uso, el bot pregunta «¿Cuánto vas a querer de {nombre}? ¿Algo más?» y deja el producto como `sugerencia_pendiente_id` (estado entre mensajes, como `esperando_confirmacion`). El mensaje siguiente con cantidad («dos»), «sí» o el nombre suma esa cantidad con la burbuja corta y «¿Algo más?»; con «no» no agrega nada. Si el cliente pide otro producto por su nombre, la oferta se descarta y manda el nuevo pedido. El retiro («quita uno de canela» / «ya no quiero la canela») quita esa cantidad o todo el producto, repite la canasta resultante y avisa si no estaba en ella. Textos nuevos en ES/EN (`pregunta_cantidad`, `algo_mas`, `retirado`, `no_en_canasta`, `no_agrego`).
- `app.py`: la sesión guarda `producto_pendiente` (arranque, A VENDER, limpiar, confirmar y agregar por botón lo limpian) y cada envío lo pasa a `procesar_texto` y guarda el nuevo estado del resultado.
- Pruebas: descripción→cantidad→suma, «sí» suma uno, «no» no suma, retiro parcial/total y «no está en tu canasta» en `test_ui_logica.py`, más el recorrido completo por pantalla con AppTest (pregunta de uso → «dos» → «quita uno de canela»).
- Este archivo, su fila en el índice y el conteo del README (203). De paso, `texto_canasta` con la canasta vacía ya no duplica el título.

## 3. Decisiones y suposiciones
1. **La cuenta se mantiene como en T14:** al pedirla («eso es todo»/«cuánto es»/«la cuenta») el bot repite la lista con el total y pide confirmación; la receta solo sale con el «sí» posterior. Es la confirmación la que cierra la venta.
2. **Aceptar la oferta** es decir la cantidad, «sí»/«quiero/dame…» o repetir el nombre del producto ofrecido. Pedir otro producto por su nombre descarta la oferta.
3. **Retirar sin cantidad quita todo** el producto de la canasta; «quita uno de…» resta una unidad (o la indicada). Se busca primero entre los candidatos que sí están en la canasta (si hay dos cúrcumas, sale la que el cliente tenga).
4. El agente ASI:One no guarda estado entre mensajes (por diseño P05): allí la descripción y el retiro de un mensaje mixto se responden en el mismo mensaje (T19), pero la aceptación con cantidad en el mensaje siguiente es flujo de la pantalla.

## 4. Pruebas
| Prueba | Comando | Resultado |
|---|---|---|
| Flujo de vendedor (lógica + AppTest) | `python -m pytest tests/test_ui_logica.py -q` | PASA |
| Suite completa | `python -m pytest -q` | PASA (203, 1 saltada) |
| Visual con Chrome real (Playwright, servidor local en modo demo) | «para que se usa la canela» → «dos» → «quita uno de canela» | PASA: descripción + «¿Cuánto vas a querer de Canela en rama?», suma 2 ($1.30), retiro deja 1 ($0.65), con la venta sugerida visible en pantalla |

Salida real de la suite:

```
203 passed, 1 skipped
```
