# T24 - «No me des eso» no agrega nada, y el vendedor recuerda lo preguntado

- Fecha y hora inicio / fin: 2026-12-19
- Quien lo hizo (persona o IA y modelo): IA Muse Ember 1.1 (la constructora)
- Prompt usado: conversación pegada por el usuario en el chat, cerrada con «es torpe si esta usando la ia»: «tiene ajo» → disponibilidad; «deme el molido» → agrega ajo en polvo; «y Cúrcuma» → agrega la fresca con aviso de similar («¿Prefieres ese?»); «no no me de eso» → **agrega 1 x Hierbas deshidratadas mixtas $2.11** (producto que nadie pidió); «tiene carne molida» → disponibilidad con pimienta molida de regalo en la lista; «deme 10 libras» → «No encontré ese producto en SaborAndino.» pese a que la carne acababa de ofrecerse.

## 1. Objetivo
Que un rechazo jamás agregue un producto, que se pueda cambiar lo elegido por la alternativa ofrecida, y que «deme el molido» / «deme 10 libras» se entiendan con lo último preguntado.

## 2. Que se hizo
- Causa del agregado absurdo: «no no me de eso» caía al análisis de pedido y una palabra suelta resolvía por corrección ortográfica a un producto cualquiera (hierbas mixtas). Causa de lo de las libras: sin memoria de lo preguntado, «deme 10 libras» no nombraba producto.
- `src/sazon/ui/logica.py`: nuevo `es_rechazo_oferta` («no me des eso», «no quiero ese», «ese no», «mejor no») y negaciones sueltas: sin oferta pendiente responden «Perfecto, no lo agrego…» sin tocar el carrito. Con aviso de similar pendiente (`aviso_pendiente` en el resultado y en la sesión): rechazar retira la elegida y ofrece la otra («¿Cuánto vas a querer de Cúrcuma en polvo?»); aceptar la otra («sí», «el otro», «prefiero…» o nombrarla) hace el cambio en un solo mensaje. Tras una respuesta de plantilla (precio, stock, disponibilidad, características), el producto mencionado queda como pendiente: «deme el molido» suma el ajo preguntado y «deme 10 libras» suma 10 de la carne, sin confundirlo con otro producto nombrado en el mismo mensaje («un litro de crema de leche» sigue siendo pedido nuevo). La aceptación reconoce también «deme/denme».
- `src/sazon/interprete.py`: la lista de disponibilidad exige que el nombre del producto traiga la **primera** palabra buscada («carne molida» ya no arrastra a la pimienta molida).
- `app.py`: la sesión guarda `aviso_pendiente` junto a `producto_pendiente` (arranque, A VENDER, limpiar, confirmar y agregar por botón lo limpian).
- Pruebas: rechazo suelto sin agregar, secuencia completa del usuario por lógica pura (ajo → «deme el molido» → cúrcuma → rechazo con cambio a la de polvo aceptado con «sí» → carne → «deme 10 libras» ×10) y la misma secuencia por pantalla con AppTest.
- Este archivo, su fila en el índice y el conteo del README (211).

## 3. Decisiones y suposiciones
1. «No me des eso» tras un «¿Prefieres ese?» se interpreta como rechazo de la elegida y deseo de la otra ofrecida: se retira la elegida y se ofrece la otra preguntando cantidad; recién con el «sí» entra la otra (nunca se suma la otra sin aceptar).
2. Lo último preguntado (precio, stock, disponibilidad o descripción) queda como oferta pendiente de un mensaje: basta para «deme el molido»/«deme 10 libras»; cualquier producto nombrado en el mensaje siguiente manda sobre la oferta.
3. El agente ASI:One sigue sin estado entre mensajes (P05): allí el contexto es un solo mensaje (T19/T20/mixtos); la memoria entre mensajes es de la pantalla.

## 4. Pruebas
| Prueba | Comando | Resultado |
|---|---|---|
| Suite completa | `python -m pytest -q` | PASA (211, 1 saltada) |
| Visual con Chrome real (Playwright, servidor local en modo demo) | la conversación completa del usuario | PASA: «no no me de eso» retira la fresca y ofrece la de polvo sin agregar hierbas; «deme 10 libras» suma 10 de carne molida; canasta final sin productos no pedidos |

Salida real de la suite:

```
211 passed, 1 skipped
```
