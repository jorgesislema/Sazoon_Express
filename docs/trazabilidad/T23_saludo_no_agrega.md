# T23 - Con saludo delante, la pregunta ya no agrega el producto

- Fecha y hora inicio / fin: 2026-12-19
- Quien lo hizo (persona o IA y modelo): IA Muse Ember 1.1 (la constructora)
- Prompt usado: conversación pegada por el usuario en el chat (empieza «ya pone un producto aunque el cliente no lo pida»): «buenas tiene leche» recibe «Claro, te lo agrego: 1 x Leche entera $1.00» con aviso de similar, y el pedido siguiente («un litro de crema de leche») deja la leche preguntada dentro de la canasta junto a la crema.

## 1. Objetivo
Que una pregunta de disponibilidad no agregue nada al carrito, también cuando trae un saludo delante («buenas tiene leche», «hola cuanto cuesta el comino»).

## 2. Que se hizo
- Causa: el clasificador solo reconocía pregunta si «tiene/cuanto/…» abría el mensaje; con «buenas» delante caía a pedido y el producto nombrado entraba a la canasta. La rama de disponibilidad de T19/T22 nunca se alcanzaba en ese caso.
- `src/sazon/interprete.py`: los inicios de pregunta se revisan sin el saludo inicial (buenas/buenos días/tardes/noches, hola, hello, hey, hi); además, «tiene/tienes» en cualquier parte del mensaje es pregunta de disponibilidad si no hay verbo de orden (dame/quiero/agregame/necesito/llevo/ponme/echame). La plantilla de disponibilidad limpia también el saludo de la frase buscada y solo lista productos cuyo nombre o presentación trae la palabra buscada (antes «buenas tiene leche» arrastraba la canela por etiquetas).
- Pruebas: «buenas tiene leche» responde la disponibilidad (leche y crema, sin canela) con la canasta vacía y el pedido siguiente deja solo la crema ($1.20); «hola cuanto cuesta el comino» responde el precio sin agregar; el mismo caso por el agente no agrega nada.
- Este archivo, su fila en el índice y el conteo del README (208).

## 3. Decisiones y suposiciones
1. Un pedido verdadero tras el saludo («buenas quiero leche», «buenas dame dos de aceite») sigue siendo pedido: la limpieza del saludo solo aplica a reconocer inicios de pregunta, y la regla de «tiene» exige ausencia de verbo de orden.
2. La respuesta de disponibilidad sigue sin precios (T19/T22): «Sí, tenemos Leche entera (…); Crema de leche (…).»

## 4. Pruebas
| Prueba | Comando | Resultado |
|---|---|---|
| Suite completa | `python -m pytest -q` | PASA (208, 1 saltada) |
| Visual con Chrome real (Playwright, servidor local en modo demo) | «buenas tiene leche» → «un litro de crema de leche» | PASA: disponibilidad sin agregar (canasta vacía); el pedido siguiente deja solo la crema de leche $1.20 en la canasta |

Salida real de la suite:

```
208 passed, 1 skipped
```
